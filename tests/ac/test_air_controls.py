"""Verify the optional AC air controls and shared fan."""

import json
from unittest.mock import Mock, patch

import pytest
from homeassistant.const import CONF_SWITCHES, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from midealan.const import DeviceType, ProtocolVersion
from midealan.crc8 import calculate
from midealan.device import MideaDevice
from midealan.devices import device_selector
from midealan.devices.ac import DeviceAttributes as ACAttributes
from midealan.message import MessageBase

from custom_components.midea_ac_lan import fan as fan_platform
from custom_components.midea_ac_lan import select, switch
from tests.conftest import setup_integration
from tests.ha import MockConfigEntry
from tests.helpers import INTEGRATION_ROOT, DeviceFactory, setup_context

SWITCHES = {
    "humidify_switch": ACAttributes.humidify,
    "purify": ACAttributes.purify,
}
SPEED = ACAttributes.auxiliary_fan_mode
CONTROLS = [*SWITCHES, SPEED.value]
OPTIONS = ["low", "medium", "high", "full"]


@pytest.mark.parametrize(
    ("model", "subtype", "selected"),
    [
        ("22019023", 44204, []),
        ("22019023", 0, CONTROLS),
        ("00000Q18", 44204, CONTROLS),
        ("TEST-AC", 1, ["humidify_switch"]),
        ("TEST-AC", 1, CONTROLS),
        ("22019023", 44204, CONTROLS),
    ],
)
async def test_air_controls(
    device_factory: DeviceFactory,
    model: str,
    subtype: int,
    selected: list[str],
) -> None:
    """Expose only selected controls regardless of model and subtype."""
    device, values = device_factory(
        device_type=0xAC,
        model=model,
        subtype=subtype,
        attributes={
            **dict.fromkeys(SWITCHES.values(), False),
            SPEED: "off",
        },
    )
    device.auxiliary_fan_modes = OPTIONS
    device.supported_swing_modes = []
    hass, entry, add = setup_context(device, switches=selected)
    await switch.async_setup_entry(hass, entry, add)
    await select.async_setup_entry(hass, entry, add)
    controls = {
        entity._entity_key: entity
        for invocation in add.call_args_list
        for entity in invocation.args[0]
        if entity._entity_key in CONTROLS
    }
    assert controls.keys() == set(selected)
    for key, attribute in SWITCHES.items():
        if key not in selected:
            continue
        control = controls[key]
        assert control.is_on is False
        control.turn_on()
        device.set_attribute.assert_called_with(attr=attribute, value=True)
        values[attribute] = True
        assert control.is_on is True
        control.turn_off()
        device.set_attribute.assert_called_with(attr=attribute, value=False)

    if SPEED not in selected:
        return
    fan = controls[SPEED]
    assert fan.options == OPTIONS
    assert fan.current_option is None
    values[SPEED] = "medium"
    assert fan.current_option == "medium"
    fan.select_option("full")
    device.set_attribute.assert_called_with(SPEED, "full")


@pytest.mark.parametrize("key", ["fresh_air_link", "fresh_air_remove_odor"])
async def test_optional_fresh_air_switches(
    device_factory: DeviceFactory,
    key: str,
) -> None:
    """Only registered controls can be selected and both require fresh air on."""
    device, values = device_factory(
        device_type=0xAC,
        attributes={key: False, ACAttributes.fresh_air_power: False},
    )
    hass, entry, add = setup_context(
        device,
        switches=["fresh_air_link", "fresh_air_remove_odor"],
    )
    await switch.async_setup_entry(hass, entry, add)
    (control,) = add.call_args.args[0]
    assert control._entity_key == key
    assert not control.available
    values[ACAttributes.fresh_air_power] = True
    assert control.available
    assert control.is_on is False
    control.turn_on()
    device.set_attribute.assert_called_once_with(attr=key, value=True)
    values[key] = True
    assert control.is_on
    control.turn_off()
    device.set_attribute.assert_called_with(attr=key, value=False)
    values[key] = None
    assert not control.available


