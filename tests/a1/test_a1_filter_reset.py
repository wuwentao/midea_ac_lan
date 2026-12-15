"""Tests for the A1 filter cleaning reminder reset button."""

import json
from pathlib import Path
from typing import cast
from unittest.mock import Mock

from homeassistant.const import Platform
from midealan.const import DeviceType
from midealan.devices.a1 import DeviceAttributes as A1Attributes

from custom_components.midea_ac_lan.button import MideaButton
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES

TRANSLATIONS_DIR = (
    Path(__file__).parents[2] / "custom_components" / "midea_ac_lan" / "translations"
)


def a1_entities() -> dict[A1Attributes, dict[str, object]]:
    """Return the A1 entity registry with its concrete type."""
    return cast(
        "dict[A1Attributes, dict[str, object]]",
        MIDEA_DEVICES[DeviceType.A1]["entities"],
    )


def test_filter_reset_button_registry() -> None:
    """Expose the write-only filter reset as an opt-in button."""
    assert a1_entities()[A1Attributes.filter_reset] == {
        "type": Platform.BUTTON,
        "translation_key": "filter_reset",
        "name": "Reset Filter Reminder",
        "icon": "mdi:air-filter",
        "press_value": True,
    }


def test_filter_reset_button_press_sends_reset() -> None:
    """Pressing the button writes filter_reset=True to the appliance."""
    device = Mock()
    device.device_type = DeviceType.A1
    device.device_id = 1
    device.name = "A1 test device"
    device.available = True

    MideaButton(device, A1Attributes.filter_reset).press()

    device.set_attribute.assert_called_once_with(A1Attributes.filter_reset, True)


def test_filter_reset_name_exists_in_all_translations() -> None:
    """Require a localized button name in every shipped language."""
    translation_files = sorted(TRANSLATIONS_DIR.glob("*.json"))
    assert translation_files
    for translation_file in translation_files:
        translation = json.loads(translation_file.read_text(encoding="utf-8"))
        assert translation["entity"]["button"]["filter_reset"]["name"]
