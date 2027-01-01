"""Tests for integration setup, lifecycle, services, and migration."""

import asyncio
import logging
from enum import StrEnum
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
import voluptuous as vol
from homeassistant.const import (
    CONF_CUSTOMIZE,
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_SWITCHES,
    CONF_TOKEN,
    CONF_TYPE,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.exceptions import HomeAssistantError
from midealan.device import DeviceType, MideaDevice, ProtocolVersion

from custom_components import midea_ac_lan
from custom_components.midea_ac_lan.const import (
    ALL_PLATFORM,
    CLOUD_CREDENTIALS,
    CONF_ACCOUNT,
    CONF_CLOUD_CONTROL,
    CONF_CLOUD_NAME,
    CONF_KEY,
    CONF_MAC,
    CONF_MANUFACTURER_CODE,
    CONF_MODEL,
    CONF_REFRESH_INTERVAL,
    CONF_SERVER,
    CONF_SN,
    CONF_SN8,
    CONF_SUBTYPE,
    CONF_TLS,
    DEVICES,
    DOMAIN,
    confirms_pending_mode_report,
    normalize_mode_value,
    pending_mode_command,
    set_guarded_mode_attribute,
    set_pending_mode_command,
)


class Attribute(StrEnum):
    """Non-string registry key used to cover enum-backed attributes."""

    POWER = "power"


async def test_close_device_success_and_expected_errors() -> None:
    """Close normally and absorb connection cleanup failures."""
    device = Mock()
    device.close = AsyncMock()
    await midea_ac_lan._close_device(device)
    device.close.assert_awaited_once_with()
    for error in (OSError("socket"), ConnectionError("closed"), AttributeError("old")):
        device.close.reset_mock(side_effect=True)
        device.close.side_effect = error
        await midea_ac_lan._close_device(device)


def test_device_store_initializes_nested_mapping() -> None:
    """Create and reuse the integration device store."""
    hass = SimpleNamespace(data={})
    store = midea_ac_lan._device_store(hass)
    assert store == {}
    store[1] = Mock()
    assert midea_ac_lan._device_store(hass) is store


def test_remove_unsupported_entities() -> None:
    """Remove current and legacy entity IDs only for unsupported configs."""
    device = Mock(spec=MideaDevice)
    device.device_type = 1
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    registry = Mock()
    registry.async_get_entity_id.side_effect = [
        None,
        "sensor.current",
        None,
    ]
    registry.async_get.side_effect = [Mock(), None]
    configs = {
        "supported": {"type": Platform.SENSOR},
        "legacy": {"type": Platform.SENSOR, "models": ["OTHER"]},
        "current": {"type": Platform.SENSOR, "models": ["OTHER"]},
        "missing": {"type": Platform.SENSOR, "models": ["OTHER"]},
    }
    with (
        patch.object(midea_ac_lan, "MIDEA_DEVICES", {1: {"entities": configs}}),
        patch("custom_components.midea_ac_lan.er.async_get", return_value=registry),
    ):
        midea_ac_lan._remove_unsupported_entities(
            Mock(),
            device,
        )
    assert registry.async_remove.call_args_list == [
        call("sensor.42_legacy"),
        call("sensor.current"),
    ]


def test_remove_toshiba_ca_mode_entities() -> None:
    """Remove previously created CA controls once Toshiba identity is known."""
    device = Mock(spec=MideaDevice)
    device.device_type = DeviceType.CA
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    device.manufacturer_code = "0008"
    registry = Mock()
    registry.async_get_entity_id.side_effect = [
        "switch.fast_cool",
        "switch.fast_freeze",
        "switch.holiday",
    ]
    configs = {
        key: {
            "type": Platform.SWITCH,
            "excluded_manufacturer_codes": ["0008"],
        }
        for key in ("storage_mode", "freezing_mode", "holiday_mode")
    }
    with (
        patch.object(
            midea_ac_lan,
            "MIDEA_DEVICES",
            {DeviceType.CA: {"entities": configs}},
        ),
        patch("custom_components.midea_ac_lan.er.async_get", return_value=registry),
    ):
        midea_ac_lan._remove_unsupported_entities(Mock(), device)

    assert registry.async_remove.call_args_list == [
        call("switch.fast_cool"),
        call("switch.fast_freeze"),
        call("switch.holiday"),
    ]


async def test_update_listener_reloads_entry() -> None:
    """Reload the changed config entry."""
    hass = Mock()
    hass.config_entries.async_reload = AsyncMock()
    entry = SimpleNamespace(entry_id="entry")
    await midea_ac_lan.update_listener(hass, entry)
    hass.config_entries.async_reload.assert_awaited_once_with("entry")


async def test_async_setup_registers_and_runs_services(  # ruff:ignore[too-many-statements]
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Register service schemas and exercise valid and invalid service calls."""
    hass = Mock()
    hass.data = {}
    hass.async_add_executor_job = AsyncMock(
        side_effect=lambda target, *args: target(*args),
    )
    hass.services.async_register = Mock()
    registry = {
        1: {
            "entities": {
                Attribute.POWER: {"type": Platform.SWITCH},
                "mapped": {
                    "type": Platform.SWITCH,
                    "attribute": "target",
                },
                "mode": {
                    "type": Platform.SWITCH,
                    "off_only_when_active": True,
                },
                "other_mode": {
                    "type": Platform.SWITCH,
                    "off_only_when_active": True,
                },
                "capability_mode": {
                    "type": Platform.SWITCH,
                    "required_capability": "feature_x",
                },
                "optional_b1": {
                    "type": Platform.SWITCH,
                    "available_value_attribute": "optional_b1",
                },
                "required_b1": {
                    "type": Platform.SELECT,
                    "required_attribute": "required_b1",
                },
                "fresh_air_mode": {
                    "type": Platform.SELECT,
                    "required_device_property": "supports_fresh_air",
                    "options": "fresh_air_fan_speeds",
                },
                "boost_mode": {
                    "type": Platform.SWITCH,
                    "required_any_capability": ["turbo_cool", "turbo_heat"],
                },
                "swing_horizontal": {
                    "type": Platform.SWITCH,
                    "required_swing_mode": "horizontal",
                },
                "sensor": {"type": Platform.SENSOR},
            },
        },
    }
    monkeypatch.setattr(midea_ac_lan, "MIDEA_DEVICES", registry)
    monkeypatch.setattr(
        midea_ac_lan,
        "_ATTRIBUTE_ALIASES",
        {1: {"legacy_mapped": "mapped"}},
    )
    assert await midea_ac_lan.async_setup(hass, {})

    assert hass.services.async_register.call_count == 2
    set_attribute = hass.services.async_register.call_args_list[0].args[2]
    set_attribute_schema = hass.services.async_register.call_args_list[0].kwargs[
        "schema"
    ]
    send_command = hass.services.async_register.call_args_list[1].args[2]
    device = Mock()
    device.device_type = 1
    device.model = "MODEL"
    device.subtype = 1
    device.manufacturer_code = None
    device.get_attribute.return_value = False
    hass.data[DOMAIN][DEVICES] = {7: device}

    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mapped", "value": 3}),
    )
    device.set_attribute.assert_called_once_with(attr="target", value=3)
    device.set_attribute.reset_mock()
    legacy_service_data = set_attribute_schema(
        {"device_id": 7, "attribute": "legacy_mapped", "value": 4},
    )
    await set_attribute(SimpleNamespace(data=legacy_service_data))
    device.set_attribute.assert_called_once_with(attr="target", value=4)
    device.set_attribute.reset_mock()
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "sensor", "value": 3}),
    )
    device.set_attribute.assert_not_called()
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": False}),
    )
    device.set_attribute.assert_not_called()
    device.get_attribute.return_value = True
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": False}),
    )
    device.set_attribute.assert_called_once_with(attr="mode", value=False)
    device.set_attribute.reset_mock()
    device.get_attribute.return_value = False
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": True}),
    )
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": False}),
    )
    assert device.set_attribute.call_args_list == [
        call(attr="mode", value=True),
        call(attr="mode", value=False),
    ]
    device.set_attribute.reset_mock()
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": True}),
    )
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "other_mode", "value": True},
        ),
    )
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "mode", "value": False}),
    )
    assert device.set_attribute.call_args_list == [
        call(attr="mode", value=True),
        call(attr="other_mode", value=True),
    ]
    device.set_attribute.reset_mock()

    # Legacy devices without B5 retain the old service behavior.
    device.capabilities = {}
    device.capabilities_reported = False
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "capability_mode", "value": True},
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="capability_mode",
        value=True,
    )
    device.set_attribute.reset_mock()

    # Once B5 has been reported, a missing capability must block writes.
    device.capabilities_reported = True
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "capability_mode", "value": True},
        ),
    )
    device.set_attribute.assert_not_called()
    device.capabilities = {"feature_x": True}
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "capability_mode", "value": True},
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="capability_mode",
        value=True,
    )
    device.set_attribute.reset_mock()
    device.capabilities = {"feature_x": False}
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "capability_mode", "value": True},
        ),
    )
    device.set_attribute.assert_not_called()
    device.capabilities = {"feature_x": True}
    device.set_attribute.reset_mock()

    # B1-only writes are blocked until the device has reported that attribute.
    device.get_attribute.side_effect = (
        lambda attribute: None if attribute == "optional_b1" else False
    )
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "optional_b1", "value": True},
        ),
    )
    device.set_attribute.assert_not_called()
    # An explicit False is a valid report, not a missing capability.
    device.get_attribute.side_effect = lambda _attribute: False
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "optional_b1", "value": True},
        ),
    )
    device.set_attribute.assert_called_once_with(attr="optional_b1", value=True)
    device.set_attribute.reset_mock()
    device.get_attribute.side_effect = None
    device.get_attribute.return_value = False

    # required_attribute is also a write guard for controls whose state must
    # already have been reported (e.g. the Fresh Air exhaust mode selector).
    device.get_attribute.side_effect = (
        lambda attribute: None if attribute == "required_b1" else False
    )
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "required_b1", "value": "high"},
        ),
    )
    device.set_attribute.assert_not_called()
    device.get_attribute.side_effect = lambda _attribute: False
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "required_b1", "value": "high"},
        ),
    )
    device.set_attribute.assert_called_once_with(attr="required_b1", value="high")
    device.set_attribute.reset_mock()
    device.get_attribute.side_effect = None
    device.get_attribute.return_value = False

    # Swing service writes must match the direction reported in B5.
    device.capabilities = {"swing_modes": ["vertical"]}
    device.capabilities_reported = True
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "swing_horizontal", "value": True},
        ),
    )
    device.set_attribute.assert_not_called()
    device.capabilities = {"swing_modes": ["horizontal"]}
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "swing_horizontal", "value": True},
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="swing_horizontal",
        value=True,
    )
    device.set_attribute.reset_mock()
    device.capabilities = {}

    # Fresh Air selector writes require the library's confirmed model/protocol path.
    device.supports_fresh_air = False
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "fresh_air_mode", "value": "high"},
        ),
    )
    device.set_attribute.assert_not_called()
    device.supports_fresh_air = True
    device.fresh_air_fan_speeds = ["low", "high"]
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "fresh_air_mode", "value": "high"},
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="fresh_air_mode",
        value="high",
    )
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "fresh_air_mode", "value": "turbo"},
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="fresh_air_mode",
        value="high",
    )
    device.set_attribute.reset_mock()

    # Boost is supported when either B5 turbo capability is advertised.
    device.capabilities = {"turbo_cool": False, "turbo_heat": False}
    device.capabilities_reported = True
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "boost_mode", "value": True},
        ),
    )
    device.set_attribute.assert_not_called()
    device.capabilities["turbo_heat"] = True
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "boost_mode", "value": True},
        ),
    )
    device.set_attribute.assert_called_once_with(attr="boost_mode", value=True)
    device.set_attribute.reset_mock()

    device.device_type = DeviceType.AC
    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "fan_speed", "value": "auto"},
        ),
    )
    device.set_attribute.assert_called_once_with(attr="fan_speed", value=102)
    device.set_attribute.reset_mock()
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "fan_speed", "value": 102}),
    )
    device.set_attribute.assert_called_once_with(attr="fan_speed", value=102)
    device.set_attribute.reset_mock()
    await set_attribute(
        SimpleNamespace(data={"device_id": 7, "attribute": "fan_speed", "value": 103}),
    )
    device.set_attribute.assert_not_called()
    await set_attribute(
        SimpleNamespace(data={"device_id": 999, "attribute": "mapped", "value": 1}),
    )

    send_command(
        SimpleNamespace(data={"device_id": 7, "cmd_type": 2, "cmd_body": "01ff"}),
    )
    device.send_command.assert_called_once_with(2, bytearray.fromhex("01ff"))
    send_command(
        SimpleNamespace(data={"device_id": 7, "cmd_type": 2, "cmd_body": "invalid"}),
    )
    assert device.send_command.call_count == 1
    send_command(
        SimpleNamespace(data={"device_id": 999, "cmd_type": 2, "cmd_body": "01"}),
    )


@pytest.mark.parametrize("cloud_only", [False, True])
async def test_service_availability_gate(*, cloud_only: bool) -> None:
    """Offline devices reject both writes and accept commands after recovery."""
    hass = Mock()
    hass.data = {}
    assert await midea_ac_lan.async_setup(hass, {})
    setter, sender = (
        args.args[2] for args in hass.services.async_register.call_args_list
    )
    device = Mock(available=False, cloud_only=cloud_only, device_type=DeviceType.AC)
    device.model = "AC"
    device.subtype = 0
    device.manufacturer_code = None
    hass.data[DOMAIN][DEVICES] = {7: device}
    attribute = SimpleNamespace(
        data={"device_id": 7, "attribute": "fan_speed", "value": 20},
    )
    command = SimpleNamespace(data={"device_id": 7, "cmd_type": 2, "cmd_body": "01"})
    with pytest.raises(HomeAssistantError) as error:
        await setter(attribute)
    assert error.value.translation_key == "device_unavailable"
    with pytest.raises(HomeAssistantError) as error:
        sender(command)
    assert error.value.translation_key == "device_unavailable"
    device.set_attribute.assert_not_called()
    device.send_command.assert_not_called()
    device.available = True
    await setter(attribute)
    sender(command)
    device.set_attribute.assert_called_once_with(attr="fan_speed", value=20)
    device.send_command.assert_called_once_with(2, bytearray([1]))


async def test_set_attribute_service_awaits_ca_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Route CA mode service requests through the awaited device API."""
    hass = Mock()
    hass.data = {}
    hass.services.async_register = Mock()
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {DeviceType.CA: {"entities": {"holiday_mode": {"type": Platform.SWITCH}}}},
    )
    assert await midea_ac_lan.async_setup(hass, {})
    set_attribute = hass.services.async_register.call_args_list[0].args[2]
    device = Mock()
    device.device_type = DeviceType.CA
    device.model = "MODEL"
    device.subtype = 1
    device.manufacturer_code = None
    device.async_set_attribute = AsyncMock()
    hass.data[DOMAIN][DEVICES] = {7: device}

    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "holiday_mode", "value": True},
        ),
    )

    device.async_set_attribute.assert_awaited_once_with(
        attr="holiday_mode",
        value=True,
    )
    device.set_attribute.assert_not_called()


