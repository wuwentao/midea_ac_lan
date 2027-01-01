"""Regression checks for capability-driven availability in ``midea_entity``.

The shared ``MideaEntity`` base gates availability on ``available_attribute`` /
``available_value_attribute`` and refreshes on mapped report attributes. These
checks exercise every laundry control the washer (0xDB) and dryer (0xDC) register
with such a capability gate, plus the 0x9B oven door select whose report and
write attributes differ.
"""

from typing import TYPE_CHECKING, cast
from unittest.mock import Mock, patch

import pytest
from homeassistant.const import Platform

from custom_components.midea_ac_lan.button import MideaButton
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.number import MideaNumber
from custom_components.midea_ac_lan.select import MideaSelect
from custom_components.midea_ac_lan.switch import MideaSwitch
from custom_components.midea_ac_lan.time import MideaTime

if TYPE_CHECKING:
    from custom_components.midea_ac_lan.midea_entity import MideaEntity

ENTITY_CLASSES = {
    Platform.BUTTON: MideaButton,
    Platform.NUMBER: MideaNumber,
    Platform.SELECT: MideaSelect,
    Platform.SWITCH: MideaSwitch,
    Platform.TIME: MideaTime,
}


def _gated_controls() -> list[tuple["MideaEntity", dict[str, bool], str]]:
    """Build every laundry control (0xDB and 0xDC) gated by an SDK capability."""
    controls: list[tuple[MideaEntity, dict[str, bool], str]] = []
    for device_type in (0xDB, 0xDC):
        configs = cast("dict", MIDEA_DEVICES[device_type]["entities"])
        for key, config in configs.items():
            capability = config.get("available_attribute")
            if not capability:
                continue
            attributes = {capability: True}
            if value_attribute := config.get("available_value_attribute"):
                attributes[value_attribute] = True
            device = Mock()
            device.device_type = device_type
            device.device_id = 1
            device.name = "Offline availability test"
            device.get_parameter_options.return_value = ["supported"]
            device.available = True
            device.get_attribute.side_effect = attributes.get
            entity = ENTITY_CLASSES[config["type"]](device, key)
            entity._attr_name = "Test entity"
            entity.hass = Mock()
            entity.platform = Mock()
            controls.append((entity, attributes, capability))
    return controls


GATED_CONTROLS = _gated_controls()


def _control_id(control: tuple["MideaEntity", dict[str, bool], str]) -> str:
    """Name the parametrized case after its device type and entity key.

    HA now owns ``entity_id`` (unset until registration), so label cases by the
    stable device type and entity key for readable parametrized output.
    """
    entity = control[0]
    return f"0x{entity._device.device_type:02X}_{entity._entity_key}"


def test_gated_controls_discovered() -> None:
    """Fail loudly if the capability-gated laundry controls disappear."""
    assert GATED_CONTROLS


@pytest.mark.parametrize("control", GATED_CONTROLS, ids=_control_id)
def test_capability_only_updates_publish_both_transitions(
    control: tuple["MideaEntity", dict[str, bool], str],
) -> None:
    """Publish availability even when the control's own value is unchanged."""
    entity, attributes, capability = control
    assert entity.available
    for available in (False, True):
        attributes[capability] = available
        with patch.object(entity, "schedule_update_if_running") as refresh:
            entity.update_state({capability: available})
        refresh.assert_called_once_with()
        assert entity.available == available


def test_device_property_updates_refresh_optional_entity() -> None:
    """Refresh Fresh Air availability when B1 evidence appears."""
    config = MIDEA_DEVICES[0xAC]["entities"]["fresh_air_mode"]
    device = Mock()
    device.device_type = 0xAC
    device.device_id = 1
    device.name = "Fresh Air availability test"
    device.available = True
    device.supports_fresh_air = False
    device.get_attribute.return_value = "off"
    entity = MideaSelect(device, "fresh_air_mode")
    entity.hass = Mock()
    entity.platform = Mock()

    assert not entity.available
    device.supports_fresh_air = True
    with patch.object(entity, "schedule_update_if_running") as refresh:
        entity.update_state({"fresh_air_1": b"\x01"})
    refresh.assert_called_once_with()
    assert entity.available
    assert "fresh_air_1" in config["availability_update_attributes"]


def test_mapped_report_updates_preserve_separate_write_attribute() -> None:
    """Refresh the oven door select from its reported boolean state."""
    attributes = {"door_open": False}
    device = Mock()
    device.device_type = 0x9B
    device.device_id = 1
    device.name = "Offline mapped attribute test"
    device.get_attribute.side_effect = attributes.get
    entity = MideaSelect(device, "door_select")
    entity.hass = Mock()
    entity.platform = Mock()
    assert entity.options == ["open", "close"]
    for opened, option in ((True, "open"), (False, "close")):
        attributes["door_open"] = opened
        with patch.object(entity, "schedule_update_if_running") as refresh:
            entity.update_state({"door_open": opened})
        refresh.assert_called_once_with()
        assert entity.current_option == option
        device.set_attribute.assert_not_called()
        entity.select_option(option)
        device.set_attribute.assert_called_once_with("door", option)
        device.set_attribute.reset_mock()


@pytest.mark.parametrize("control", GATED_CONTROLS, ids=_control_id)
def test_unrelated_updates_do_not_publish(
    control: tuple["MideaEntity", dict[str, bool], str],
) -> None:
    """Ignore reports that change neither the value nor availability."""
    entity = control[0]
    with patch.object(entity, "schedule_update_if_running") as refresh:
        entity.update_state({"unrelated": True})
    refresh.assert_not_called()


