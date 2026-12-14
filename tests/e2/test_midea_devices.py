"""Tests for E2 device entity configuration."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import cast
from unittest.mock import call, patch

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    Platform,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfVolume,
)
from homeassistant.helpers.entity import EntityCategory
from midealan.const import DeviceType
from midealan.devices.e2 import DeviceAttributes as E2Attributes

from custom_components.midea_ac_lan.const import (
    pending_mode_command,
    set_pending_mode_command,
    supports_device,
)
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.switch import MideaSwitch, async_setup_entry
from tests.helpers import DeviceFactory, InstallConfig, setup_context


async def test_async_setup_entry_uses_generic_switches_and_optional_entities(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use registry-configured switches while respecting optional selection."""
    install_config(
        {
            E2Attributes.eplus: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
            E2Attributes.efficient: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
            E2Attributes.memory: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
            "power": {"type": Platform.SWITCH},
        },
        DeviceType.E2,
    )
    device, _ = device_factory(
        device_type=DeviceType.E2,
        model="5100077J",
        subtype=0,
    )
    hass, entry, add_entities = setup_context(
        device,
        switches=[
            E2Attributes.eplus,
            E2Attributes.efficient,
            E2Attributes.memory,
            "power",
        ],
    )

    await async_setup_entry(hass, entry, add_entities)

    switches = add_entities.call_args.args[0]
    assert [item._entity_key for item in switches] == [
        E2Attributes.eplus,
        E2Attributes.efficient,
        E2Attributes.memory,
        "power",
    ]
    assert all(type(item) is MideaSwitch for item in switches)

    # E2 mode controls are optional even for the reported model/subtypes.
    entry.options["switches"] = []
    add_entities.reset_mock()
    await async_setup_entry(hass, entry, add_entities)
    assert add_entities.call_args.args[0] == []