async def test_set_attribute_service_preserves_removed_control_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep forwarding retired registry controls accepted by the base schema."""
    hass = Mock()
    hass.data = {}
    hass.services.async_register = Mock()
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.ED: {
                "entities": {
                    "boiling": {
                        "type": Platform.SWITCH,
                        "models": ["OTHER"],
                        "removed": True,
                    },
                },
            },
        },
    )
    assert await midea_ac_lan.async_setup(hass, {})
    set_attribute = hass.services.async_register.call_args_list[0].args[2]
    device = Mock()
    device.device_type = DeviceType.ED
    device.model = "MODEL"
    device.subtype = 1
    device.manufacturer_code = None
    hass.data[DOMAIN][DEVICES] = {7: device}

    await set_attribute(
        SimpleNamespace(
            data={"device_id": 7, "attribute": "boiling", "value": False},
        ),
    )
    device.set_attribute.assert_called_once_with(attr="boiling", value=False)


async def test_set_attribute_schema_preserves_off_string_for_b3_controls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Schema keeps protocol 'off' strings while switches still coerce booleans."""
    hass = Mock()
    hass.data = {}
    hass.services.async_register = Mock()
    b3_entities = cast(
        "dict[str, dict[str, object]]",
        midea_ac_lan.MIDEA_DEVICES[DeviceType.B3]["entities"],
    )
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.B3: {
                "entities": {
                    **b3_entities,
                    "legacy_switch": {"type": Platform.SWITCH},
                },
            },
        },
    )
    assert await midea_ac_lan.async_setup(hass, {})
    schema = hass.services.async_register.call_args_list[0].kwargs["schema"]
    for attribute in (
        "top_compartment_program",
        "bottom_compartment_program",
        "top_compartment_power",
        "bottom_compartment_power",
    ):
        validated = schema({"device_id": 7, "attribute": attribute, "value": "off"})
        assert validated["value"] == "off"
        assert isinstance(validated["value"], str)
        with pytest.raises(vol.Invalid):
            schema({"device_id": 7, "attribute": attribute, "value": False})
    validated = schema({"device_id": 7, "attribute": "legacy_switch", "value": "off"})
    assert validated["value"] is False
    validated = schema(
        {"device_id": 7, "attribute": "top_compartment_program", "value": "clean"},
    )
    assert validated["value"] == "clean"