def test_air_translations() -> None:
    """Every locale names the switches and all selectable fan speeds."""
    for path in (INTEGRATION_ROOT / "translations").glob("*.json"):
        entities = json.loads(path.read_text(encoding="utf-8"))["entity"]
        for attr in (*SWITCHES.values(), "fresh_air_link", "fresh_air_remove_odor"):
            assert entities["switch"][attr]["name"].strip(), path
        presets = entities["select"]["fresh_air_mode"]["state"]
        assert presets["silent"].strip(), path
        fan = entities["select"][SPEED]
        assert fan["name"].strip(), path
        assert fan["state"].keys() == set(OPTIONS), path
        assert all(label.strip() for label in fan["state"].values()), path


def _bb_x11_status(*, power: bool, mode: int, speed: int) -> bytes:
    """Build a BB X11 response with the frame layout from issue 602."""
    body = bytearray.fromhex("bb 58 00 ff ff 11")
    body.extend(bytes(80))
    body[10] = 0x08 if power else 0
    body[21:23] = bytes((mode, speed))
    body.append(calculate(body))
    body.append(MessageBase.checksum(body))
    frame = bytearray.fromhex("aa 62 ac 00 00 00 00 00 08 03") + body
    frame.append(MessageBase.checksum(frame[1:]))
    return bytes(frame)


@pytest.mark.parametrize(
    ("model", "subtype"),
    [("24296529", 0), ("24296529", 1), ("24296693", 1)],
)
async def test_extended_bb_fresh_air_entities(model: str, subtype: int) -> None:
    """Drive the existing fan and speed select through the AC BB protocol."""
    device = device_selector(
        name="AC BB",
        device_id=1,
        device_type=DeviceType.AC,
        ip_address="192.0.2.1",
        port=6444,
        token=bytes([0xAA]).hex(),
        key=bytes([0xBB]).hex(),
        device_protocol=ProtocolVersion.V3,
        model=model,
        subtype=subtype,
        customize="",
    )
    assert device.device_type == DeviceType.AC
    # X11 mode 1 can be reported while the independent power bit is clear.
    device.process_message(_bb_x11_status(power=False, mode=1, speed=100))
    hass, entry, add = setup_context(
        device,
        switches=[
            "fresh_air",
            "fresh_air_mode",
            "fresh_air_ventilation_mode",
            "fresh_air_exhaust",
            "fresh_air_exhaust_mode",
        ],
    )
    await fan_platform.async_setup_entry(hass, entry, add)
    (fan,) = add.call_args.args[0]
    await select.async_setup_entry(hass, entry, add)
    selects = {entity._entity_key: entity for entity in add.call_args.args[0]}
    speed = selects["fresh_air_mode"]
    mode = selects["fresh_air_ventilation_mode"]
    assert mode.current_option == "heat_exchange"
    assert mode.options == [
        "heat_exchange",
        "gentle_intake",
        "rapid_intake",
        "gentle_exhaust",
        "rapid_exhaust",
        "auto",
    ]
    with patch.object(MideaDevice, "build_send", autospec=True) as send:
        mode.select_option("rapid_exhaust")
        command = send.call_args.args[1].body
        assert command[10] == 0x80
        assert command[21:23] == bytes((3, 100))
    assert fan.is_on is False
    assert speed.current_option == fan.preset_mode == "off"
    assert speed.options == fan.preset_modes
    assert "high" in speed.options

    with patch.object(MideaDevice, "build_send", autospec=True) as send:
        fan.turn_on()
        command = send.call_args.args[1].body
        assert command[10] & 0x08
        assert command[21:23] == bytes((1, 100))

    for raw, percentage in ((0, None), (20, 20), (100, 100), (101, 100), (103, 100)):
        device.process_message(_bb_x11_status(power=True, mode=1, speed=raw))
        assert fan.percentage == percentage
        assert fan.fan_speed == raw
    with patch.object(MideaDevice, "build_send", autospec=True) as send:
        fan.turn_off()
        assert send.call_args.args[1].body[22] == 103

    # A numeric Lua mode must never replace the HA speed preset.
    device.process_message(_bb_x11_status(power=True, mode=6, speed=80))
    assert fan.is_on is True
    assert fan.percentage == 80
    assert speed.current_option == fan.preset_mode == "high"
    with patch.object(MideaDevice, "build_send", autospec=True) as send:
        fan.turn_off()
        command = send.call_args.args[1].body
        assert command[5] == 0x20
        assert command[10] & 0x08 == 0
        assert command[21:23] == bytes((6, 80))
        fan.turn_on(percentage=40)
        assert send.call_args.args[1].body[21:23] == bytes((6, 40))
        speed.select_option("medium")
        assert send.call_args.args[1].body[21:23] == bytes((6, 60))


