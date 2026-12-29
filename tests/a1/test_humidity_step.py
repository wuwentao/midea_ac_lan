"""Tests for A1 target-humidity step customization."""

import pytest
from homeassistant.const import Platform
from midealan.const import DeviceType

from custom_components.midea_ac_lan.humidifier import MideaA1Humidifier
from tests.helpers import DeviceFactory, InstallConfig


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
    [(51, 50), (52, 50), (53, 55), (54, 55), (58, 60), (85, 85)],
)
def test_a1_humidifier_rounds_custom_humidity_step(
    requested: int,
    expected: int,
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Send only whole-step target humidity values within the A1 range."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(device_type=DeviceType.A1)
    device.humidity_step = 5.0
    entity = MideaA1Humidifier(device, "main")

    entity.set_humidity(requested)

    device.set_attribute.assert_called_once_with("target_humidity", expected)


def test_a1_humidifier_uses_highest_valid_custom_step(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Keep a rounded custom step within the A1 range and step size."""
    install_config({"main": {"type": Platform.HUMIDIFIER}}, DeviceType.A1)
    device, _ = device_factory(device_type=DeviceType.A1)
    device.humidity_step = 10.0
    entity = MideaA1Humidifier(device, "main")

    entity.set_humidity(85)

    device.set_attribute.assert_called_once_with("target_humidity", 80)