@pytest.mark.parametrize("value", [True, False, 1, 0, "invalid", 2])
def test_normalize_mode_value(value: object) -> None:
    """Track booleans and integer 0/1 without coercing unrelated service values."""
    expected = (
        bool(value) if isinstance(value, (bool, int)) and value in {0, 1} else None
    )
    assert normalize_mode_value(value) is expected


def test_confirms_pending_mode_report_without_pending() -> None:
    """Ignore reports when no guarded command is awaiting confirmation."""
    assert confirms_pending_mode_report(Mock(), "memory", True) is False


@pytest.mark.parametrize("reported", [True, False])
def test_repeated_pending_enable_retires_on_any_known_report(
    reported: bool,
) -> None:
    """Retire an enable already satisfied before it was requested."""
    device = Mock()
    set_pending_mode_command(device, "memory", True, baseline=True)
    assert confirms_pending_mode_report(device, "memory", reported) is True


@pytest.mark.parametrize("enabled", [True, 1])
@pytest.mark.parametrize("disabled", [False, 0])
async def test_service_integer_modes_supersede_pending_enable(
    monkeypatch: pytest.MonkeyPatch,
    enabled: bool | int,
    disabled: bool | int,
) -> None:
    """An integer mode enable supersedes an earlier pending boolean enable."""
    hass = Mock(data={})
    hass.async_add_executor_job = AsyncMock(
        side_effect=lambda target, *args: target(*args),
    )
    device = Mock(
        device_type=DeviceType.E2,
        model="MODEL",
        subtype=1,
        manufacturer_code=None,
    )
    device.get_attribute.return_value = False
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.E2: {
                "entities": {
                    mode: {"type": Platform.SWITCH, "off_only_when_active": True}
                    for mode in ("memory", "efficient")
                },
            },
        },
    )
    assert await midea_ac_lan.async_setup(hass, {})
    hass.data[DOMAIN][DEVICES] = {7: device}
    setter = hass.services.async_register.call_args_list[0].args[2]
    schema = hass.services.async_register.call_args_list[0].kwargs["schema"]

    for mode, value in (("memory", True), ("efficient", enabled), ("memory", disabled)):
        await setter(
            SimpleNamespace(
                data=schema(
                    {
                        "device_id": 7,
                        "attribute": mode,
                        "value": value,
                    },
                ),
            ),
        )

    assert device.set_attribute.call_args_list == [
        call(attr="memory", value=True),
        call(attr="efficient", value=enabled),
    ]
    await setter(
        SimpleNamespace(
            data=schema(
                {
                    "device_id": 7,
                    "attribute": "efficient",
                    "value": disabled,
                },
            ),
        ),
    )
    assert device.set_attribute.call_args == call(attr="efficient", value=disabled)


def entry_data(**overrides: object) -> dict[str, object]:
    """Build a complete config-entry data mapping."""
    data: dict[str, object] = {
        CONF_NAME: "Device",
        CONF_DEVICE_ID: 42,
        CONF_TYPE: 1,
        CONF_PROTOCOL: ProtocolVersion.V2,
        CONF_IP_ADDRESS: "192.0.2.1",
        CONF_PORT: 6444,
        CONF_MODEL: "MODEL",
        CONF_SUBTYPE: 1,
        CONF_TOKEN: "",
        CONF_KEY: "",
        CONF_MAC: "aabbccddeeff",
        CONF_SN: "00000000000000000000000000000000",
        CONF_SN8: "00000000",
        CONF_MANUFACTURER_CODE: "0000",
        CONF_CLOUD_NAME: "SmartHome",
    }
    data.update(overrides)
    return data


def config_entry(
    *,
    data: dict[str, object] | None = None,
    options: dict[str, object] | None = None,
) -> Mock:
    """Build a config entry mock with mutable data and options."""
    entry = Mock()
    entry.data = data or entry_data()
    entry.options = options or {}
    entry.entry_id = "entry"
    entry.version = 2
    entry.minor_version = 2
    entry.add_update_listener.return_value = Mock()
    return entry


def setup_hass(device: Mock | None) -> tuple[Mock, Mock, Mock]:
    """Build Home Assistant lifecycle mocks and captured listener removal."""
    if device is not None:
        # open()/close() became coroutines in the asyncio transport migration.
        device.open = AsyncMock()
        device.close = AsyncMock()
    hass = Mock()
    hass.data = {}
    hass.async_add_import_executor_job = AsyncMock(return_value=device)
    # Default the executor to an empty shared credential store so the cloud-control
    # preparation reads a real mapping; TLS tests override this with a passthrough.
    hass.async_add_executor_job = AsyncMock(return_value={})
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    remove_listener = Mock()
    hass.bus.async_listen_once.return_value = remove_listener
    return hass, remove_listener, hass.config_entries


async def test_async_setup_entry_account_and_invalid_v3() -> None:
    """Skip account entries and reject V3 devices without Token/Key."""
    hass, _, _ = setup_hass(None)
    assert await midea_ac_lan.async_setup_entry(
        hass,
        config_entry(data={CONF_TYPE: CONF_ACCOUNT}),
    )
    invalid = config_entry(
        data=entry_data(**{CONF_PROTOCOL: ProtocolVersion.V3}),
    )
    assert not await midea_ac_lan.async_setup_entry(hass, invalid)
    hass.async_add_import_executor_job.assert_not_awaited()


async def test_async_setup_entry_selector_failure_and_defaults() -> None:
    """Return false when the selector rejects a legacy entry with default fields."""
    hass, _, _ = setup_hass(None)
    entry = config_entry(
        data=entry_data(
            **{
                CONF_NAME: None,
                CONF_TYPE: None,
                CONF_TOKEN: None,
                CONF_KEY: None,
                CONF_SN: None,
                CONF_MAC: None,
            },
        ),
    )
    assert not await midea_ac_lan.async_setup_entry(hass, entry)
    args = hass.async_add_import_executor_job.await_args.args
    assert args[1] == "42"
    assert args[3] == 0xAC


