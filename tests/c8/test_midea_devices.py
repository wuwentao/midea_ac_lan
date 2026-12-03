"""Tests for the Midea C8 (beverage cooler) device registry integration."""

import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock

import pytest
from homeassistant.const import Platform
from midealan.const import DeviceType
from midealan.devices.c8 import DeviceAttributes

from custom_components.midea_ac_lan.binary_sensor import MideaBinarySensor
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.number import MideaNumber
from custom_components.midea_ac_lan.select import MideaSelect
from custom_components.midea_ac_lan.sensor import MideaSensor
from custom_components.midea_ac_lan.switch import MideaSwitch

TRANSLATIONS_DIR = (
    Path(__file__).parents[2] / "custom_components" / "midea_ac_lan" / "translations"
)
MODES = ["none", "red_wine", "white_wine", "sparkling", "beer"]


def c8_entities() -> dict[DeviceAttributes, dict[str, Any]]:
    """Return the C8 entity registry with its concrete type."""
    return cast(
        "dict[DeviceAttributes, dict[str, Any]]",
        MIDEA_DEVICES[DeviceType.C8]["entities"],
    )


def c8_device(values: dict[str, object] | None = None) -> Mock:
    """Build a minimal C8 device for the generic entity classes."""
    device = Mock()
    device.device_type = DeviceType.C8
    device.device_id = 1
    device.name = "C8 test device"
    device.available = True
    device.model = "test"
    device.subtype = 56
    device.preset_modes = MODES
    attributes = values or {}

    def get_attribute(attr: str) -> object:
        return attributes.get(attr)

    device.get_attribute.side_effect = get_attribute
    return device


def test_c8_registry_covers_every_library_attribute() -> None:
    """Every library attribute has exactly one entity."""
    assert set(c8_entities()) == set(DeviceAttributes)


def test_c8_default_entities() -> None:
    """Only the controls and the cabinet temperature are created without opt-in."""
    assert {
        attribute
        for attribute, config in c8_entities().items()
        if config.get("default")
    } == {
        DeviceAttributes.target_temperature,
        DeviceAttributes.mode,
        DeviceAttributes.turbo,
        DeviceAttributes.current_temperature,
    }


def test_c8_raw_and_counter_entities_start_disabled() -> None:
    """Counters and raw readings are diagnostic and disabled by default."""
    assert {
        attribute
        for attribute, config in c8_entities().items()
        if config.get("entity_registry_enabled_default") is False
    } == {
        DeviceAttributes.uptime,
        DeviceAttributes.defrost_time,
        DeviceAttributes.aux_load_time,
        DeviceAttributes.fan_time,
        DeviceAttributes.light_time,
        DeviceAttributes.cabinet_sensor_raw,
        DeviceAttributes.defrost_sensor_raw,
        DeviceAttributes.ambient_sensor_raw,
    }


def test_c8_translations_cover_every_locale() -> None:
    """Every entity and mode has a name in every locale."""
    paths = sorted(TRANSLATIONS_DIR.glob("*.json"))
    assert paths
    for path in paths:
        translations = json.loads(path.read_text(encoding="utf-8"))["entity"]
        for config in c8_entities().values():
            platform = str(config["type"])
            assert translations[platform][config["translation_key"]]["name"], path.name
        states = translations["select"]["mode"]["state"]
        assert all(states[mode] for mode in MODES), path.name


def test_c8_target_temperature_number() -> None:
    """The setpoint number is bounded and forwarded to the device."""
    device = c8_device({DeviceAttributes.target_temperature: 5})
    number = MideaNumber(device, DeviceAttributes.target_temperature)

    assert number.native_value == 5
    assert (number.native_min_value, number.native_max_value) == (-4, 18)
    assert number.native_step == 1
    number.set_native_value(8)

    device.set_attribute.assert_called_once_with(
        DeviceAttributes.target_temperature,
        8,
    )


def test_c8_mode_select() -> None:
    """The modes come from the device and the choice is forwarded to it."""
    device = c8_device({DeviceAttributes.mode: "beer"})
    select = MideaSelect(device, DeviceAttributes.mode)

    assert select.options == MODES
    assert select.current_option == "beer"
    select.select_option("red_wine")

    device.set_attribute.assert_called_once_with(DeviceAttributes.mode, "red_wine")


def test_c8_turbo_switch() -> None:
    """Turbo is a switch."""
    device = c8_device({DeviceAttributes.turbo: True})
    switch = MideaSwitch(device, DeviceAttributes.turbo)

    assert switch.is_on
    switch.turn_off()

    device.set_attribute.assert_called_once_with(
        attr=DeviceAttributes.turbo,
        value=False,
    )


@pytest.mark.parametrize(
    "attribute",
    [
        attribute
        for attribute, config in c8_entities().items()
        if config["type"] == Platform.SENSOR
    ],
)
def test_c8_sensors_report_the_device_value(attribute: DeviceAttributes) -> None:
    """Each sensor shows its attribute."""
    sensor = MideaSensor(c8_device({attribute: 7}), attribute)

    assert sensor.native_value == 7


@pytest.mark.parametrize(
    "attribute",
    [
        attribute
        for attribute, config in c8_entities().items()
        if config["type"] == Platform.BINARY_SENSOR
    ],
)
def test_c8_binary_sensors_report_the_device_value(
    attribute: DeviceAttributes,
) -> None:
    """Each binary sensor follows its attribute."""
    assert MideaBinarySensor(c8_device({attribute: True}), attribute).is_on
    assert not MideaBinarySensor(c8_device({attribute: False}), attribute).is_on
