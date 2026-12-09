"""Exercise the AC Follow Me switch through Home Assistant."""

from unittest.mock import Mock, call

import pytest
from homeassistant.const import ATTR_ENTITY_ID, CONF_SWITCHES, STATE_ON
from homeassistant.core import HomeAssistant
from midealan.devices.ac import DeviceAttributes as ACAttributes

from tests.conftest import TEST_DEVICE_ID, setup_integration
from tests.ha import MockConfigEntry

pytestmark = pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)

FOLLOW_ME = ACAttributes.follow_me.value
ENTITY_ID = f"switch.{TEST_DEVICE_ID}_{FOLLOW_ME}"


async def test_follow_me_switch_state_and_commands(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
) -> None:
    """Expose Follow Me as an optional switch backed by the library attribute."""
    mock_device.attributes[FOLLOW_ME] = True
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SWITCHES: [FOLLOW_ME]},
    )
    await setup_integration(hass, config_entry)

    assert hass.states.get(ENTITY_ID).state == STATE_ON

    for service in ("turn_off", "turn_on"):
        await hass.services.async_call(
            "switch",
            service,
            {ATTR_ENTITY_ID: ENTITY_ID},
            blocking=True,
        )

    assert mock_device.set_attribute.call_args_list == [
        call(attr=ACAttributes.follow_me, value=False),
        call(attr=ACAttributes.follow_me, value=True),
    ]
    assert hass.states.get(ENTITY_ID).state == STATE_ON
