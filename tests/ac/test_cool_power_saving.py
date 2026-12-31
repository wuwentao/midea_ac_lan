"""Test the optional AC Cool Power Saving switch."""

from unittest.mock import call

from midealan.device import DeviceType
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan.switch import async_setup_entry
from tests.helpers import DeviceFactory, setup_context


async def test_cool_power_saving(device_factory: DeviceFactory) -> None:
    """Only add the switch when selected, even without advertised capabilities."""
    key = ACAttributes.cool_power_saving
    device, values = device_factory(device_type=DeviceType.AC, attributes={key: False})
    device.capabilities = {}
    hass, entry, add = setup_context(device)
    await async_setup_entry(hass, entry, add)
    assert all(item._entity_key != key for item in add.call_args.args[0])

    hass, entry, add = setup_context(device, switches=[key])
    await async_setup_entry(hass, entry, add)
    switch = next(item for item in add.call_args.args[0] if item._entity_key == key)
    assert switch.available
    assert switch.is_on is False
    switch.turn_on()
    values[key] = True
    assert switch.is_on is True
    switch.turn_off()
    assert device.set_attribute.call_args_list == [
        call(attr=key, value=True),
        call(attr=key, value=False),
    ]
