"""Test AC Cool Power Saving discovery and switch behavior."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_SWITCHES,
    CONF_TYPE,
)
from midealan.device import DeviceType
from midealan.devices.ac import DeviceAttributes as ACAttributes

from custom_components.midea_ac_lan.config_flow import MideaLanOptionsFlowHandler
from custom_components.midea_ac_lan.const import CONF_MODEL, DEVICES, DOMAIN
from custom_components.midea_ac_lan.switch import async_setup_entry
from tests.helpers import DeviceFactory, setup_context

DEVICE_ID = 123456


@pytest.mark.parametrize(
    ("model", "capabilities", "selected", "offered"),
    [
        ("other", None, False, False),
        ("other", None, True, True),
        ("other", {}, False, False),
        ("other", {}, True, True),
        ("other", {"cool_power_saving": 1}, False, True),
        ("22251649", {}, False, True),
        ("22251649", {"cool_power_saving": 0}, True, False),
    ],
)
async def test_cool_power_saving_options(
    model: str,
    capabilities: dict[str, int] | None,
    selected: bool,
    offered: bool,
) -> None:
    """Keep saved options during discovery and reject explicitly disabled support."""
    key = "cool_power_saving"
    entry = SimpleNamespace(
        data={
            CONF_TYPE: DeviceType.AC,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: model,
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={CONF_SWITCHES: [key] if selected else []},
    )
    devices = {}
    if capabilities is not None:
        devices[DEVICE_ID] = SimpleNamespace(
            model=model,
            capabilities=capabilities,
            attributes={},
        )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(data={DOMAIN: {DEVICES: devices}})
    schema = await handler._options_schema()
    assert (key in schema({})[CONF_SWITCHES]) is (selected and offered)
    if offered:
        assert schema({CONF_SWITCHES: [key]})[CONF_SWITCHES] == [key]
    else:
        with pytest.raises(vol.Invalid):
            schema({CONF_SWITCHES: [key]})


async def test_cool_power_saving_capability(device_factory: DeviceFactory) -> None:
    """Restore a selected switch before B5 and track later capability changes."""
    key = ACAttributes.cool_power_saving
    device, _ = device_factory(device_type=DeviceType.AC, attributes={key: False})
    device.capabilities = {}
    hass, entry, add_entities = setup_context(device, switches=[key])
    await async_setup_entry(hass, entry, add_entities)
    switch = next(
        item for item in add_entities.call_args.args[0] if item._entity_key == key
    )
    switch.hass = hass
    assert not switch.available
    with patch.object(switch, "schedule_update_if_running") as refresh:
        switch.update_state({"power": True})
        refresh.assert_not_called()
        device.capabilities[key] = 1
        switch.update_state({"capabilities": device.capabilities})
        refresh.assert_called_once_with()
        assert switch.available
        assert switch.is_on is False
        switch.turn_on()
        device.set_attribute.assert_called_once_with(attr=key, value=True)
        device.capabilities[key] = 0
        switch.update_state({"capabilities": device.capabilities})
        assert refresh.call_count == 2
        assert not switch.available