async def test_async_setup_entry_success_and_stop_cleanup() -> None:
    """Open, register, forward, refresh, close on stop, and attach unload callbacks."""
    device = Mock()
    device.device_type = 1
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    hass, remove_listener, config_entries = setup_hass(device)
    entry = config_entry(
        options={
            CONF_IP_ADDRESS: "192.0.2.2",
            CONF_REFRESH_INTERVAL: 15,
            CONF_CUSTOMIZE: "{}",
        },
    )
    with (
        patch.object(midea_ac_lan, "MIDEA_DEVICES", {1: {"entities": {}}}),
        patch.object(midea_ac_lan, "_remove_unsupported_entities") as remove_stale,
    ):
        assert await midea_ac_lan.async_setup_entry(hass, entry)

    device.set_refresh_interval.assert_called_once_with(15)
    device.open.assert_awaited_once_with()
    assert hass.data[DOMAIN][DEVICES][42] is device
    config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry,
        ALL_PLATFORM,
    )
    remove_stale.assert_called_once_with(hass, device)
    hass.bus.async_listen_once.assert_called_once()
    assert hass.bus.async_listen_once.call_args.args[0] == EVENT_HOMEASSISTANT_STOP
    stop_callback = hass.bus.async_listen_once.call_args.args[1]
    await stop_callback(Mock())
    # _async_close_on_stop awaits _close_device(device) directly, which awaits
    # the now-coroutine device.close() instead of offloading to an executor.
    device.close.assert_awaited_once_with()
    assert entry.async_on_unload.call_args_list == [
        call(remove_listener),
        call(entry.add_update_listener.return_value),
    ]
    entry.add_update_listener.assert_called_once_with(midea_ac_lan.update_listener)


async def test_mode_reports_clear_service_pending_without_optional_switches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Device reports invalidate service state even when no mode entity exists."""
    device = Mock(
        device_type=DeviceType.E2,
        device_id=42,
        model="MODEL",
        subtype=1,
        manufacturer_code=None,
    )
    device.get_attribute.return_value = False
    hass, _, _ = setup_hass(device)
    hass.async_add_executor_job.side_effect = lambda target, *args: target(*args)
    entry = config_entry(data=entry_data(**{CONF_TYPE: DeviceType.E2}))
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.E2: {
                "entities": {
                    mode: {"type": Platform.SWITCH, "off_only_when_active": True}
                    for mode in ("memory", "efficient")
                },
            },
        },
    )
    monkeypatch.setattr(midea_ac_lan, "_remove_unsupported_entities", Mock())
    assert await midea_ac_lan.async_setup(hass, {})
    assert await midea_ac_lan.async_setup_entry(hass, entry)
    setter = hass.services.async_register.call_args_list[0].args[2]
    report = device.register_update.call_args.args[0]
    assert entry.options == {}

    await setter(
        SimpleNamespace(
            data={
                "device_id": 42,
                "attribute": "memory",
                "value": True,
            },
        ),
    )
    report({"unrelated": False})
    assert pending_mode_command(device) == ("memory", True)
    await setter(
        SimpleNamespace(
            data={
                "device_id": 42,
                "attribute": "efficient",
                "value": True,
            },
        ),
    )
    assert pending_mode_command(device) == ("efficient", True)
    report({"memory": True})
    assert pending_mode_command(device) == ("efficient", True)
    report({"efficient": False})
    assert pending_mode_command(device) == ("efficient", True)
    report({"efficient": True})
    assert pending_mode_command(device) is None
    report({"efficient": True})
    assert pending_mode_command(device) is None
    device.get_attribute.return_value = True
    await setter(
        SimpleNamespace(
            data={
                "device_id": 42,
                "attribute": "efficient",
                "value": False,
            },
        ),
    )
    device.get_attribute.side_effect = lambda attribute: attribute == "efficient"
    await setter(
        SimpleNamespace(
            data={
                "device_id": 42,
                "attribute": "memory",
                "value": True,
            },
        ),
    )
    await setter(
        SimpleNamespace(
            data={
                "device_id": 42,
                "attribute": "efficient",
                "value": True,
            },
        ),
    )
    assert pending_mode_command(device) == ("efficient", True)
    report({"efficient": True})
    assert pending_mode_command(device) is None
    report({"efficient": False})
    assert pending_mode_command(device) is None
    report({"efficient": True})
    assert pending_mode_command(device) is None
    set_pending_mode_command(device, "unknown", True)
    report({"unknown": True})
    assert pending_mode_command(device) == ("unknown", True)
    set_pending_mode_command(device, "", None)
    assert device.set_attribute.call_args_list == [
        call(attr="memory", value=True),
        call(attr="efficient", value=True),
        call(attr="efficient", value=False),
        call(attr="memory", value=True),
        call(attr="efficient", value=True),
    ]
    # The callback belongs to the config entry, not to optional entities.
    entry.async_on_unload.call_args_list[1].args[0]()
    device.unregister_update.assert_called_once_with(report)
    assert pending_mode_command(device) is None


async def test_mode_report_listener_rechecks_pending_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Do not clear a newer command after a report snapshot is taken."""
    device = Mock(device_type=DeviceType.E2, device_id=43)
    device.get_attribute.return_value = False
    hass, _, _ = setup_hass(device)
    entry = config_entry(data=entry_data(**{CONF_TYPE: DeviceType.E2}))
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.E2: {
                "entities": {
                    "memory": {"type": Platform.SWITCH, "off_only_when_active": True},
                },
            },
        },
    )
    monkeypatch.setattr(midea_ac_lan, "_remove_unsupported_entities", Mock())
    assert await midea_ac_lan.async_setup(hass, {})
    assert await midea_ac_lan.async_setup_entry(hass, entry)
    setter = hass.services.async_register.call_args_list[0].args[0 + 2]
    report = device.register_update.call_args.args[0]
    await setter(
        SimpleNamespace(data={"device_id": 43, "attribute": "memory", "value": True}),
    )
    with monkeypatch.context() as context:
        context.setattr(
            midea_ac_lan,
            "pending_mode_command",
            Mock(side_effect=[("memory", True), ("newer", True)]),
        )
        context.setattr(
            midea_ac_lan,
            "confirms_pending_mode_report",
            Mock(return_value=True),
        )
        clear = Mock()
        context.setattr(
            midea_ac_lan,
            "clear_pending_mode_command",
            clear,
        )
        report({"memory": True})
    assert clear.call_count == 0


async def test_other_active_mode_retires_rejected_pending_enable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Allow turning off the active mode after another enable was rejected."""
    device = Mock(device_type=DeviceType.E2, device_id=44)
    modes = {"memory": False, "efficient": False}
    device.get_attribute.side_effect = modes.get
    hass, _, _ = setup_hass(device)
    hass.async_add_executor_job.side_effect = lambda target, *args: target(*args)
    entry = config_entry(data=entry_data(**{CONF_TYPE: DeviceType.E2}))
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.E2: {
                "entities": {
                    mode: {"type": Platform.SWITCH, "off_only_when_active": True}
                    for mode in ("memory", "efficient")
                },
            },
        },
    )
    monkeypatch.setattr(midea_ac_lan, "_remove_unsupported_entities", Mock())
    assert await midea_ac_lan.async_setup(hass, {})
    assert await midea_ac_lan.async_setup_entry(hass, entry)
    report = device.register_update.call_args.args[0]
    config = {"off_only_when_active": True}
    set_guarded_mode_attribute(device, "memory", "memory", True, config)
    assert pending_mode_command(device) == ("memory", True)
    modes["efficient"] = True
    report({"memory": False, "efficient": True})
    assert pending_mode_command(device) is None
    set_guarded_mode_attribute(device, "efficient", "efficient", False, config)
    assert device.set_attribute.call_args_list == [
        call(attr="memory", value=True),
        call(attr="efficient", value=False),
    ]
    assert pending_mode_command(device) == ("efficient", False)


def test_guarded_mode_attribute_non_boolean_value() -> None:
    """Send unrelated service values without adding pending mode state."""
    device = Mock()
    config = {"off_only_when_active": True}
    assert set_guarded_mode_attribute(device, "memory", "memory", "auto", config)
    assert pending_mode_command(device) is None


async def test_mode_report_listener_removed_on_forward_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Detach the device-level listener when platform setup fails."""
    device = Mock(device_type=DeviceType.E2, device_id=42)
    hass, _, _ = setup_hass(device)
    hass.config_entries.async_forward_entry_setups.side_effect = RuntimeError("forward")
    monkeypatch.setattr(
        midea_ac_lan,
        "MIDEA_DEVICES",
        {
            DeviceType.E2: {
                "entities": {
                    "memory": {"type": Platform.SWITCH, "off_only_when_active": True},
                },
            },
        },
    )
    monkeypatch.setattr(midea_ac_lan, "_remove_unsupported_entities", Mock())
    set_pending_mode_command(device, "memory", True)
    with pytest.raises(RuntimeError, match="forward"):
        await midea_ac_lan.async_setup_entry(hass, config_entry())
    device.unregister_update.assert_called_once_with(
        device.register_update.call_args.args[0],
    )
    assert pending_mode_command(device) is None


