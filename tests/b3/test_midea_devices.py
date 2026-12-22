"""Tests for the 0xB3 dish sterilizer control entity registry."""

import json
from pathlib import Path
from typing import Any, cast

from homeassistant.const import Platform
from midealan.const import DeviceType
from midealan.devices.b3 import DeviceAttributes
from midealan.devices.b3.message import MODE_NAMES

from custom_components.midea_ac_lan.const import supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES

TRANSLATIONS_DIR = (
    Path(__file__).parents[2] / "custom_components" / "midea_ac_lan" / "translations"
)


def b3_entities() -> dict[DeviceAttributes | str, dict[str, Any]]:
    """Return the 0xB3 registry mapping with precise test typing."""
    return cast(
        "dict[DeviceAttributes | str, dict[str, Any]]",
        MIDEA_DEVICES[DeviceType.B3]["entities"],
    )


def test_b3_control_entities_match_library() -> None:
    """Verify select controls bind to the right attributes and mode codes."""
    entities = b3_entities()
    for compartment in ("top", "bottom"):
        program = entities[f"{compartment}_compartment_program"]
        assert program["type"] is Platform.SELECT
        assert program["default"] is True
        assert program["attribute"] == getattr(
            DeviceAttributes,
            f"{compartment}_compartment_mode",
        )
        assert program["options"] == MODE_NAMES
        assert program["models"] == ["0090Q15S"]
        assert program["subtypes"] == [3]

        power = entities[f"{compartment}_compartment_power"]
        assert power["type"] is Platform.SELECT
        assert power["default"] is True
        assert power["models"] == ["0090Q15S"]
        assert power["subtypes"] == [3]
        assert power["attribute"] == getattr(
            DeviceAttributes,
            f"{compartment}_compartment_status",
        )
        assert power["state_map"]["delay"] == "working"
        assert power["state_map"]["finished"] == "working"
        assert set(power["options"]) == {"off", "standby", "working"}


def test_b3_control_entities_restricted_to_calibrated_model() -> None:
    """Calibrated controls are only enabled for 0090Q15S subtype 3."""
    entities = b3_entities()
    controls = {
        key: cfg for key, cfg in entities.items() if cfg["type"] is Platform.SELECT
    }
    assert len(controls) == 4
    for config in controls.values():
        assert supports_device("0090Q15S", 3, config) is True
        assert supports_device("OTHER_MODEL", 3, config) is False
        assert supports_device("0090Q15S", 99, config) is False


def test_b3_middle_compartment_entities_are_opt_in() -> None:
    """Middle-compartment entities stay opt-in so setup never removes entries."""
    entities = b3_entities()
    middle = {k: v for k, v in entities.items() if "middle_compartment" in str(k)}
    assert len(middle) == 6
    for config in middle.values():
        assert not config.get("default")
        assert "excluded_devices" not in config
        assert supports_device("0090Q15S", 3, config) is True
    top_bottom = {
        k: v
        for k, v in entities.items()
        if "middle_compartment" not in str(k)
        and v["type"] in {Platform.SENSOR, Platform.BINARY_SENSOR}
    }
    assert len(top_bottom) == 12
    for config in top_bottom.values():
        assert config.get("default") is True


def test_b3_translations_cover_controls_in_all_locales() -> None:
    """Ensure every control option has a translation in every locale."""
    entities = b3_entities()
    controls = {
        key: cfg for key, cfg in entities.items() if cfg["type"] is Platform.SELECT
    }
    translation_files = sorted(TRANSLATIONS_DIR.glob("*.json"))
    assert translation_files
    for translation_file in translation_files:
        translations = json.loads(translation_file.read_text(encoding="utf-8"))[
            "entity"
        ]["select"]
        for config in controls.values():
            entry = translations[config["translation_key"]]
            assert entry["name"].strip()
            for option in config["options"].values():
                assert entry["state"][option].strip()
