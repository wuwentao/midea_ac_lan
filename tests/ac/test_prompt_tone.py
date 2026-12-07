"""Exercise AC prompt tone state restoration through Home Assistant."""

from unittest.mock import Mock

import pytest
from homeassistant.const import (
    CONF_SWITCHES,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, State
from midealan.devices.ac import DeviceAttributes as ACAttributes

from tests.conftest import TEST_DEVICE_ID, setup_integration
from tests.ha import MockConfigEntry

try:
    from pytest_homeassistant.common import mock_restore_cache
except ImportError:
    from pytest_homeassistant_custom_component.common import mock_restore_cache

pytestmark = pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)

PROMPT_TONE = ACAttributes.prompt_tone.value
PROMPT_TONE_ENTITY_ID = f"switch.{TEST_DEVICE_ID}_{PROMPT_TONE}"


@pytest.mark.parametrize(
    ("saved_state", "initial_value", "expected_value"),
    [
        (STATE_OFF, True, False),
        (STATE_ON, False, True),
    ],
)
async def test_ac_prompt_tone_restores_changed_state(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    saved_state: str,
    initial_value: bool,
    expected_value: bool,
) -> None:
    """Reapply the saved AC prompt tone when it differs from the device state."""
    mock_device.attributes[PROMPT_TONE] = initial_value
    mock_restore_cache(hass, [State(PROMPT_TONE_ENTITY_ID, saved_state)])
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SWITCHES: [PROMPT_TONE]},
    )
    await setup_integration(hass, config_entry)

    mock_device.set_attribute.assert_called_once_with(
        attr=ACAttributes.prompt_tone,
        value=expected_value,
    )
    state = hass.states.get(PROMPT_TONE_ENTITY_ID)
    assert state is not None
    assert state.state == saved_state


@pytest.mark.parametrize("saved_state", [None, STATE_UNAVAILABLE, STATE_ON])
async def test_ac_prompt_tone_preserves_default_without_change(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    saved_state: str | None,
) -> None:
    """Send no command on first setup, unavailable history, or matching state."""
    mock_device.attributes[PROMPT_TONE] = True
    if saved_state is not None:
        mock_restore_cache(hass, [State(PROMPT_TONE_ENTITY_ID, saved_state)])
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SWITCHES: [PROMPT_TONE]},
    )
    await setup_integration(hass, config_entry)

    mock_device.set_attribute.assert_not_called()
    state = hass.states.get(PROMPT_TONE_ENTITY_ID)
    assert state is not None
    assert state.state == STATE_ON