async def test_async_setup_entry_backfills_ca_manufacturer_before_platforms() -> None:
    """Use LAN identity to gate existing Toshiba entries during initial setup."""
    device = Mock()
    device.device_type = DeviceType.CA
    device.device_id = 42
    device.model = "TOSHIBA"
    device.subtype = 1
    device.manufacturer_code = "0008"
    hass, _, _ = setup_hass(device)
    hass.async_add_executor_job = AsyncMock(
        side_effect=lambda target, *args: target(*args),
    )
    entry = config_entry(
        data=entry_data(
            **{
                CONF_TYPE: DeviceType.CA,
                CONF_MANUFACTURER_CODE: None,
            },
        ),
    )

    def update_entry(updated_entry: Mock, **changes: object) -> None:
        for key, value in changes.items():
            setattr(updated_entry, key, value)

    hass.config_entries.async_update_entry.side_effect = update_entry
    with (
        patch.object(
            midea_ac_lan,
            "MIDEA_DEVICES",
            {DeviceType.CA: {"entities": {}}},
        ),
        patch.object(
            midea_ac_lan,
            "discover",
            return_value={42: {CONF_MANUFACTURER_CODE: 8}},
        ),
        patch.object(midea_ac_lan, "_remove_unsupported_entities"),
    ):
        assert await midea_ac_lan.async_setup_entry(hass, entry)

    selector_args = hass.async_add_import_executor_job.await_args.args
    assert selector_args[-5] == "0008"
    hass.config_entries.async_forward_entry_setups.assert_awaited_once()


@pytest.mark.parametrize("error", [RuntimeError("forward"), asyncio.CancelledError()])
async def test_async_setup_entry_forward_failure_cleanup(error: BaseException) -> None:
    """Detach the stop listener, drop the store entry, close, and re-raise."""
    device = Mock()
    device.device_type = 1
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    hass, remove_listener, _ = setup_hass(device)
    hass.config_entries.async_forward_entry_setups.side_effect = error
    entry = config_entry()
    with (
        patch.object(midea_ac_lan, "MIDEA_DEVICES", {1: {"entities": {}}}),
        patch.object(midea_ac_lan, "_remove_unsupported_entities"),
        pytest.raises(type(error)),
    ):
        await midea_ac_lan.async_setup_entry(hass, entry)
    remove_listener.assert_called_once_with()
    assert 42 not in hass.data[DOMAIN][DEVICES]
    # Forward-failure cleanup awaits _close_device(device) directly now.
    device.close.assert_awaited_once_with()


@pytest.mark.parametrize(
    ("unload_result", "device_id", "expect_close"),
    [(False, 42, False), (True, None, False), (True, 42, True)],
)
async def test_async_unload_entry(
    unload_result: bool,
    device_id: int | None,
    expect_close: bool,
) -> None:
    """Only remove and close a device after successful platform unload."""
    device = Mock()
    hass, _, _ = setup_hass(device)
    hass.data = {DOMAIN: {DEVICES: {42: device}}}
    hass.config_entries.async_unload_platforms.return_value = unload_result
    data = entry_data()
    data[CONF_DEVICE_ID] = device_id
    entry = config_entry(data=data)
    assert await midea_ac_lan.async_unload_entry(hass, entry) is unload_result
    assert device.close.called is expect_close


async def test_async_unload_entry_missing_loaded_device() -> None:
    """Succeed when platforms unload but the device was already removed."""
    hass, _, _ = setup_hass(None)
    hass.data = {DOMAIN: {DEVICES: {}}}
    assert await midea_ac_lan.async_unload_entry(
        hass,
        config_entry(data=entry_data(**{CONF_DEVICE_ID: 999})),
    )


async def test_async_unload_account_entry() -> None:
    """Unload an account-only entry without touching platforms."""
    hass, _, _ = setup_hass(None)
    assert await midea_ac_lan.async_unload_entry(
        hass,
        config_entry(data={CONF_TYPE: CONF_ACCOUNT}),
    )
    hass.config_entries.async_unload_platforms.assert_not_awaited()


async def test_async_migrate_entry_versions() -> None:
    """Migrate v1 identifiers and successful v2.1 identity backfill."""
    hass = Mock()
    entry = config_entry()
    entry.version = 1
    with patch(
        "custom_components.midea_ac_lan._async_migrate_device_identifiers",
        new_callable=AsyncMock,
    ) as migrate_ids:
        assert await midea_ac_lan.async_migrate_entry(hass, entry)
    hass.config_entries.async_update_entry.assert_called_once_with(entry, version=2)
    migrate_ids.assert_awaited_once_with(hass, entry)

    hass.reset_mock()
    entry.version = 2
    entry.minor_version = 1
    with patch(
        "custom_components.midea_ac_lan._async_backfill_mac_and_sn",
        new_callable=AsyncMock,
        return_value=True,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)
    assert hass.config_entries.async_update_entry.call_args_list == [
        call(entry, minor_version=2),
        call(entry, minor_version=3),
        call(entry, minor_version=4),
    ]

    hass.reset_mock()
    with patch(
        "custom_components.midea_ac_lan._async_backfill_mac_and_sn",
        new_callable=AsyncMock,
        return_value=False,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)
    hass.config_entries.async_update_entry.assert_not_called()


async def test_function_num_migration_survives_backfill_retry() -> None:
    """Rename cooking controls while retaining 2.1 identity retry state."""
    hass = Mock()
    entry = config_entry(
        data=entry_data(**{CONF_TYPE: DeviceType.EB}),
        options={CONF_SWITCHES: ["function_no", "work_status"]},
    )
    entry.minor_version = 1
    registry = Mock()
    registry.async_get_entity_id.return_value = "number.42_function_no"

    with (
        patch(
            "custom_components.midea_ac_lan._async_backfill_mac_and_sn",
            new_callable=AsyncMock,
            return_value=False,
        ) as backfill,
        patch(
            "custom_components.midea_ac_lan.er.async_get",
            return_value=registry,
        ),
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)
        backfill.assert_awaited_once_with(hass, entry)

        registry.async_update_entity.assert_called_once_with(
            "number.42_function_no",
            new_unique_id=f"{DOMAIN}.42_function_num",
        )
        hass.config_entries.async_update_entry.assert_called_once_with(
            entry,
            options={CONF_SWITCHES: ["function_num", "work_status"]},
        )
        assert entry.minor_version == 1

        entry.options = {CONF_SWITCHES: ["function_num", "work_status"]}
        hass.reset_mock()
        registry.reset_mock()
        registry.async_get_entity_id.return_value = None
        registry.async_get.return_value = None
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    assert backfill.await_count == 2
    registry.async_update_entity.assert_not_called()
    hass.config_entries.async_update_entry.assert_not_called()
    assert entry.minor_version == 1