def test_e2_mode_switch_does_not_clear_another_active_mode(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Do not send a shared mode-clear command for an inactive mode."""
    install_config(
        {
            E2Attributes.eplus: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
            E2Attributes.efficient: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
        },
        DeviceType.E2,
    )
    device, values = device_factory(
        device_type=DeviceType.E2,
        attributes={
            E2Attributes.eplus: False,
            E2Attributes.efficient: True,
        },
    )
    inactive = MideaSwitch(device, E2Attributes.eplus)
    active = MideaSwitch(device, E2Attributes.efficient)

    assert active.is_on is True
    inactive.turn_off()
    assert device.set_attribute.call_count == 0
    active.turn_off()
    assert device.set_attribute.call_args.kwargs == {
        "attr": E2Attributes.efficient,
        "value": False,
    }
    values[E2Attributes.efficient] = False
    active.turn_off()
    assert device.set_attribute.call_count == 1


def test_latest_pending_e2_mode_supersedes_previous_mode(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """A newer mode enable invalidates a prior mode's pending off exemption."""
    install_config(
        {
            E2Attributes.efficient: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
            E2Attributes.memory: {
                "type": Platform.SWITCH,
                "off_only_when_active": True,
            },
        },
        DeviceType.E2,
    )
    device, _ = device_factory(
        device_type=DeviceType.E2,
        attributes={
            E2Attributes.efficient: False,
            E2Attributes.memory: False,
        },
    )
    memory = MideaSwitch(device, E2Attributes.memory)
    efficient = MideaSwitch(device, E2Attributes.efficient)

    memory.turn_on()
    efficient.turn_on()
    memory.turn_off()

    assert device.set_attribute.call_args_list == [
        call(attr=E2Attributes.memory, value=True),
        call(attr=E2Attributes.efficient, value=True),
    ]


def test_concurrent_e2_mode_enables_preserve_pending_send_order(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Serialize pending tracking and writes from concurrent switch executors."""
    install_config(
        {
            mode: {"type": Platform.SWITCH, "off_only_when_active": True}
            for mode in (E2Attributes.memory, E2Attributes.efficient)
        },
        DeviceType.E2,
    )
    device, _ = device_factory(device_type=DeviceType.E2)
    memory = MideaSwitch(device, E2Attributes.memory)
    efficient = MideaSwitch(device, E2Attributes.efficient)
    memory_recorded, efficient_started, release_memory = Event(), Event(), Event()

    def record(
        device: object,
        attribute: str,
        value: bool | None,
        baseline: bool | None = None,
    ) -> None:
        set_pending_mode_command(device, attribute, value, baseline)
        if attribute == E2Attributes.memory and value:
            memory_recorded.set()
            assert release_memory.wait(5)

    def enable_efficient() -> None:
        efficient_started.set()
        efficient.turn_on()

    with (
        patch(
            "custom_components.midea_ac_lan.const.set_pending_mode_command",
            side_effect=record,
        ),
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        first = executor.submit(memory.turn_on)
        assert memory_recorded.wait(5)
        second = executor.submit(enable_efficient)
        try:
            assert efficient_started.wait(5)
            assert pending_mode_command(device) == (E2Attributes.memory, True)
        finally:
            release_memory.set()
        first.result(timeout=5)
        second.result(timeout=5)

    assert device.set_attribute.call_args_list == [
        call(attr=E2Attributes.memory, value=True),
        call(attr=E2Attributes.efficient, value=True),
    ]
    assert pending_mode_command(device) == (E2Attributes.efficient, True)
    memory.turn_off()
    assert device.set_attribute.call_count == 2
    efficient.turn_off()
    assert device.set_attribute.call_args == call(
        attr=E2Attributes.efficient,
        value=False,
    )


def test_eplus_switch_config() -> None:
    """Expose E2 Capacity Plus as a switch with its own translation."""
    entities = cast(
        "dict[E2Attributes, dict[str, object]]",
        MIDEA_DEVICES[DeviceType.E2]["entities"],
    )

    assert entities[E2Attributes.eplus] == {
        "type": Platform.SWITCH,
        "translation_key": "eplus",
        "name": "Capacity Plus",
        "icon": "mdi:water-plus",
        "off_only_when_active": True,
    }
    assert supports_device("OTHER", 0, entities[E2Attributes.eplus])
    assert supports_device("5100077J", 0, entities[E2Attributes.eplus])
    assert supports_device("5100077J", 255, entities[E2Attributes.eplus])


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        (
            E2Attributes.half_heat,
            {
                "type": Platform.BINARY_SENSOR,
                "translation_key": "half_heat",
                "name": "Half Tank Heating",
                "icon": "mdi:circle-half-full",
            },
        ),
        (
            E2Attributes.bottom_heat,
            {
                "type": Platform.BINARY_SENSOR,
                "translation_key": "bottom_elec_heat",
                "name": "Bottom Tank Heating",
                "icon": "mdi:heat-wave",
                "device_class": BinarySensorDeviceClass.RUNNING,
            },
        ),
        (
            E2Attributes.top_heat,
            {
                "type": Platform.BINARY_SENSOR,
                "translation_key": "top_elec_heat",
                "name": "Top Tank Heating",
                "icon": "mdi:heat-wave",
                "device_class": BinarySensorDeviceClass.RUNNING,
            },
        ),
        (
            E2Attributes.fast_hot_power,
            {
                "type": Platform.BINARY_SENSOR,
                "translation_key": "fast_hot_power",
                "name": "Fast Heating",
                "icon": "mdi:water-boiler",
                "device_class": BinarySensorDeviceClass.RUNNING,
            },
        ),
        (
            E2Attributes.water_flow,
            {
                "type": Platform.BINARY_SENSOR,
                "translation_key": "water_flow",
                "name": "Water Flow",
                "icon": "mdi:water-pump",
                "device_class": BinarySensorDeviceClass.RUNNING,
            },
        ),
        (
            E2Attributes.heat_water_level,
            {
                "type": Platform.SENSOR,
                "translation_key": "heat_water_level",
                "name": "Heated Water Level",
                "icon": "mdi:water-percent",
                "unit": PERCENTAGE,
                "state_class": SensorStateClass.MEASUREMENT,
            },
        ),
        (
            E2Attributes.in_temperature,
            {
                "type": Platform.SENSOR,
                "translation_key": "in_temperature",
                "name": "Inlet Temperature",
                "device_class": SensorDeviceClass.TEMPERATURE,
                "unit": UnitOfTemperature.CELSIUS,
                "state_class": SensorStateClass.MEASUREMENT,
            },
        ),
        (
            E2Attributes.water_consumption,
            {
                "type": Platform.SENSOR,
                "translation_key": "water_consumption",
                "name": "Water Consumption",
                "icon": "mdi:water",
                "device_class": SensorDeviceClass.WATER,
                "unit": UnitOfVolume.LITERS,
                "state_class": SensorStateClass.TOTAL_INCREASING,
            },
        ),
        (
            E2Attributes.day_water_consumption,
            {
                "type": Platform.SENSOR,
                "translation_key": "day_water_consumption",
                "name": "Daily Water Consumption",
                "icon": "mdi:water",
                "device_class": SensorDeviceClass.WATER,
                "unit": UnitOfVolume.LITERS,
                "state_class": SensorStateClass.TOTAL_INCREASING,
            },
        ),
        (
            E2Attributes.volume,
            {
                "type": Platform.SENSOR,
                "translation_key": "volume",
                "name": "Tank Volume",
                "icon": "mdi:storage-tank",
                "unit": UnitOfVolume.LITERS,
                "entity_category": EntityCategory.DIAGNOSTIC,
            },
        ),
        (
            E2Attributes.rate,
            {
                "type": Platform.SENSOR,
                "translation_key": "rate",
                "name": "Rated Power",
                "device_class": SensorDeviceClass.POWER,
                "unit": UnitOfPower.WATT,
                "entity_category": EntityCategory.DIAGNOSTIC,
            },
        ),
        (
            E2Attributes.efficient,
            {
                "type": Platform.SWITCH,
                "translation_key": "efficient",
                "name": "Smart Power Saving",
                "icon": "mdi:leaf",
                "off_only_when_active": True,
            },
        ),
    ],
)
def test_extended_e2_entity_config(
    attribute: E2Attributes,
    expected: dict[str, object],
) -> None:
    """Expose verified E2 telemetry and Lua-backed controls as opt-in entities."""
    entities = cast(
        "dict[E2Attributes, dict[str, object]]",
        MIDEA_DEVICES[DeviceType.E2]["entities"],
    )

    assert entities[attribute] == expected
    assert not entities[attribute].get("default")


@pytest.mark.parametrize(
    "attribute",
    [
        E2Attributes.fast_hot_power,
        E2Attributes.water_consumption,
        E2Attributes.day_water_consumption,
    ],
)
def test_5100077j_keeps_optional_telemetry_configurable(
    attribute: E2Attributes,
) -> None:
    """Keep uncertain telemetry available for user-selected optional entities."""
    entities = cast(
        "dict[E2Attributes, dict[str, object]]",
        MIDEA_DEVICES[DeviceType.E2]["entities"],
    )

    assert supports_device("5100077J", 0, entities[attribute])
    assert supports_device("5100077J", 255, entities[attribute])
    assert supports_device("OTHER", 0, entities[attribute])
