"""E1 selectors and usage sensors consume the library's model capabilities."""

import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from midealan.const import ProtocolVersion
from midealan.devices.e1 import DeviceAttributes, MideaE1Device

from custom_components.midea_ac_lan.select import MideaSelect
from custom_components.midea_ac_lan.sensor import MideaEstimatedUsageSensor

TRANSLATIONS_DIR = (
    Path(__file__).parents[2] / "custom_components" / "midea_ac_lan" / "translations"
)
STATE_ENTITIES = (
    ("select", "program"),
    ("select", "wash_mode"),
    ("sensor", "dishwasher_mode"),
    ("sensor", "dishwasher_status"),
    ("sensor", "dishwasher_progress"),
    ("sensor", "operator"),
)
EXPECTED_LOCALES = {
    "bg",
    "ca",
    "cs",
    "de",
    "en",
    "es",
    "eu",
    "fr",
    "hr",
    "hu",
    "it",
    "ja",
    "ko",
    "mk",
    "nb",
    "nl",
    "pl",
    "pt",
    "ro",
    "ru",
    "sk",
    "sl",
    "tr",
    "uk",
    "zh-Hans",
    "zh-Hant",
}


def _device(model: str) -> MideaE1Device:
    """Create an offline dishwasher using the real library mapping."""
    return MideaE1Device(
        name="Dishwasher",
        device_id=1,
        ip_address="127.0.0.1",
        port=6444,
        token="AA",  # ruff: ignore[hardcoded-password-func-arg]
        key="BB",
        device_protocol=ProtocolVersion.V3,
        model=model,
        subtype=1,
        customize="",
    )


@pytest.mark.parametrize(
    ("model", "options"),
    [("76000228", ["0", "2"]), ("760001EC", ["0", "1", "2", "3"])],
)
def test_load_options_from_library(model: str, options: list[str]) -> None:
    """Keep the existing model's Load control when adding a new model."""
    device = _device(model)
    selector = MideaSelect(device, DeviceAttributes.additional_setting)
    assert selector.options == options
    selector.select_option(options[-1])
    assert selector.current_option == options[-1]


@pytest.mark.parametrize("entity_key", [DeviceAttributes.program, "mode_select"])
def test_program_selection_uses_model_codes(entity_key: str) -> None:
    """Resolve self-clean to the European code rather than legacy 0x0A."""
    device = _device("760001EC")
    selector = MideaSelect(device, entity_key)
    assert selector.options == device.get_attribute_options(DeviceAttributes.program)
    assert "anion1" in selector.options
    with patch.object(device, "build_send") as send:
        selector.select_option("self_clean")
        if entity_key == DeviceAttributes.program:
            assert selector.current_option == "self_clean"
            device.set_attribute(DeviceAttributes.status, "work")
    assert send.call_args.args[0].mode == 0x10


def test_state_translations_cover_every_locale() -> None:
    """Keep all E1 entity names and states complete in every locale."""
    english = json.loads(
        (TRANSLATIONS_DIR / "en.json").read_text(encoding="utf-8"),
    )["entity"]
    translation_files = {
        translation_file.stem: translation_file
        for translation_file in TRANSLATIONS_DIR.glob("*.json")
    }
    assert translation_files.keys() == EXPECTED_LOCALES

    for locale, translation_file in translation_files.items():
        translated = json.loads(translation_file.read_text(encoding="utf-8"))["entity"]
        for platform, translation_key in STATE_ENTITIES:
            expected_entity = english[platform][translation_key]
            translated_entity = translated[platform][translation_key]
            assert translated_entity["name"].strip(), locale
            assert (
                translated_entity["state"].keys() == expected_entity["state"].keys()
            ), (
                locale,
                platform,
                translation_key,
            )
            assert all(
                value.strip() for value in translated_entity["state"].values()
            ), (
                locale,
                platform,
                translation_key,
            )

        program_states = translated["select"]["program"]["state"]
        select_states = translated["select"]["wash_mode"]["state"]
        sensor_states = translated["sensor"]["dishwasher_mode"]["state"]
        assert select_states == sensor_states, locale
        assert program_states == {
            state: select_states[state] for state in program_states
        }, locale


@pytest.mark.parametrize(
    ("key", "expected"),
    [("estimated_energy_consumption", 1.106), ("estimated_water_consumption", 9.7)],
)
def test_estimates_use_model_mode_and_count_once(key: str, expected: float) -> None:
    """Count completion using the same self-clean mapping as the selector."""
    device = _device("760001EC")
    sensor = MideaEstimatedUsageSensor(device, key)
    sensor.hass = Mock()
    # Stub the HA state-write path like the sibling sensor tests do. A bare
    # Mock hass makes is_stopping truthy, so schedule_update_if_running would
    # evaluate self.name; on HA >= 2026 that resolves through platform_data
    # (None for an unattached entity) and raises. The accumulation logic under
    # test runs before this call, so stubbing it keeps the test HA-version
    # independent without touching what it verifies.
    sensor.schedule_update_if_running = Mock()
    assert sensor.has_estimates
    assert "self_clean" in sensor.extra_state_attributes["known_modes"]
    device._attributes.update(status="running", progress="wash", mode="self_clean")
    sensor.update_state({"progress": "wash"})
    device._attributes.update(status="power_off", progress="complete", mode=None)
    sensor.update_state({"progress": "complete"})
    sensor.update_state({"progress": "complete"})
    assert sensor.native_value == expected


def test_unknown_model_has_no_estimates_or_load_options() -> None:
    """Unknown models do not offer fabricated Load options or estimates."""
    device = _device("unknown")
    assert not MideaSelect(device, DeviceAttributes.additional_setting).options
    assert not MideaEstimatedUsageSensor(
        device,
        "estimated_water_consumption",
    ).has_estimates