async def test_function_num_chained_migration_is_stateful_and_idempotent() -> None:
    """Apply the full 2.1-to-2.4 migration and keep the existing entity ID."""
    hass = Mock()
    entry = config_entry(
        data=entry_data(**{CONF_TYPE: DeviceType.E7}),
        options={CONF_SWITCHES: ["function_no", "work_status"]},
    )
    entry.minor_version = 1
    legacy_unique_id = f"{DOMAIN}.42_function_no"
    current_unique_id = f"{DOMAIN}.42_function_num"
    existing_entity_id = "number.42_function_no"
    entities = {legacy_unique_id: existing_entity_id}

    def update_entry(updated_entry: Mock, **changes: object) -> None:
        for key, value in changes.items():
            setattr(updated_entry, key, value)

    def get_entity_id(_domain: Platform, _platform: str, unique_id: str) -> str | None:
        return entities.get(unique_id)

    def update_entity(entity_id: str, *, new_unique_id: str) -> None:
        assert entity_id == existing_entity_id
        del entities[legacy_unique_id]
        entities[new_unique_id] = entity_id

    hass.config_entries.async_update_entry.side_effect = update_entry
    registry = Mock()
    registry.async_get_entity_id.side_effect = get_entity_id
    registry.async_update_entity.side_effect = update_entity

    with (
        patch(
            "custom_components.midea_ac_lan._async_backfill_mac_and_sn",
            new_callable=AsyncMock,
            return_value=True,
        ) as backfill,
        patch(
            "custom_components.midea_ac_lan.er.async_get",
            return_value=registry,
        ),
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)
        assert entry.version == 2
        assert entry.minor_version == 4
        assert entry.options == {
            CONF_SWITCHES: ["function_num", "work_status"],
        }
        assert entities == {current_unique_id: existing_entity_id}

        hass.config_entries.async_update_entry.reset_mock()
        registry.reset_mock()
        backfill.reset_mock()
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    backfill.assert_not_awaited()
    registry.async_update_entity.assert_not_called()
    hass.config_entries.async_update_entry.assert_not_called()
    assert entities == {current_unique_id: existing_entity_id}


@pytest.mark.parametrize("device_type", [DeviceType.E7, DeviceType.EB])
async def test_migrate_function_num_selection_and_entity(
    device_type: DeviceType,
) -> None:
    """Preserve released cooking-device options and entities during the rename."""
    hass = Mock()
    entry = config_entry(
        data=entry_data(**{CONF_TYPE: device_type}),
        options={CONF_SWITCHES: ["function_no", "work_status"]},
    )
    entry.minor_version = 2
    registry = Mock()
    registry.async_get_entity_id.return_value = "number.42_function_no"

    with patch(
        "custom_components.midea_ac_lan.er.async_get",
        return_value=registry,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    registry.async_update_entity.assert_called_once_with(
        "number.42_function_no",
        new_unique_id=f"{DOMAIN}.42_function_num",
    )
    # 2.2 -> 2.3 renames the control and advances the version; the chained
    # 2.3 -> 2.4 cloud-credential step then advances it again (no creds to lift).
    assert hass.config_entries.async_update_entry.call_args_list == [
        call(
            entry,
            options={CONF_SWITCHES: ["function_num", "work_status"]},
            minor_version=3,
        ),
        call(entry, minor_version=4),
    ]


async def test_migrate_function_num_legacy_entity_id() -> None:
    """Migrate a cooking entity that predates unique-id registry lookup."""
    hass = Mock()
    entry = config_entry(data=entry_data(**{CONF_TYPE: DeviceType.EB}))
    entry.minor_version = 2
    registry = Mock()
    registry.async_get_entity_id.return_value = None
    legacy_entry = Mock()
    legacy_entry.domain = Platform.NUMBER
    legacy_entry.platform = DOMAIN
    legacy_entry.config_entry_id = entry.entry_id
    legacy_entry.unique_id = f"{DOMAIN}.42_function_no"
    registry.async_get.return_value = legacy_entry

    with patch(
        "custom_components.midea_ac_lan.er.async_get",
        return_value=registry,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    registry.async_update_entity.assert_called_once_with(
        "number.42_function_no",
        new_unique_id=f"{DOMAIN}.42_function_num",
    )


@pytest.mark.parametrize(
    ("domain", "platform", "config_entry_id", "unique_id"),
    [
        (Platform.SENSOR, DOMAIN, "entry", f"{DOMAIN}.42_function_no"),
        (Platform.NUMBER, "other_domain", "entry", f"{DOMAIN}.42_function_no"),
        (Platform.NUMBER, DOMAIN, "other_entry", f"{DOMAIN}.42_function_no"),
        (Platform.NUMBER, DOMAIN, "entry", f"{DOMAIN}.42_function_num"),
    ],
)
async def test_migrate_function_num_rejects_unowned_legacy_entity_id(
    domain: Platform,
    platform: str,
    config_entry_id: str,
    unique_id: str,
) -> None:
    """Do not rewrite an entity-ID fallback that is not the legacy entity."""
    hass = Mock()
    entry = config_entry(data=entry_data(**{CONF_TYPE: DeviceType.EB}))
    entry.minor_version = 2
    registry = Mock()
    registry.async_get_entity_id.return_value = None
    legacy_entry = Mock()
    legacy_entry.domain = domain
    legacy_entry.platform = platform
    legacy_entry.config_entry_id = config_entry_id
    legacy_entry.unique_id = unique_id
    registry.async_get.return_value = legacy_entry

    with patch(
        "custom_components.midea_ac_lan.er.async_get",
        return_value=registry,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    registry.async_update_entity.assert_not_called()


@pytest.mark.parametrize("device_id", [None, 42])
async def test_migrate_function_num_without_legacy_entity(
    device_id: int | None,
) -> None:
    """Complete migration when no prior cooking entity registry entry exists."""
    hass = Mock()
    entry = config_entry(
        data=entry_data(
            **{CONF_TYPE: DeviceType.EB, CONF_DEVICE_ID: device_id},
        ),
    )
    entry.minor_version = 2
    registry = Mock()
    registry.async_get_entity_id.return_value = None
    registry.async_get.return_value = None

    with patch(
        "custom_components.midea_ac_lan.er.async_get",
        return_value=registry,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    registry.async_update_entity.assert_not_called()
    assert hass.config_entries.async_update_entry.call_args_list == [
        call(entry, minor_version=3),
        call(entry, minor_version=4),
    ]


async def test_migrate_non_cooking_entry_advances_to_latest_minor_version() -> None:
    """Advance other device entries without applying cooking-device migration."""
    hass = Mock()
    entry = config_entry(
        data=entry_data(**{CONF_TYPE: DeviceType.AC}),
        options={CONF_SWITCHES: ["function_no"]},
    )
    entry.minor_version = 2

    with patch("custom_components.midea_ac_lan.er.async_get") as async_get_registry:
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    async_get_registry.assert_not_called()
    # 2.2 -> 2.3 (non-cooking: no rename) then the chained 2.3 -> 2.4 step.
    assert hass.config_entries.async_update_entry.call_args_list == [
        call(entry, minor_version=3),
        call(entry, minor_version=4),
    ]


async def test_migrate_lifts_cloud_credentials_and_prunes_options() -> None:
    """2.3 -> 2.4 lifts legacy options credentials and prunes them from the entry."""
    hass = Mock(data={})
    hass.async_add_executor_job = AsyncMock()
    entry = config_entry(
        options={
            CONF_ACCOUNT: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERVER: "SmartHome",
            CONF_SWITCHES: ["power"],
        },
    )
    entry.minor_version = 3

    assert await midea_ac_lan.async_migrate_entry(hass, entry)

    # The legacy per-entry credentials are lifted into the shared account.json.
    hass.async_add_executor_job.assert_awaited_once_with(
        midea_ac_lan.lift_account_credentials,
        hass,
        entry,
    )
    # The three credential keys are stripped; unrelated options stay.
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        minor_version=4,
        options={CONF_SWITCHES: ["power"]},
    )


async def test_deferred_backfill_still_lifts_cloud_credentials() -> None:
    """Lift and prune cloud credentials even when the 2.1 backfill defers."""
    hass = Mock(data={})
    hass.async_add_executor_job = AsyncMock()
    entry = config_entry(
        data=entry_data(**{CONF_TYPE: DeviceType.AC}),
        options={
            CONF_ACCOUNT: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERVER: "SmartHome",
            CONF_SWITCHES: ["power"],
        },
    )
    entry.minor_version = 1

    with patch(
        "custom_components.midea_ac_lan._async_backfill_mac_and_sn",
        new_callable=AsyncMock,
        return_value=False,
    ):
        assert await midea_ac_lan.async_migrate_entry(hass, entry)

    # The credentials are lifted into account.json despite the deferred backfill.
    hass.async_add_executor_job.assert_awaited_once_with(
        midea_ac_lan.lift_account_credentials,
        hass,
        entry,
    )
    # They are pruned from the entry options without advancing the minor version,
    # so the entry stays at 2.1 for the mac/sn backfill to retry next start.
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        options={CONF_SWITCHES: ["power"]},
    )
    assert entry.minor_version == 1


@pytest.mark.parametrize(
    "data",
    [
        {CONF_TYPE: CONF_ACCOUNT},
        {CONF_MAC: "aabbccddeeff"},
        {CONF_SN: "00000000000000000000000000000000"},
        {CONF_IP_ADDRESS: None, CONF_DEVICE_ID: 1},
        {CONF_IP_ADDRESS: "192.0.2.1", CONF_DEVICE_ID: None},
    ],
)
async def test_backfill_early_success(data: dict[str, object]) -> None:
    """Skip discovery when identity or lookup fields make it unnecessary."""
    hass = Mock()
    entry = config_entry(data=data)
    assert await midea_ac_lan._async_backfill_mac_and_sn(hass, entry)
    hass.async_add_executor_job.assert_not_called()


async def test_backfill_discovery_results() -> None:
    """Honor option IP, update found identity, and retry missing/error results."""
    data = {
        CONF_TYPE: 1,
        CONF_DEVICE_ID: 42,
        CONF_IP_ADDRESS: "192.0.2.1",
    }
    entry = config_entry(data=data, options={CONF_IP_ADDRESS: "192.0.2.2"})
    hass = Mock()
    hass.async_add_executor_job = AsyncMock(
        return_value={42: {CONF_MAC: "aabb", CONF_SN: "serial"}},
    )
    assert await midea_ac_lan._async_backfill_mac_and_sn(hass, entry)
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={**data, CONF_MAC: "aabb", CONF_SN: "serial"},
    )

    hass.async_add_executor_job.return_value = {}
    assert not await midea_ac_lan._async_backfill_mac_and_sn(hass, entry)
    hass.async_add_executor_job.side_effect = OSError("offline")
    assert not await midea_ac_lan._async_backfill_mac_and_sn(hass, entry)


async def test_backfill_executes_discovery_callable() -> None:
    """Run discovery through Home Assistant's executor callable."""
    data = {
        CONF_TYPE: 1,
        CONF_DEVICE_ID: 42,
        CONF_IP_ADDRESS: "192.0.2.1",
    }
    entry = config_entry(data=data)
    hass = Mock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda target: target())
    with patch.object(
        midea_ac_lan,
        "discover",
        return_value={42: {CONF_MAC: "aabb", CONF_SN: "serial"}},
    ) as discover_mock:
        assert await midea_ac_lan._async_backfill_mac_and_sn(hass, entry)

    discover_mock.assert_called_once_with(ip_address="192.0.2.1")


