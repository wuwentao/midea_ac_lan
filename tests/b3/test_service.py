"""Tests for 0xB3 set_attribute service dispatch."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from midealan.device import DeviceType

from custom_components import midea_ac_lan
from custom_components.midea_ac_lan.const import DEVICES, DOMAIN


async def test_b3_set_attribute_service_enforces_device_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject B3 controls on models/subtypes the select entities do not cover."""
    hass = Mock()
    hass.data = {}
    hass.services.async_register = Mock()
    b3_registry = {
        DeviceType.B3: {
            "entities": midea_ac_lan.MIDEA_DEVICES[DeviceType.B3]["entities"],
        },
    }
    monkeypatch.setattr(midea_ac_lan, "MIDEA_DEVICES", b3_registry)
    assert await midea_ac_lan.async_setup(hass, {})
    set_attribute = hass.services.async_register.call_args_list[0].args[2]
    device = Mock()
    device.device_type = DeviceType.B3
    device.model = "0090Q15S"
    device.subtype = 3
    device.manufacturer_code = None
    hass.data[DOMAIN][DEVICES] = {7: device}

    await set_attribute(
        SimpleNamespace(
            data={
                "device_id": 7,
                "attribute": "top_compartment_program",
                "value": "clean",
            },
        ),
    )
    device.set_attribute.assert_called_once_with(
        attr="top_compartment_mode",
        value="clean",
    )
    device.set_attribute.reset_mock()
    device.model = "OTHER"
    await set_attribute(
        SimpleNamespace(
            data={
                "device_id": 7,
                "attribute": "top_compartment_program",
                "value": "clean",
            },
        ),
    )
    device.set_attribute.assert_not_called()
    device.model = "0090Q15S"
    device.subtype = 99
    await set_attribute(
        SimpleNamespace(
            data={
                "device_id": 7,
                "attribute": "top_compartment_program",
                "value": "clean",
            },
        ),
    )
    device.set_attribute.assert_not_called()
