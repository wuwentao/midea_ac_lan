"""Native HA metadata, registration guards and bounded C3 control state."""

import json
from typing import Any, cast
from unittest.mock import Mock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import CONF_DEVICE_ID, CONF_SENSORS, Platform
from homeassistant.helpers.entity import EntityCategory

from custom_components.midea_ac_lan.climate import MideaC3Climate
from custom_components.midea_ac_lan.const import DEVICES, DOMAIN, supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.sensor import MideaSensor, async_setup_entry
from custom_components.midea_ac_lan.water_heater import MideaC3WaterHeater

C3 = 0xC3
ENERGY_SENSOR_COUNT = 56
RECORDER_ATTRIBUTE_LIMIT = 16384
TEST_POWER = 1234.56
ENERGY_CONFIGS = {
    str(key): config
    for key, config in cast(
        "dict[str, dict[str, Any]]",
        MIDEA_DEVICES[C3]["entities"],
    ).items()
    if config.get("models") == ["17100007"] and config.get("type") is Platform.SENSOR
}


def controller(attributes: dict[str, Any]) -> Mock:
    """Build a controller without credentials, network access or HA setup."""
    device = Mock()
    device.device_type = C3
    device.device_id = 1
    device.name = "Offline C3"
    device.model = "17100007"
    device.subtype = 195
    device.available = True
    device.temperature_step = 0.5
    device.attributes = attributes
    device.get_attribute.side_effect = lambda attr: attributes.get(str(attr))
    return device


@pytest.mark.parametrize("key", sorted(ENERGY_CONFIGS))
def test_native_sensor_metadata_and_value(key: str) -> None:
    """Check actual entity properties, not JSON strings that bypass HA validation."""
    config = ENERGY_CONFIGS[key]
    device = controller({key: 2.5})
    sensor = MideaSensor(device, key)
    assert sensor.native_value == pytest.approx(2.5)
    assert config["type"] == Platform.SENSOR
    assert sensor.entity_category is None or isinstance(
        sensor.entity_category,
        EntityCategory,
    )
    assert isinstance(sensor.state_class, SensorStateClass)
    assert sensor.device_class is None or isinstance(
        sensor.device_class,
        SensorDeviceClass,
    )
    assert config["required_attribute"] == key
    assert supports_device("17100007", 195, config)
    assert not supports_device("17100003", 195, config)
    assert not config.get("default")
    if sensor.device_class == SensorDeviceClass.POWER:
        assert sensor.native_unit_of_measurement == "kW"
    elif sensor.device_class == SensorDeviceClass.ENERGY:
        assert sensor.native_unit_of_measurement == "kWh"
    else:
        assert sensor.native_unit_of_measurement is None


async def test_optional_entities_require_matching_library_attributes() -> None:
    """The unchanged dependency pin remains importable before library release."""
    assert len(ENERGY_CONFIGS) == ENERGY_SENSOR_COUNT
    device = controller({})
    hass = Mock()
    hass.data = {DOMAIN: {DEVICES: {1: device}}}
    entry = Mock()
    entry.data = {CONF_DEVICE_ID: 1}
    entry.options = {
        CONF_SENSORS: ["heating_power_consumption", "dhw_power_consumption"],
    }
    add = Mock()
    await async_setup_entry(hass, entry, add)
    add.assert_called_once_with([])
    device.attributes.update(heating_power_consumption=1.5, dhw_power_consumption=0.0)
    await async_setup_entry(hass, entry, add)
    entities = add.call_args.args[0]
    assert len(entities) == len(entry.options[CONF_SENSORS])
    assert [entity.native_value for entity in entities] == [1.5, 0.0]


def test_current_unit_capacity_replaces_duplicate_heat_output() -> None:
    """Remove the duplicate while retaining the shared legacy diagnostic."""
    entities = cast("dict[str, dict[str, Any]]", MIDEA_DEVICES[C3]["entities"])
    assert "heat_output" not in entities
    config = entities["current_unit_capacity"]
    assert "device_class" not in config
    assert "unit" not in config
    assert config["entity_category"] == EntityCategory.DIAGNOSTIC


def test_control_entities_omit_churning_energy_telemetry() -> None:
    """Keep energy telemetry on dedicated sensors, off the control recorder row."""
    attributes: dict[str, Any] = dict.fromkeys(ENERGY_CONFIGS, TEST_POWER)
    attributes.update(zone1_power=True, dhw_power=False, zone_target_temp=[33.0, 25.0])
    device = controller(attributes)
    for entity in (
        MideaC3Climate(device, "climate_zone1", 0),
        MideaC3WaterHeater(device, "water_heater"),
    ):
        attrs = entity.extra_state_attributes
        # The control entity must not echo per-attribute energy telemetry: each
        # value is already a dedicated opt-in sensor, and dumping it here rewrote
        # the control entity's recorder row on every power refresh.
        assert all(key not in attrs for key in ENERGY_CONFIGS)
        # Whatever curated state remains stays well under recorder's per-row limit.
        assert len(json.dumps(attrs).encode()) < RECORDER_ATTRIBUTE_LIMIT