async def test_backfill_manufacturer_code_from_lan_discovery() -> None:
    """Persist integer LAN identity so existing Toshiba entries are gated."""
    data = {
        CONF_TYPE: DeviceType.CA,
        CONF_DEVICE_ID: 42,
        CONF_IP_ADDRESS: "192.0.2.1",
    }
    entry = config_entry(data=data, options={CONF_IP_ADDRESS: "192.0.2.2"})
    hass = Mock()
    hass.async_add_executor_job = AsyncMock(
        return_value={42: {CONF_MANUFACTURER_CODE: 8}},
    )

    assert await midea_ac_lan._async_backfill_manufacturer_code(hass, entry)
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={**data, CONF_MANUFACTURER_CODE: "0008"},
    )

    hass.async_add_executor_job.return_value = {42: {}}
    assert not await midea_ac_lan._async_backfill_manufacturer_code(hass, entry)

    hass.async_add_executor_job.return_value = {}
    assert not await midea_ac_lan._async_backfill_manufacturer_code(hass, entry)


@pytest.mark.parametrize(
    "data",
    [
        {CONF_DEVICE_ID: 42},
        {CONF_IP_ADDRESS: "192.0.2.1"},
    ],
)
async def test_backfill_manufacturer_code_unavailable(
    data: dict[str, object],
) -> None:
    """Leave identity unknown when lookup inputs or discovery are unavailable."""
    hass = Mock()
    entry = config_entry(data=data)
    assert not await midea_ac_lan._async_backfill_manufacturer_code(hass, entry)

    entry = config_entry(
        data={CONF_DEVICE_ID: 42, CONF_IP_ADDRESS: "192.0.2.1"},
    )
    hass.async_add_executor_job = AsyncMock(side_effect=OSError("offline"))
    assert not await midea_ac_lan._async_backfill_manufacturer_code(hass, entry)


@pytest.mark.parametrize(
    ("raw_code", "canonical_code", "needs_backfill"),
    [
        (None, None, True),
        ("", None, True),
        ("0008", "0008", False),
        ("8", "0008", False),
        (8, "0008", False),
    ],
)
async def test_prepare_manufacturer_code(
    raw_code: object,
    canonical_code: str | None,
    needs_backfill: bool,
) -> None:
    """Normalize legacy identities and discover only genuinely unknown ones."""
    data = {
        CONF_DEVICE_ID: 42,
        CONF_IP_ADDRESS: "192.0.2.1",
        CONF_MANUFACTURER_CODE: raw_code,
    }
    entry = config_entry(data=data)
    hass = Mock()
    with patch.object(
        midea_ac_lan,
        "_async_backfill_manufacturer_code",
        new_callable=AsyncMock,
        return_value=True,
    ) as backfill:
        assert await midea_ac_lan._async_prepare_manufacturer_code(hass, entry)

    if needs_backfill:
        backfill.assert_awaited_once_with(hass, entry)
        hass.config_entries.async_update_entry.assert_not_called()
    else:
        backfill.assert_not_awaited()
        if raw_code == canonical_code:
            hass.config_entries.async_update_entry.assert_not_called()
        else:
            hass.config_entries.async_update_entry.assert_called_once_with(
                entry,
                data={**data, CONF_MANUFACTURER_CODE: canonical_code},
            )


async def test_migrate_device_identifiers() -> None:
    """Update only the first identifier-bearing device entry."""
    hass = Mock()
    entry = config_entry()
    registry = Mock()
    device_one = SimpleNamespace(id="one", identifiers=[(DOMAIN, 123), ("x", 2)])
    device_two = SimpleNamespace(id="two", identifiers={(DOMAIN, 456)})
    with (
        patch("custom_components.midea_ac_lan.dr.async_get", return_value=registry),
        patch(
            "custom_components.midea_ac_lan.dr.async_entries_for_config_entry",
            return_value=[device_one, device_two],
        ),
    ):
        await midea_ac_lan._async_migrate_device_identifiers(hass, entry)
    registry.async_update_device.assert_called_once_with(
        device_id="one",
        new_identifiers={(DOMAIN, "123")},
    )


async def test_migrate_device_identifiers_without_entries() -> None:
    """Do nothing when the config entry has no device-registry entry."""
    with (
        patch(
            "custom_components.midea_ac_lan.dr.async_get",
            return_value=Mock(),
        ) as get_registry,
        patch(
            "custom_components.midea_ac_lan.dr.async_entries_for_config_entry",
            return_value=[],
        ),
    ):
        await midea_ac_lan._async_migrate_device_identifiers(Mock(), config_entry())
    get_registry.return_value.async_update_device.assert_not_called()


async def test_migrate_device_identifiers_skips_empty_entry() -> None:
    """Continue to the next registry device when one has no identifiers."""
    registry = Mock()
    entries = [
        SimpleNamespace(id="empty", identifiers=[]),
        SimpleNamespace(id="found", identifiers=[(DOMAIN, 456)]),
    ]
    with (
        patch("custom_components.midea_ac_lan.dr.async_get", return_value=registry),
        patch(
            "custom_components.midea_ac_lan.dr.async_entries_for_config_entry",
            return_value=entries,
        ),
    ):
        await midea_ac_lan._async_migrate_device_identifiers(Mock(), config_entry())
    registry.async_update_device.assert_called_once_with(
        device_id="found",
        new_identifiers={(DOMAIN, "456")},
    )


