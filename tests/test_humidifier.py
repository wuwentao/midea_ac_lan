"""Tests for Midea humidifier entities."""

from unittest.mock import Mock, call

import pytest
from homeassistant.components.humidifier import (
    HumidifierDeviceClass,
    HumidifierEntityFeature,
)
from homeassistant.const import Platform
from midealan.device import DeviceType

from custom_components.midea_ac_lan.humidifier import (
    MideaA1Humidifier,
    MideaFDHumidifier,
    MideaHumidifier,
    async_setup_entry,
)

from .helpers import DeviceFactory, InstallConfig, setup_context


@pytest.mark.parametrize(
    ("device_type", "expected_class"),
    [
        (DeviceType.A1, MideaA1Humidifier),
        (DeviceType.FD, MideaFDHumidifier),
    ],
)
async def test_async_setup_entry(
    device_type: int,
    expected_class: type[MideaHumidifier],
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Create the device-specific class for default and selected controls."""
    install_config(
        {
            "default": {"type": Platform.HUMIDIFIER, "default": True},
            "selected": {"type": Platform.HUMIDIFIER},
            "ignored": {"type": Platform.HUMIDIFIER},
            "wrong": {"type": Platform.SENSOR, "default": True},
        },
        device_type,
    )
    device, _ = device_factory(device_type=device_type)
    hass, entry, add_entities = setup_context(device, switches=["selected"])
    await async_setup_entry(hass, entry, add_entities)
    added = add_entities.call_args.args[0]
    assert [type(item) for item in added] == [expected_class, expected_class]
    assert [item._entity_key for item in added] == ["default", "selected"]


async def test_async_setup_entry_unknown_device_type(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Do not construct a generic humidifier for an unknown device type."""
    install_config({"main": {"type": Platform.HUMIDIFIER, "default": True}})
    device, _ = device_factory()
    hass, entry, add_entities = setup_context(device)
    await async_setup_entry(hass, entry, add_entities)
    add_entities.assert_called_once_with([])


@pytest.mark.parametrize(
    ("entity_class", "device_class"),
    [
        (MideaA1Humidifier, HumidifierDeviceClass.DEHUMIDIFIER),
        (MideaFDHumidifier, HumidifierDeviceClass.HUMIDIFIER),
    ],
)
def test_humidifier_properties_and_commands(
    entity_class: type[MideaHumidifier],
    device_class: HumidifierDeviceClass,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Expose humidity, mode, metadata, power, and setter commands."""
    device_type = DeviceType.A1 if entity_class is MideaA1Humidifier else DeviceType.FD
    install_config({"main": {"type": Platform.HUMIDIFIER}}, device_type)
    device, values = device_factory(
        device_type=device_type,
        attributes={
            "current_humidity": 45.5,
            "target_humidity": 55,
            "mode": "auto",
            "power": True,
        },
    )
    device.modes = ["auto", "sleep"]
    entity = entity_class(device, "main")

    assert entity.current_humidity == pytest.approx(45.5)
    assert entity.target_humidity == 55
    assert entity.mode == "auto"
    assert entity.available_modes == ["auto", "sleep"]
    assert entity.is_on
    assert entity._attr_min_humidity == 35
    assert entity._attr_max_humidity == 85
    assert entity.target_humidity_step == pytest.approx(1.0)
    assert entity._attr_device_class is device_class
    assert entity._attr_supported_features is HumidifierEntityFeature.MODES
    entity.set_humidity(60)
    entity.set_mode("sleep")
    entity.turn_on()
    entity.turn_off()
    assert device.set_attribute.call_args_list == [
        call("target_humidity", 60),
        call("mode", "sleep"),
        call(attr="power", value=True),
        call(attr="power", value=False),
    ]
    values["power"] = False
    assert not entity.is_on


def test_a1_humidifier_exposes_custom_humidity_step(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Expose the A1 library customization for diagnostics and future HA UI use."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(device_type=DeviceType.A1)
    device.humidity_step = 5.0

    entity = MideaA1Humidifier(device, "main")

    assert entity.target_humidity_step == pytest.approx(5.0)
    assert entity.extra_state_attributes["humidity_step"] == pytest.approx(5.0)


@pytest.mark.parametrize(
    ("requested", "expected"),
    [(51, 50), (52, 50), (53, 55), (54, 55), (58, 60)],
)
def test_a1_humidifier_rounds_custom_humidity_step(
    requested: int,
    expected: int,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Send only whole-step target humidity values to the A1 library."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(device_type=DeviceType.A1)
    device.humidity_step = 5.0
    entity = MideaA1Humidifier(device, "main")

    entity.set_humidity(requested)

    device.set_attribute.assert_called_once_with("target_humidity", expected)


def test_update_state_attached_and_detached(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Refresh attached entities and safely ignore pre-HA reports."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(device_type=DeviceType.A1)
    detached = MideaA1Humidifier(device, "main")
    detached.schedule_update_if_running = Mock()
    detached.update_state({})
    detached.schedule_update_if_running.assert_not_called()
    assert "Humidifier update_state skipped for None" in caplog.text
    assert "MideaA1Humidifier" in caplog.text

    attached = MideaA1Humidifier(device, "main")
    attached.hass = Mock()
    attached.schedule_update_if_running = Mock()
    attached.update_state({})
    attached.schedule_update_if_running.assert_called_once_with()


@pytest.mark.parametrize(
    ("entity_class", "device_type"),
    [
        (MideaA1Humidifier, DeviceType.A1),
        (MideaFDHumidifier, DeviceType.FD),
    ],
)
@pytest.mark.parametrize(
    ("tank", "expected_full"),
    [
        (101, True),
        (100.5, True),
        (100, True),
        (99.5, False),
        (99, False),
        (None, False),
    ],
)
def test_extra_state_attributes_tank_full(
    entity_class: type[MideaHumidifier],
    device_type: int,
    tank: float | None,
    expected_full: bool,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Expose the tank level and report full at 100 percent or more."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, device_type)

    attributes = {"tank": tank}
    if device_type == DeviceType.A1:
        # A1 devices receive tank_full directly from the library.
        attributes["tank_full"] = expected_full

    device, _ = device_factory(device_type=device_type, attributes=attributes)
    entity = entity_class(device, "main")

    attrs = entity.extra_state_attributes
    assert attrs["tank"] == tank
    assert attrs["tank_full"] is expected_full


@pytest.mark.parametrize(
    ("entity_class", "device_type"),
    [
        (MideaA1Humidifier, DeviceType.A1),
        (MideaFDHumidifier, DeviceType.FD),
    ],
)
def test_extra_state_attributes_tank_update(
    entity_class: type[MideaHumidifier],
    device_type: int,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Follow later device reports so tank_full turns on and off at 100 percent."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, device_type)

    attributes = {"tank": 99}
    if device_type == DeviceType.A1:
        attributes["tank_full"] = False

    device, values = device_factory(device_type=device_type, attributes=attributes)
    entity = entity_class(device, "main")

    assert entity.extra_state_attributes["tank_full"] is False

    values["tank"] = 100
    if device_type == DeviceType.A1:
        values["tank_full"] = True

    attrs = entity.extra_state_attributes
    assert attrs["tank"] == 100
    assert attrs["tank_full"] is True

    values["tank"] = 99
    if device_type == DeviceType.A1:
        values["tank_full"] = False

    attrs = entity.extra_state_attributes
    assert attrs["tank"] == 99
    assert attrs["tank_full"] is False


def test_extra_state_attributes_a1_delegation(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use the library-provided tank_full value for A1 devices."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(
        device_type=DeviceType.A1,
        attributes={"tank": 50, "tank_full": True},
    )
    entity = MideaA1Humidifier(device, "main")

    attrs = entity.extra_state_attributes
    assert attrs["tank"] == 50
    assert attrs["tank_full"] is True
