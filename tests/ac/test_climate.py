"""Tests for AC climate commands and temperature-unit adaptation."""

from threading import get_ident
from unittest.mock import Mock, call, patch

import pytest
from homeassistant.components.climate import PRESET_ECO, PRESET_NONE, SWING_VERTICAL
from homeassistant.const import (
    ATTR_TEMPERATURE,
    PRECISION_HALVES,
    PRECISION_WHOLE,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from midealan.const import ProtocolVersion
from midealan.devices.ac import DeviceAttributes as ACAttributes
from midealan.devices.ac import MideaACDevice
from midealan.devices.ac.message import StateSet

from custom_components.midea_ac_lan import async_setup
from custom_components.midea_ac_lan.climate import MideaACClimate
from custom_components.midea_ac_lan.const import DEVICES, DOMAIN
from tests.helpers import DeviceFactory, InstallConfig
from tests.test_climate import config_entry, make_ac


def _ac_device() -> MideaACDevice:
    """Build a real AC device without opening a connection."""
    return MideaACDevice(
        name="AC",
        device_id=1,
        ip_address="192.0.2.10",
        port=6444,
        token="",
        key="",
        device_protocol=ProtocolVersion.V3,
        model="22040057",
        subtype=44204,
        customize="",
    )


def test_ac_cancel_preset_before_reply() -> None:
    """Cancel ECO while HA still reports no preset, without duplicate writes."""
    device = _ac_device()
    entity = MideaACClimate(device, "climate", config_entry())
    with patch.object(device, "build_send") as send:
        entity.set_preset_mode(PRESET_ECO)
        assert entity.preset_mode == PRESET_NONE
        entity.set_preset_mode(PRESET_NONE)
        entity.set_preset_mode(PRESET_NONE)

    assert [write.args[0].eco_mode for write in send.call_args_list] == [True, False]


def test_ac_cancel_preset_with_older_library(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear only a reported preset when the installed library lacks the helper."""
    monkeypatch.delattr(MideaACDevice, "clear_climate_preset", raising=False)
    device = _ac_device()
    entity = MideaACClimate(device, "climate", config_entry())
    with patch.object(device, "set_attribute") as write:
        entity.set_preset_mode(PRESET_NONE)
        write.assert_not_called()
        device._attributes[ACAttributes.eco_mode] = True
        entity.set_preset_mode(PRESET_NONE)
        write.assert_called_once_with(attr="eco_mode", value=False)


async def test_ac_fan_service_then_climate_swing(hass: HomeAssistant) -> None:
    """Keep an unconfirmed fan setting across consecutive service and entity writes."""
    device = _ac_device()
    device.set_available()
    device._attributes[ACAttributes.fan_speed] = 40
    await async_setup(hass, {})
    hass.data[DOMAIN][DEVICES] = {device.device_id: device}
    entity = MideaACClimate(device, "climate", config_entry())
    loop_thread = get_ident()
    writes: list[StateSet] = []

    def capture(message: StateSet) -> None:
        assert get_ident() != loop_thread
        writes.append(message)

    with patch.object(device, "build_send", side_effect=capture):
        await hass.services.async_call(
            DOMAIN,
            "set_attribute",
            {"device_id": device.device_id, "attribute": "fan_speed", "value": 60},
            blocking=True,
        )
        await hass.async_add_executor_job(entity.set_swing_mode, SWING_VERTICAL)

    fan, swing = writes
    assert fan.fan_speed == swing.fan_speed == 60
    assert swing.swing_vertical
    assert device.get_attribute(ACAttributes.fan_speed) == 40


def enable_fahrenheit_api(device: Mock) -> None:
    """Stub the library's public setpoint API for integration unit tests."""
    device.uses_fahrenheit_setpoint = True
    forward = {16.0: 60.0, 16.5: 61.0, 18.5: 65.0, 31.5: 89.0, 32.0: 89.6}
    reverse = {60.0: 16.0, 61.0: 16.5, 65.0: 18.5, 82.0: 28.0, 89.0: 31.5}
    device.target_temperature_for_display.side_effect = lambda value: (
        forward.get(value, value * 9 / 5 + 32)
        if device.uses_fahrenheit_setpoint
        else value
    )
    device.target_temperature_from_display.side_effect = lambda value: (
        reverse.get(value, (value - 32) * 5 / 9)
        if device.uses_fahrenheit_setpoint
        else value
    )


@pytest.mark.parametrize("model", ["00000Q11", "00000Q15", "20601026"])
def test_ac_lua_fahrenheit_lookup_api_controls_display(
    model: str,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use library conversion APIs regardless of model/subtype naming."""
    entity, device, _ = make_ac(
        device_factory,
        install_config,
        attributes={
            ACAttributes.target_temperature: 16.5,
            ACAttributes.indoor_temperature: 19.0,
        },
        model=model,
        subtype=999,
    )
    enable_fahrenheit_api(device)

    assert entity.native_temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert entity.native_target_temperature == 61
    assert entity.native_current_temperature == pytest.approx(66.2)
    assert entity.target_temperature_step == PRECISION_WHOLE
    device.target_temperature_for_display.assert_called_once_with(16.5)


def test_ac_lua_fahrenheit_lookup_commands_and_live_unit(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Delegate setpoint conversion and follow the library's live unit flag."""
    entity, device, _ = make_ac(
        device_factory,
        install_config,
        attributes={
            ACAttributes.target_temperature: 18.5,
            ACAttributes.min_temperature: 16.0,
            ACAttributes.max_temperature: 31.5,
        },
        model="00000Q15",
    )
    enable_fahrenheit_api(device)

    assert entity.native_target_temperature == 65
    assert entity.min_temp == 60
    assert entity.max_temp == 89
    assert entity.native_target_temperature_low == 60
    assert entity.native_target_temperature_high == 89
    entity.set_temperature(**{ATTR_TEMPERATURE: 65})
    device.set_target_temperature.assert_called_once_with(
        target_temperature=18.5,
        mode=None,
        zone=None,
    )

    device.uses_fahrenheit_setpoint = False
    assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS
    assert entity.native_target_temperature == pytest.approx(18.5)
    assert entity.min_temp == pytest.approx(16.0)
    assert entity.max_temp == pytest.approx(31.5)
    assert entity.target_temperature_step == PRECISION_HALVES


def test_ac_model_24_without_library_support_keeps_celsius(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """The integration does not infer lookup support from model 24."""
    entity, device, _ = make_ac(
        device_factory,
        install_config,
        attributes={
            ACAttributes.temp_fahrenheit: True,
            ACAttributes.target_temperature: 18.5,
            ACAttributes.indoor_temperature: 19.0,
        },
        model="24",
    )

    assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS
    assert entity.native_target_temperature == pytest.approx(18.5)
    assert entity.native_current_temperature == pytest.approx(19.0)
    assert entity.target_temperature_step == PRECISION_HALVES
    entity.set_temperature(**{ATTR_TEMPERATURE: 65})
    device.set_target_temperature.assert_called_once_with(
        target_temperature=65.0,
        mode=None,
        zone=None,
    )


def test_ac_lua_fahrenheit_lookup_fallbacks(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Keep physical readings arithmetic and use API fallback conversions."""
    entity, device, _ = make_ac(
        device_factory,
        install_config,
        attributes={
            ACAttributes.target_temperature: 32.0,
            ACAttributes.indoor_temperature: None,
        },
        model="00000Q15",
    )
    enable_fahrenheit_api(device)

    assert entity.native_target_temperature == pytest.approx(89.6)
    assert entity.native_current_temperature is None
    entity.set_temperature(**{ATTR_TEMPERATURE: 100})
    assert device.set_target_temperature.call_args == call(
        target_temperature=38.0,
        mode=None,
        zone=None,
    )

    device.uses_fahrenheit_setpoint = False
    assert entity.native_target_temperature == pytest.approx(32.0)
    entity.set_temperature(**{ATTR_TEMPERATURE: 20})
    assert device.set_target_temperature.call_args_list[-1] == call(
        target_temperature=20.0,
        mode=None,
        zone=None,
    )
