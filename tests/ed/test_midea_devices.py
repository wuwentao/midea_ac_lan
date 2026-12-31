"""Tests for ED-specific registry and translation entries."""

import json
from pathlib import Path
from typing import cast

from homeassistant.const import Platform
from midealan.const import DeviceType
from midealan.devices.ed import DeviceAttributes as EDAttributes

from custom_components.midea_ac_lan.const import supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES

TRANSLATIONS_DIR = (
    Path(__file__).parents[2] / "custom_components" / "midea_ac_lan" / "translations"
)


def test_ed_water_output_switch_is_limited_to_verified_model() -> None:
    """Expose faucet control only to the verified model and subtype."""
    entities = cast(
        "dict[EDAttributes, dict[str, object]]",
        MIDEA_DEVICES[DeviceType.ED]["entities"],
    )
    config = entities[EDAttributes.water_output]

    assert config["type"] is Platform.SWITCH
    assert config["default"] is True
    assert config["required_attribute"] is EDAttributes.water_output
    assert config["models"] == ["632009GC"]
    assert config["subtypes"] == [0]
    assert supports_device("632009GC", 0, config)
    assert not supports_device("632009GC", 1, config)
    assert not supports_device("632009F5", 1002, config)


def test_ed_water_output_translation_exists_in_every_locale() -> None:
    """Require a localized name for the new switch across all locales."""
    for translation_file in TRANSLATIONS_DIR.glob("*.json"):
        translation = json.loads(translation_file.read_text(encoding="utf-8"))
        translated_name = translation["entity"]["switch"]["water_output"]["name"]
        assert translated_name
