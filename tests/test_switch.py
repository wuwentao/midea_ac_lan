"""Tests for Midea switch entities."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from homeassistant.const import (
    CONF_SWITCHES,
    CONF_TYPE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import HomeAssistant, State
from midealan.device import DeviceType
from midealan.devices.ac import DeviceAttributes as ACAttributes
from midealan.devices.ed import DeviceAttributes as EDAttributes

from custom_components.midea_ac_lan.switch import (
    MideaEDTeaBarBoilSwitch,
    MideaEDTeaBarChildLockSwitch,
    MideaRestoreSwitch,
    MideaSwitch,
    async_setup_entry,
)

from .conftest import setup_integration
from .ha import MockConfigEntry
from .helpers import DeviceFactory, InstallConfig, setup_context

try:
    from pytest_homeassistant.common import mock_restore_cache
except ImportError:
    from pytest_homeassistant_custom_component.common import mock_restore_cache


async def test_async_setup_entry_filters_entities(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Only add supported, selected switches with available capabilities."""
    install_config(
        {
            "default": {"type": Platform.SWITCH, "default": True},
            "selected": {"type": Platform.SWITCH},
            "missing": {
                "type": Platform.SWITCH,
                "default": True,
                "required_attribute": "capability",
            },
            "unsupported": {
                "type": Platform.SWITCH,
                "default": True,
                "models": ["OTHER"],
            },
            "wrong": {"type": Platform.SENSOR, "default": True},
        },
    )
    device, _ = device_factory()
    hass, entry, add_entities = setup_context(device, switches=["selected"])
    await async_setup_entry(hass, entry, add_entities)
    assert [item._entity_key for item in add_entities.call_args.args[0]] == [
        "default",
        "selected",
    ]


async def test_cool_power_saving_capability(device_factory: DeviceFactory) -> None:
    """Restore a selected switch before B5 and track later capability changes."""
    key = ACAttributes.cool_power_saving
    device, _ = device_factory(device_type=DeviceType.AC, attributes={key: False})
    device.capabilities = {}
    hass, entry, add_entities = setup_context(device, switches=[key])
    await async_setup_entry(hass, entry, add_entities)
    switch = next(
        item for item in add_entities.call_args.args[0] if item._entity_key == key
    )
    switch.hass = hass
    assert not switch.available
    with patch.object(switch, "schedule_update_if_running") as refresh:
        switch.update_state({"power": True})
        refresh.assert_not_called()
        device.capabilities[key] = 1
        switch.update_state({"capabilities": device.capabilities})
        refresh.assert_called_once_with()
        assert switch.available
        assert switch.is_on is False
        switch.turn_on()
        device.set_attribute.assert_called_once_with(attr=key, value=True)
        device.capabilities[key] = 0
        switch.update_state({"capabilities": device.capabilities})
        assert refresh.call_count == 2
        assert not switch.available


