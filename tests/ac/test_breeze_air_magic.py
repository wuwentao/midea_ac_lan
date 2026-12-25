"""AC Breeze Mode and Air Magic controls."""

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from midealan.const import DeviceType
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan import async_setup
from custom_components.midea_ac_lan.const import DEVICES, DOMAIN
from custom_components.midea_ac_lan.select import async_setup_entry as setup_selects
from custom_components.midea_ac_lan.switch import async_setup_entry as setup_switches
from tests.helpers import DeviceFactory, setup_context


async def test_ac_breeze_select_uses_reported_mode(
    device_factory: DeviceFactory,
) -> None:
    """Use the capability-backed Breeze select with any AC model."""
    device, values = device_factory(
        device_type=DeviceType.AC,
        attributes={ACAttributes.breeze_mode: None},
    )
    hass, entry, add_entities = setup_context(
        device,
        switches=[ACAttributes.breeze_mode],
    )
    await setup_selects(hass, entry, add_entities)
    (entity,) = add_entities.call_args.args[0]

    assert not entity.available
    assert entity.current_option is None
    values[ACAttributes.breeze_mode] = "breeze_away"
    assert entity.available
    assert entity.current_option == "breeze_away"
    assert entity.options == ["off", "breeze_away", "breeze_mild", "breezeless"]

    entity.select_option("breeze_mild")
    device.set_attribute.assert_called_once_with("breeze_mode", "breeze_mild")
    assert entity.current_option == "breeze_away"


async def test_ac_air_magic_keeps_anion_entity_id(
    device_factory: DeviceFactory,
) -> None:
    """Expose Air Magic through the established AC Anion switch."""
    device, values = device_factory(
        device_type=DeviceType.AC,
        attributes={ACAttributes.anion: False},
    )
    hass, entry, add_entities = setup_context(device, switches=[ACAttributes.anion])
    await setup_switches(hass, entry, add_entities)
    (entity,) = add_entities.call_args.args[0]

    assert entity.translation_key == "ac_anion"
    assert entity.unique_id == f"midea_ac_lan.{device.device_id}_anion"
    assert entity.is_on is False
    entity.turn_on()
    device.set_attribute.assert_called_once_with(attr="anion", value=True)
    values[ACAttributes.anion] = True
    assert entity.is_on is True


async def test_ac_breeze_attribute_service(
    hass: HomeAssistant,
    device_factory: DeviceFactory,
) -> None:
    """Validate supported modes and preserve the string off in direct calls."""
    attribute = ACAttributes.breeze_mode
    device, values = device_factory(
        device_type=DeviceType.AC,
        attributes={attribute: None},
    )
    await async_setup(hass, {})
    hass.data[DOMAIN][DEVICES] = {device.device_id: device}

    payload = {"device_id": device.device_id, "attribute": attribute, "value": "off"}
    with pytest.raises(ServiceValidationError, match="has not reported a Breeze Mode"):
        await hass.services.async_call(DOMAIN, "set_attribute", payload, blocking=True)
    device.set_attribute.assert_not_called()

    values[attribute] = "breeze_away"
    await hass.services.async_call(DOMAIN, "set_attribute", payload, blocking=True)
    device.set_attribute.assert_called_once_with(attr=attribute, value="off")
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "set_attribute",
            {**payload, "value": "invalid"},
            blocking=True,
        )
    device.set_attribute.assert_called_once()
