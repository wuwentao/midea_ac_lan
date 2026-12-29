"""Verify the optional AC air controls and shared fan."""

import json

import pytest
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan import fan as fan_platform
from custom_components.midea_ac_lan import select, switch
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
        attributes={**dict.fromkeys(SWITCHES.values(), False), SPEED: "off"},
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


def test_air_translations() -> None:
    """Every locale names the switches and all selectable fan speeds."""
    for path in (INTEGRATION_ROOT / "translations").glob("*.json"):
        entities = json.loads(path.read_text(encoding="utf-8"))["entity"]
        for attr in SWITCHES.values():
            assert entities["switch"][attr]["name"].strip(), path
        fan = entities["select"][SPEED]
        assert fan["name"].strip(), path
        assert fan["state"].keys() == set(OPTIONS), path
        assert all(label.strip() for label in fan["state"].values()), path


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
