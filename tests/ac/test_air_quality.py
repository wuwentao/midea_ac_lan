"""BB indoor air quality entities."""

import pytest
from homeassistant.const import CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan.const import supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.sensor import MideaSensor
from tests.helpers import DeviceFactory, InstallConfig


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