def test_load_tls_cert_missing_or_invalid() -> None:
    """Return None when the per-device record is absent or not a mapping."""
    hass = Mock()
    hass.config.path.return_value = "/config/.storage/midea_ac_lan/42.json"
    with patch.object(midea_ac_lan.Path, "exists", return_value=False):
        assert midea_ac_lan._load_tls_cert(hass, 42) is None
    with (
        patch.object(midea_ac_lan.Path, "exists", return_value=True),
        patch.object(midea_ac_lan, "load_json", return_value=[]),
    ):
        assert midea_ac_lan._load_tls_cert(hass, 42) is None


def test_load_tls_cert_restores_storage() -> None:
    """Deserialize certificate material from the device JSON record."""
    hass = Mock()
    hass.config.path.return_value = "/config/.storage/midea_ac_lan/42.json"
    bundle = Mock()
    stored = {"tls": "material"}
    with (
        patch.object(midea_ac_lan.Path, "exists", return_value=True),
        patch.object(midea_ac_lan, "load_json", return_value=stored),
        patch.object(
            midea_ac_lan,
            "cert_bundle_from_storage",
            return_value=bundle,
        ) as restore,
    ):
        assert midea_ac_lan._load_tls_cert(hass, 42) is bundle
    restore.assert_called_once_with(stored)


async def test_async_setup_entry_tls_missing_certificate_fails() -> None:
    """Reject a TLS entry when its persisted certificate is missing."""
    hass, _, _ = setup_hass(None)
    hass.async_add_executor_job.side_effect = lambda func, *args: func(*args)
    entry = config_entry(
        data=entry_data(**{CONF_TLS: True, CONF_PROTOCOL: ProtocolVersion.V3}),
    )
    with patch.object(
        midea_ac_lan,
        "_load_tls_cert",
        return_value=None,
    ):
        assert not await midea_ac_lan.async_setup_entry(hass, entry)
    hass.async_add_import_executor_job.assert_not_awaited()


async def test_async_setup_entry_tls_success_threads_cert_bundle() -> None:
    """Provision a certificate and pass the bundle to device_selector."""
    device = Mock()
    device.device_type = 1
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    hass, _, _ = setup_hass(device)
    hass.async_add_executor_job.side_effect = lambda func, *args: func(*args)
    bundle = Mock()
    entry = config_entry(
        data=entry_data(**{CONF_TLS: True, CONF_PROTOCOL: ProtocolVersion.V3}),
    )
    with (
        patch.object(midea_ac_lan, "_load_tls_cert", return_value=bundle),
        patch.object(midea_ac_lan, "load_account_credentials", return_value={}),
        patch.object(midea_ac_lan, "build_cloud_sender", return_value=None),
        patch.object(midea_ac_lan, "MIDEA_DEVICES", {1: {"entities": {}}}),
        patch.object(midea_ac_lan, "_remove_unsupported_entities"),
    ):
        assert await midea_ac_lan.async_setup_entry(hass, entry)
    # device_selector's trailing args are (cert_bundle, cloud_send_factory,
    # cloud_only). Without cloud control the bundle is still threaded and the
    # device stays on its LAN path.
    args = hass.async_add_import_executor_job.await_args.args
    assert args[-3] is bundle
    assert args[-2] is None
    assert args[-1] is False


async def test_async_setup_entry_tls_cloud_control_threads_factory(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Route a dead-LAN TLS device over the cloud transparent sender."""
    device = Mock()
    device.device_type = 1
    device.device_id = 42
    device.model = "MODEL"
    device.subtype = 1
    hass, _, _ = setup_hass(device)
    hass.async_add_executor_job.side_effect = lambda func, *args: func(*args)
    bundle = Mock()
    sender = Mock()
    credentials = {CONF_ACCOUNT: "user@example.com", "password": "secret"}
    entry = config_entry(
        data=entry_data(**{CONF_TLS: True, CONF_PROTOCOL: ProtocolVersion.V3}),
    )
    with (
        patch.object(midea_ac_lan, "_load_tls_cert", return_value=bundle),
        patch.object(
            midea_ac_lan,
            "load_account_credentials",
            return_value=credentials,
        ),
        patch.object(
            midea_ac_lan,
            "build_cloud_sender",
            return_value=sender,
        ) as build_sender,
        patch.object(midea_ac_lan, "MIDEA_DEVICES", {1: {"entities": {}}}),
        patch.object(midea_ac_lan, "_remove_unsupported_entities"),
        caplog.at_level(logging.DEBUG, logger="custom_components.midea_ac_lan"),
    ):
        assert await midea_ac_lan.async_setup_entry(hass, entry)
    # The lifted credentials are cached for the on-loop report coordinators.
    assert hass.data[DOMAIN][CLOUD_CREDENTIALS] is credentials
    build_sender.assert_called_once_with(hass, entry, 42)
    # A cloud-controlled device threads the sender and runs cloud-only.
    args = hass.async_add_import_executor_job.await_args.args
    assert args[-3] is bundle
    assert args[-2] is sender
    assert args[-1] is True
    device.open.assert_awaited_once_with()
    # The setup logs a cloud-only marker so a debug log shows the run mode.
    assert any(
        "cloud-only control mode enabled" in record.message for record in caplog.records
    )


async def test_prepare_cloud_control_preserves_populated_cache() -> None:
    """Keep a seeded credential cache when this entry's own read came back empty."""
    hass = Mock()
    populated = {CONF_ACCOUNT: "user@example.com", CONF_SERVER: "SmartHome"}
    hass.data = {DOMAIN: {CLOUD_CREDENTIALS: populated}}
    # This entry raced ahead of the one that seeds account.json, so it reads no
    # account; the cache another entry already populated must survive.
    hass.async_add_executor_job = AsyncMock(return_value={CONF_ACCOUNT: None})

    with patch.object(midea_ac_lan, "build_cloud_sender", return_value=None):
        factory, cloud_only = await midea_ac_lan._prepare_cloud_control(
            hass,
            config_entry(),
            42,
        )

    assert factory is None
    assert cloud_only is False
    assert hass.data[DOMAIN][CLOUD_CREDENTIALS] is populated


async def test_prepare_cloud_control_caches_when_no_prior_account() -> None:
    """Seed the cache from an account-less read when nothing is cached yet."""
    hass = Mock()
    hass.data = {}
    credentials = {CONF_ACCOUNT: None, CONF_PASSWORD: None, CONF_SERVER: None}
    hass.async_add_executor_job = AsyncMock(return_value=credentials)

    with patch.object(midea_ac_lan, "build_cloud_sender", return_value=None):
        factory, cloud_only = await midea_ac_lan._prepare_cloud_control(
            hass,
            config_entry(),
            42,
        )

    assert factory is None
    assert cloud_only is False
    # Even an account-less read is cached so resolve_cloud_credentials later finds
    # a mapping instead of a missing key.
    assert hass.data[DOMAIN][CLOUD_CREDENTIALS] is credentials


async def test_v3_cloud_only_requires_sender() -> None:
    """Empty LAN keys are valid only with an explicit cloud sender."""
    hass, _, _ = setup_hass(None)
    entry = config_entry(
        data=entry_data(
            **{
                CONF_PROTOCOL: ProtocolVersion.V3,
                CONF_CLOUD_CONTROL: True,
            },
        ),
    )
    with (
        patch.object(midea_ac_lan, "build_cloud_sender", return_value=None),
        pytest.raises(midea_ac_lan.ConfigEntryNotReady),
    ):
        await midea_ac_lan.async_setup_entry(hass, entry)
    hass.async_add_import_executor_job.assert_not_awaited()
    sender = AsyncMock()
    with patch.object(midea_ac_lan, "build_cloud_sender", return_value=sender):
        assert not await midea_ac_lan.async_setup_entry(hass, entry)
    assert hass.async_add_import_executor_job.await_args.args[-2:] == (sender, True)
