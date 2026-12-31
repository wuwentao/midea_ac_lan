"""BB indoor air quality entities."""

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.const import CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan.const import supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.sensor import MideaSensor, async_setup_entry
from tests.helpers import DeviceFactory, InstallConfig, setup_context


@pytest.mark.parametrize(
    ("attribute", "sample", "unit"),
    [
        (ACAttributes.indoor_co2, 729, "ppm"),
        (ACAttributes.indoor_pm25, 21, CONCENTRATION_MICROGRAMS_PER_CUBIC_METER),
        (ACAttributes.indoor_tvoc, 416, None),
    ],
)
def test_bb_air_quality(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
    attribute: ACAttributes,
    sample: int,
    unit: str | None,
) -> None:
    """Expose the reported indoor readings when the channel is reported."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert isinstance(entities, dict)
    config = entities[attribute]
    assert supports_device("22396923", 1, config)
    assert supports_device("22396923", 2, config)
    assert supports_device("UNKNOWN", 37, config)
    assert config["required_attribute"] == attribute
    assert config.get("unit") == unit
    install_config({attribute.value: config})
    device, values = device_factory(attributes={attribute.value: sample})
    entity = MideaSensor(device, attribute.value)
    assert entity.native_value == sample
    values[attribute.value] = 0
    assert entity.native_value == 0


async def test_late_air_quality_reports(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Add newly reported sensors once and discard queued work on unload."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert isinstance(entities, dict)
    keys = ("indoor_pm25", "indoor_tvoc", "indoor_co2")
    install_config({key: entities[key] for key in keys})
    device, values = device_factory(attributes={"indoor_co2": 729})
    hass, entry, add = setup_context(device)
    entry.async_on_unload = Mock()
    await async_setup_entry(hass, entry, add)
    assert [sensor._entity_key for sensor in add.call_args.args[0]] == ["indoor_co2"]
    report = device.register_update.call_args.args[0]
    report({"power": True})
    values["indoor_pm25"] = 21
    report(values)
    report(values)
    await asyncio.sleep(0)
    assert add.call_count == 2
    assert [sensor._entity_key for sensor in add.call_args.args[0]] == ["indoor_pm25"]
    values["indoor_tvoc"] = 416
    report(values)
    entry.async_on_unload.call_args.args[0]()
    await asyncio.sleep(0)
    assert add.call_count == 2
    device.unregister_update.assert_called_once_with(report)