async def test_async_setup_entry_uses_tea_bar_classes(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use the special ED command semantics for both tea-bar controls."""
    install_config(
        {
            "tea_bar": {"type": Platform.SWITCH, "default": True},
            "tea_bar_child_lock": {"type": Platform.SWITCH, "default": True},
            "ordinary": {"type": Platform.SWITCH, "default": True},
        },
        DeviceType.ED,
    )
    device, _ = device_factory(device_type=DeviceType.ED)
    hass, entry, add_entities = setup_context(device)
    await async_setup_entry(hass, entry, add_entities)
    assert [type(item) for item in add_entities.call_args.args[0]] == [
        MideaEDTeaBarBoilSwitch,
        MideaEDTeaBarChildLockSwitch,
        MideaSwitch,
    ]


def test_switch_state_and_commands(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Read mapped values and send configured on/off commands."""
    install_config(
        {
            "mode": {
                "type": Platform.SWITCH,
                "attribute": "write_mode",
                "state_attribute": "read_mode",
                "on_value": "enabled",
                "off_value": "disabled",
            },
        },
    )
    device, values = device_factory(attributes={"read_mode": "enabled"})
    entity = MideaSwitch(device, "mode")
    assert entity.is_on
    values["read_mode"] = "disabled"
    assert not entity.is_on
    assert not entity.assumed_state
    entity.turn_on()
    entity.turn_off()
    assert device.set_attribute.call_args_list == [
        call(attr="write_mode", value="enabled"),
        call(attr="write_mode", value="disabled"),
    ]


async def test_ca_switch_awaits_device_transaction(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """CA controls await the library transaction instead of executor writes."""
    install_config(
        {
            "holiday_mode": {
                "type": Platform.SWITCH,
                "attribute": "holiday_mode",
                "on_value": True,
                "off_value": False,
            },
        },
        DeviceType.CA,
    )
    device, _ = device_factory(device_type=DeviceType.CA)
    device.async_set_attribute = AsyncMock()
    entity = MideaSwitch(device, "holiday_mode")

    await entity.async_turn_on()
    await entity.async_turn_off()

    assert device.async_set_attribute.await_args_list == [
        call(attr="holiday_mode", value=True),
        call(attr="holiday_mode", value=False),
    ]
    device.set_attribute.assert_not_called()


def test_optimistic_switch_state(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Publish the last optimistic command when no report exists."""
    install_config({"power": {"type": Platform.SWITCH, "optimistic": True}})
    device, values = device_factory(attributes={"power": None})
    entity = MideaSwitch(device, "power")
    entity.schedule_update_if_running = Mock()
    assert entity.is_on is None
    assert entity.assumed_state
    entity.turn_on()
    assert entity.is_on
    entity.schedule_update_if_running.assert_not_called()
    entity.hass = Mock()
    entity.turn_on()
    entity.turn_off()
    assert not entity.is_on
    assert entity.schedule_update_if_running.call_count == 2
    detached = MideaSwitch(device, "power")
    detached.turn_off()
    values["power"] = True
    assert entity.is_on


def test_configured_switch_skips_inactive_off(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Registry-configured switches can suppress unsafe inactive off commands."""
    install_config(
        {"mode": {"type": Platform.SWITCH, "off_only_when_active": True}},
    )
    device, values = device_factory(attributes={"mode": False})
    entity = MideaSwitch(device, "mode")

    entity.turn_off()
    assert device.set_attribute.call_count == 0
    values["mode"] = True
    entity.turn_off()
    assert device.set_attribute.call_args.kwargs == {
        "attr": "mode",
        "value": False,
    }


def test_configured_switch_allows_pending_on_then_off(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Allow an off command following an unreported enable command."""
    install_config(
        {"mode": {"type": Platform.SWITCH, "off_only_when_active": True}},
    )
    device, _ = device_factory(attributes={"mode": False})
    entity = MideaSwitch(device, "mode")

    entity.turn_on()
    entity.turn_off()

    assert device.set_attribute.call_args_list == [
        call(attr="mode", value=True),
        call(attr="mode", value=False),
    ]


def test_tea_bar_switches(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Map boil/dispense and child-lock attributes to switch semantics."""
    install_config(
        {
            "tea_bar": {"type": Platform.SWITCH},
            "tea_bar_child_lock": {"type": Platform.SWITCH},
        },
        DeviceType.ED,
    )
    device, values = device_factory(
        device_type=DeviceType.ED,
        attributes={
            EDAttributes.boiling: False,
            EDAttributes.dispensing: True,
            EDAttributes.child_lock: True,
        },
    )
    boil = MideaEDTeaBarBoilSwitch(device, "tea_bar")
    child_lock = MideaEDTeaBarChildLockSwitch(device, "tea_bar_child_lock")
    assert boil.is_on
    values[EDAttributes.dispensing] = False
    assert not boil.is_on
    assert child_lock.is_on
    boil.turn_on()
    boil.turn_off()
    child_lock.turn_on()
    child_lock.turn_off()
    assert device.set_attribute.call_args_list == [
        call(EDAttributes.boiling, True),
        call(EDAttributes.boiling, False),
        call(EDAttributes.child_lock, True),
        call(EDAttributes.child_lock, False),
    ]


@pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)
@pytest.mark.parametrize(
    ("device_type", "switch_key", "initial_value", "saved_state", "expected_state"),
    [
        (DeviceType.AC, ACAttributes.eco_mode.value, False, STATE_ON, STATE_OFF),
    ],
)
async def test_other_switches_do_not_replay_saved_state(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    device_type: DeviceType,
    switch_key: str,
    initial_value: bool,
    saved_state: str,
    expected_state: str,
) -> None:
    """Do not replay saved state for ordinary switches."""
    entity_id = f"switch.test_appliance_{switch_key}"
    mock_device.device_type = device_type
    mock_device.attributes[switch_key] = initial_value
    mock_restore_cache(hass, [State(entity_id, saved_state)])
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_TYPE: device_type},
        options={CONF_SWITCHES: [switch_key]},
    )
    await setup_integration(hass, config_entry)

    mock_device.set_attribute.assert_not_called()
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == expected_state


async def test_async_setup_entry_uses_restore_switch(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use the restoring switch only for rows that request it."""
    install_config(
        {
            "prompt_tone": {
                "type": Platform.SWITCH,
                "default": True,
                "restore_last_value": True,
            },
            "ordinary": {"type": Platform.SWITCH, "default": True},
        },
    )
    device, _ = device_factory()
    hass, entry, add_entities = setup_context(device)
    await async_setup_entry(hass, entry, add_entities)
    assert [type(item) for item in add_entities.call_args.args[0]] == [
        MideaRestoreSwitch,
        MideaSwitch,
    ]


def _restore_switch(
    device: Mock,
    last_state: str | None,
) -> MideaRestoreSwitch:
    """Build a restoring switch with mocked HA and recorder state."""
    entity = MideaRestoreSwitch(device, "prompt_tone")
    entity.hass = Mock()
    entity.hass.async_add_executor_job = AsyncMock(
        side_effect=lambda func, *args: func(*args),
    )
    entity.async_get_last_state = AsyncMock(
        return_value=None if last_state is None else SimpleNamespace(state=last_state),
    )
    entity.async_get_last_extra_data = AsyncMock(return_value=None)
    return entity


@pytest.mark.parametrize(
    ("last_state", "current", "expected"),
    [
        (STATE_OFF, True, [call(attr="prompt_tone", value=False)]),
        (STATE_ON, False, [call(attr="prompt_tone", value=True)]),
        (STATE_OFF, False, []),
        (STATE_UNAVAILABLE, True, []),
        (None, True, []),
    ],
)
async def test_restore_switch_reapplies_last_state(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
    last_state: str | None,
    current: bool,
    expected: list[object],
) -> None:
    """Re-apply a restored on/off state only when it differs from the device."""
    install_config(
        {"prompt_tone": {"type": Platform.SWITCH, "restore_last_value": True}},
    )
    device, _ = device_factory(attributes={"prompt_tone": current})
    entity = _restore_switch(device, last_state)
    await entity.async_added_to_hass()
    device.register_update.assert_called_once_with(entity.update_state)
    assert device.set_attribute.call_args_list == expected


async def test_restore_switch_uses_mapped_values(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Restore through the configured on/off values and write attribute."""
    install_config(
        {
            "prompt_tone": {
                "type": Platform.SWITCH,
                "attribute": "write_tone",
                "state_attribute": "read_tone",
                "on_value": "enabled",
                "off_value": "disabled",
                "restore_last_value": True,
            },
        },
    )
    device, _ = device_factory(attributes={"read_tone": "enabled"})
    entity = _restore_switch(device, STATE_OFF)
    await entity.async_added_to_hass()
    assert device.set_attribute.call_args_list == [
        call(attr="write_tone", value="disabled"),
    ]


async def test_restore_switch_recovers_preference_when_saved_unavailable(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Restore the extra preference when HA saved unavailable at shutdown."""
    install_config(
        {"prompt_tone": {"type": Platform.SWITCH, "restore_last_value": True}},
    )
    device, _ = device_factory(attributes={"prompt_tone": True})
    entity = _restore_switch(device, STATE_UNAVAILABLE)
    entity.async_get_last_extra_data = AsyncMock(
        return_value=SimpleNamespace(as_dict=lambda: {"is_on": False}),
    )

    await entity.async_added_to_hass()

    device.set_attribute.assert_called_once_with(attr="prompt_tone", value=False)


def test_restore_switch_persists_preference_while_unavailable(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Persist the current local setting even if HA reports unavailable."""
    install_config(
        {"prompt_tone": {"type": Platform.SWITCH, "restore_last_value": True}},
    )
    device, _ = device_factory(attributes={"prompt_tone": False}, available=False)
    entity = MideaRestoreSwitch(device, "prompt_tone")

    assert entity.available is False
    assert entity.extra_restore_state_data.as_dict() == {"is_on": False}