@pytest.mark.parametrize("control", GATED_CONTROLS, ids=_control_id)
def test_capability_updates_keep_shutdown_guard(
    control: tuple["MideaEntity", dict[str, bool], str],
) -> None:
    """Do not write new states when Home Assistant is stopping."""
    entity, _, capability = control
    entity.hass.is_stopping = True
    with patch.object(entity, "schedule_update_ha_state") as refresh:
        entity.update_state({capability: False})
    refresh.assert_not_called()


@pytest.mark.parametrize(
    ("entity_key", "capability"),
    [
        ("screen_display", "display_control"),
        ("sound", "sound"),
        ("self_clean", "self_clean"),
        ("ieco", "ieco"),
        ("anion", "anion"),
        ("cool_power_saving", "cool_power_saving"),
        ("out_silent", "out_silent"),
        ("breezeless", "breezeless"),
        ("indirect_wind", "indirect_wind"),
        ("eco_mode", "eco"),
    ],
)
def test_ac_optional_controls_follow_reported_capabilities(
    entity_key: str,
    capability: str,
) -> None:
    """Gate optional AC controls when the device reports B5 capabilities."""
    device = Mock()
    device.device_type = 0xAC
    device.device_id = 1
    device.name = "AC capability test"
    device.available = True
    device.capabilities = {}
    device.capabilities_reported = False
    device.get_attribute.return_value = None
    entity = MideaSwitch(device, entity_key)

    # Legacy devices, and new devices before their first B5 reply, retain the
    # existing behavior rather than being hidden by an empty capability map.
    assert entity.available
    entity.turn_on()
    device.set_attribute.assert_called_once_with(
        attr=entity._attribute_key,
        value=True,
    )
    device.set_attribute.reset_mock()

    # An explicit customize override is authoritative even without a B5 reply.
    device.capabilities = {capability: False}
    assert not entity.available
    entity.turn_on()
    device.set_attribute.assert_not_called()

    device.capabilities = {}
    device.capabilities_reported = True
    assert not entity.available

    # HA service calls can invoke entity methods even while the entity is
    # unavailable, so the write path must enforce the same hardware gate.
    entity.turn_on()
    entity.turn_off()
    device.set_attribute.assert_not_called()

    device.capabilities = {capability: True}
    with patch.object(entity, "schedule_update_if_running") as refresh:
        entity.update_state({"capabilities": device.capabilities})
    refresh.assert_called_once_with()
    assert entity.available
    entity.turn_on()
    device.set_attribute.assert_called_once_with(
        attr=entity._attribute_key,
        value=True,
    )
    device.set_attribute.reset_mock()

    device.capabilities = {capability: False}
    with patch.object(entity, "schedule_update_if_running") as refresh:
        entity.update_state({"capabilities": device.capabilities})
    refresh.assert_called_once_with()
    assert not entity.available
    entity.turn_off()
    device.set_attribute.assert_not_called()


def test_ac_boost_switch_accepts_either_turbo_capability() -> None:
    """Expose boost when either cooling or heating turbo is advertised."""
    device = Mock()
    device.device_type = 0xAC
    device.device_id = 1
    device.name = "AC boost capability test"
    device.available = True
    device.capabilities = {}
    device.capabilities_reported = True
    entity = MideaSwitch(device, "boost_mode")

    assert not entity.available
    entity.turn_on()
    device.set_attribute.assert_not_called()

    device.capabilities = {"turbo_cool": False, "turbo_heat": True}
    assert entity.available
    entity.turn_on()
    device.set_attribute.assert_called_once_with(
        attr=entity._attribute_key,
        value=True,
    )


def test_ac_swing_switches_follow_reported_direction_capabilities() -> None:
    """Gate the independent swing switches using the matching B5 direction."""
    device = Mock()
    device.device_type = 0xAC
    device.device_id = 1
    device.name = "AC swing capability test"
    device.available = True
    device.capabilities_reported = True
    device.capabilities = {"swing_modes": ["vertical"]}
    horizontal = MideaSwitch(device, "swing_horizontal")
    vertical = MideaSwitch(device, "swing_vertical")

    assert not horizontal.available
    assert vertical.available
    horizontal.turn_on()
    device.set_attribute.assert_not_called()
    vertical.turn_on()
    device.set_attribute.assert_called_once_with(
        attr=vertical._attribute_key,
        value=True,
    )
    device.set_attribute.reset_mock()

    device.capabilities = {}
    assert not horizontal.available
    horizontal.turn_off()
    device.set_attribute.assert_not_called()

    device.capabilities_reported = False
    assert horizontal.available
    horizontal.turn_on()
    device.set_attribute.assert_called_once_with(
        attr=horizontal._attribute_key,
        value=True,
    )


def test_ac_controls_use_their_own_capability_sources() -> None:
    """Do not conflate B5 display, B1 alternate display, and local prompt tone."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert entities["screen_display"]["required_capability"] == "display_control"
    assert entities["sound"]["required_capability"] == "sound"
    assert entities["self_clean"]["required_capability"] == "self_clean"
    assert entities["ieco"]["required_capability"] == "ieco"
    assert entities["anion"]["required_capability"] == "anion"
    assert entities["cool_power_saving"]["required_capability"] == "cool_power_saving"
    assert entities["out_silent"]["required_capability"] == "out_silent"
    assert entities["breezeless"]["required_capability"] == "breezeless"
    assert entities["indirect_wind"]["required_capability"] == "indirect_wind"
    assert entities["eco_mode"]["required_capability"] == "eco"
    assert entities["swing_horizontal"]["required_swing_mode"] == "horizontal"
    assert entities["swing_vertical"]["required_swing_mode"] == "vertical"
    assert "required_capability" not in entities["screen_display_alternate"]
    assert "required_capability" not in entities["prompt_tone"]
    # Degerming is B1-only, not a B5-advertised capability.
    assert "required_capability" not in entities["degerming"]