async def test_special_fresh_air_menu(device_factory: DeviceFactory) -> None:
    """The existing select follows the X10 menu without adding a second entity."""
    key = "fresh_air_ventilation_mode"
    device, values = device_factory(device_type=0xAC, attributes={key: "boost"})
    device.fresh_air_ventilation_modes = ["heat_exchange", "boost", "holiday", "auto"]
    hass, entry, add = setup_context(device, switches=[key])
    await select.async_setup_entry(hass, entry, add)
    (mode,) = (entity for entity in add.call_args.args[0] if entity._entity_key == key)
    assert mode.current_option == "boost"
    assert mode.options == device.fresh_air_ventilation_modes
    mode.select_option("holiday")
    device.set_attribute.assert_called_once_with(key, "holiday")
    values[key] = "holiday"
    assert mode.current_option == "holiday"


def test_special_air_translations() -> None:
    """Every locale names all four options in the special menu."""
    key = "fresh_air_ventilation_mode"
    options = ("heat_exchange", "boost", "holiday", "auto")
    for path in (INTEGRATION_ROOT / "translations").glob("*.json"):
        states = json.loads(path.read_text(encoding="utf-8"))["entity"]["select"][key][
            "state"
        ]
        assert all(states[option].strip() for option in options), path


async def test_fresh_air_uses_existing_fan(device_factory: DeviceFactory) -> None:
    """The existing fan handles fresh-air power without a duplicate switch."""
    device, _ = device_factory(
        device_type=0xAC,
        attributes={ACAttributes.fresh_air_power: False, SPEED: "off"},
    )
    hass, entry, add = setup_context(device, switches=["fresh_air", "fresh_air_power"])
    await switch.async_setup_entry(hass, entry, add)
    assert all(
        entity._entity_key != ACAttributes.fresh_air_power
        for entity in add.call_args.args[0]
    )
    await fan_platform.async_setup_entry(hass, entry, add)
    (fresh_air,) = add.call_args.args[0]
    assert fresh_air.is_on is False
    fresh_air.turn_on()
    device.set_attribute.assert_called_with(
        attr=ACAttributes.fresh_air_power,
        value=True,
    )
    fresh_air.turn_off()
    device.set_attribute.assert_called_with(
        attr=ACAttributes.fresh_air_power,
        value=False,
    )


@pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)
async def test_fresh_air_ventilation_mode_before_known_value(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
) -> None:
    """An unmapped X11 code must not hide a supported ventilation select."""
    mock_device.attributes["fresh_air_ventilation_mode"] = None
    await setup_integration(hass, config_entry)
    flow = hass.config_entries.options
    schema = (await flow.async_init(config_entry.entry_id))["data_schema"]
    selection = {CONF_SWITCHES: ["fresh_air_ventilation_mode"]}
    assert schema(selection)[CONF_SWITCHES] == ["fresh_air_ventilation_mode"]


@pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)
async def test_humidify_is_optional(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
) -> None:
    """Users can select humidification without a control report."""
    mock_device.attributes.update(
        humidify=False,
        purify=True,
        auxiliary_fan_mode="low",
    )
    await setup_integration(hass, config_entry)
    flow = hass.config_entries.options
    schema = (await flow.async_init(config_entry.entry_id))["data_schema"]
    selection = {CONF_SWITCHES: ["humidify_switch"]}
    assert schema({CONF_SWITCHES: []})[CONF_SWITCHES] == []
    assert schema({CONF_SWITCHES: ["purify"]})[CONF_SWITCHES] == ["purify"]
    assert schema(selection)[CONF_SWITCHES] == ["humidify_switch"]


@pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)
async def test_saved_humidify_uses_reported_state(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
) -> None:
    """An opted-in switch reads the existing humidify attribute."""
    mock_device.attributes.update(humidify=False)
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SWITCHES: ["humidify_switch"]},
    )
    await setup_integration(hass, config_entry)
    entity_id = "switch.test_appliance_humidify"
    assert hass.states.get(entity_id).state == STATE_OFF
    mock_device.notify_update({ACAttributes.humidify: True})
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON
