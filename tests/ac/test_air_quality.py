"""Optional indoor air quality entities for central and split ACs."""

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
def test_ac_air_quality(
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
    assert supports_device("220F4047", 8, config)
    assert supports_device("UNKNOWN", 37, config)
    assert not config.get("default")
    assert config.get("unit") == unit
    install_config({attribute.value: config})
    device, values = device_factory(attributes={attribute.value: sample})
    entity = MideaSensor(device, attribute.value)
    assert entity.native_value == sample
    values[attribute.value] = 0
    assert entity.native_value == 0


async def test_optional_air_quality_sensors(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Only add selected sensors, even when readings arrive after reload."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert isinstance(entities, dict)
    keys = ("indoor_pm25", "indoor_tvoc", "indoor_co2")
    install_config({key: entities[key] for key in keys})
    device, values = device_factory(attributes={"indoor_co2": 729})
    hass, entry, add = setup_context(device)
    await async_setup_entry(hass, entry, add)
    add.assert_called_once_with([])
    hass, entry, add = setup_context(device, sensors=["indoor_pm25"])
    await async_setup_entry(hass, entry, add)
    (sensor,) = add.call_args.args[0]
    assert sensor._entity_key == "indoor_pm25"
    assert not sensor.available
    values["indoor_pm25"] = 0
    assert sensor.available
    assert sensor.native_value == 0
