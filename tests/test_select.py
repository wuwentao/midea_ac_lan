"""Tests for Midea select entities."""

from unittest.mock import Mock

import pytest
from homeassistant.const import Platform

from custom_components.midea_ac_lan.select import MideaSelect, async_setup_entry

from .helpers import DeviceFactory, InstallConfig, setup_context


async def test_async_setup_entry_filters_entities(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Only add supported and enabled selects with available capabilities."""
    install_config(
        {
            "default": {"type": Platform.SELECT, "default": True, "options": []},
            "selected": {"type": Platform.SELECT, "options": []},
            "vertical_airflow": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "vertical",
            },
            "horizontal_airflow": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "horizontal",
            },
            "missing": {
                "type": Platform.SELECT,
                "default": True,
                "options": [],
                "required_attribute": "capability",
            },
            "unsupported": {
                "type": Platform.SELECT,
                "default": True,
                "options": [],
                "models": ["OTHER"],
            },
            "omit_empty": {
                "type": Platform.SELECT,
                "default": True,
                "options_method": "get_attribute_options",
                "omit_when_no_options": True,
            },
            "wrong": {"type": Platform.SENSOR, "default": True},
        },
    )
    device, _ = device_factory()
    device.supported_swing_modes = ["off", "vertical"]
    device.get_attribute_options.return_value = []
    hass, entry, add_entities = setup_context(
        device,
        switches=["selected", "vertical_airflow", "horizontal_airflow"],
    )

    await async_setup_entry(hass, entry, add_entities)

    assert [item._entity_key for item in add_entities.call_args.args[0]] == [
        "default",
        "selected",
        "vertical_airflow",
    ]


@pytest.mark.parametrize(
    ("supported_modes", "expected"),
    [
        (["off", "vertical"], ["airflow_vertical"]),
        (["off", "horizontal"], ["airflow_horizontal"]),
        (
            ["off", "vertical", "horizontal", "both"],
            ["airflow_vertical", "airflow_horizontal"],
        ),
        (["off"], []),
    ],
)
async def test_opt_in_airflow_selects_follow_direction_capabilities(
    supported_modes: list[str],
    expected: list[str],
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Add default fixed-airflow selects only for supported directions."""
    install_config(
        {
            "airflow_vertical": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "vertical",
            },
            "airflow_horizontal": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "horizontal",
            },
        },
    )
    device, _ = device_factory()
    device.supported_swing_modes = supported_modes
    hass, entry, add_entities = setup_context(
        device,
        switches=["airflow_vertical", "airflow_horizontal"],
    )

    await async_setup_entry(hass, entry, add_entities)

    assert [item._entity_key for item in add_entities.call_args.args[0]] == expected


async def test_airflow_selects_require_device_option_opt_in(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Do not create airflow selects unless enabled in device options."""
    install_config(
        {
            "airflow_vertical": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "vertical",
            },
            "airflow_horizontal": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "horizontal",
            },
        },
    )
    device, _ = device_factory()
    device.supported_swing_modes = ["off", "vertical", "horizontal", "both"]
    hass, entry, add_entities = setup_context(device)

    await async_setup_entry(hass, entry, add_entities)

    assert add_entities.call_args.args[0] == []


@pytest.mark.parametrize(
    ("config", "device_properties", "expected"),
    [
        ({"options": {1: "one", 2: "two"}}, {}, ["one", "two"]),
        ({"options": [1, "two"]}, {}, ["1", "two"]),
        ({"options": "modes"}, {"modes": ["auto", "sleep"]}, ["auto", "sleep"]),
        (
            {"options_dict": "mode_map", "options_exclude_codes": [2]},
            {"mode_map": {1: "one", 2: "two"}},
            ["one"],
        ),
        (
            {
                "options_dict": "mode_map",
                "options_exclude_codes": [3],
            },
            {"mode_map": {1: "one", 2: "two", 3: "three"}},
            ["one", "two"],
        ),
        (
            {
                "options_dict": "mode_map",
            },
            {"mode_map": {1: "one", 2: "two"}},
            ["one", "two"],
        ),
    ],
)
def test_options_sources(
    config: dict[str, object],
    device_properties: dict[str, object],
    expected: list[str],
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Build options from literals and public device metadata."""
    install_config({"mode": {"type": Platform.SELECT, **config}})
    device, _ = device_factory()
    for key, value in device_properties.items():
        setattr(device, key, value)
    assert MideaSelect(device, "mode").options == expected


def test_options_method_and_current_option(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use dynamic options and map reported state values."""
    install_config(
        {
            "mode": {
                "type": Platform.SELECT,
                "attribute": "write_mode",
                "state_attribute": "read_mode",
                "options_method": "get_parameter_options",
                "state_map": {1: "eco"},
            },
        },
    )
    device, values = device_factory(attributes={"read_mode": None})
    device.get_parameter_options.return_value = ["eco", "boost"]
    entity = MideaSelect(device, "mode")

    assert entity.options == ["eco", "boost"]
    device.get_parameter_options.assert_called_with("write_mode")
    assert entity.current_option is None
    values["read_mode"] = 1
    assert entity.current_option == "eco"
    values["read_mode"] = "missing"
    assert entity.current_option is None


def test_current_option_for_dict_and_list(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Translate dictionary codes and validate list-backed reports."""
    install_config({"mode": {"type": Platform.SELECT, "options": {1: "one"}}})
    device, values = device_factory(attributes={"mode": 1})
    assert MideaSelect(device, "mode").current_option == "one"
    values["mode"] = 2
    assert MideaSelect(device, "mode").current_option is None

    install_config({"mode": {"type": Platform.SELECT, "options": [1, 2]}})
    values["mode"] = 1
    assert MideaSelect(device, "mode").current_option == "1"
    values["mode"] = 3
    assert MideaSelect(device, "mode").current_option is None


def test_availability_and_selection(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Gate selects on power and convert outgoing option values."""
    install_config(
        {
            "mode": {
                "type": Platform.SELECT,
                "options": {1: "one", 2: "two"},
                "available_power_attribute": "power",
            },
        },
    )
    device, values = device_factory(attributes={"power": False})
    entity = MideaSelect(device, "mode")
    assert not entity.available
    values["power"] = True
    assert entity.available
    entity.select_option("two")
    device.set_attribute.assert_called_once_with("mode", 2)
    with pytest.raises(ValueError, match="Unsupported select option"):
        entity.select_option("missing")

    device.available = False
    assert not entity.available


def test_fresh_air_select_requires_confirmed_device_support(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Hide Fresh Air speed and block writes when the appliance lacks support."""
    install_config(
        {
            "fresh_air_mode": {
                "type": Platform.SELECT,
                "options": ["off", "low", "high"],
                "required_device_property": "supports_fresh_air",
            },
        },
    )
    device, _ = device_factory(attributes={"fresh_air_mode": "off"})
    device.supports_fresh_air = False
    entity = MideaSelect(device, "fresh_air_mode")

    assert not entity.available
    entity.select_option("high")
    device.set_attribute.assert_not_called()

    device.supports_fresh_air = True
    assert entity.available
    entity.select_option("high")
    device.set_attribute.assert_called_once_with("fresh_air_mode", "high")
    with pytest.raises(ValueError, match="Unsupported select option"):
        entity.select_option("turbo")
    device.set_attribute.assert_called_once_with("fresh_air_mode", "high")


def test_optional_select_requires_reported_b5_capability(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Hide PTC mode selection and block writes when B5 reports no PTC."""
    install_config(
        {
            "aux_heat_mode": {
                "type": Platform.SELECT,
                "options": ["off", "aux_heat", "aux_only"],
                "required_capability": "ptc",
            },
        },
    )
    device, _ = device_factory(attributes={"aux_heat_mode": "off"})
    device.capabilities = {"ptc": False}
    device.capabilities_reported = True
    entity = MideaSelect(device, "aux_heat_mode")

    assert not entity.available
    entity.select_option("aux_only")
    device.set_attribute.assert_not_called()

    device.capabilities = {"ptc": True}
    assert entity.available
    entity.select_option("aux_only")
    device.set_attribute.assert_called_once_with("aux_heat_mode", "aux_only")



def test_select_write_waits_for_required_attribute_report(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Do not allow direct select writes until a required B1 state is reported."""
    install_config(
        {
            "fresh_air_exhaust_mode": {
                "type": Platform.SELECT,
                "options": ["off", "low", "high"],
                "required_attribute": "fresh_air_exhaust_power",
            },
        },
    )
    device, values = device_factory(
        attributes={"fresh_air_exhaust_power": None},
    )
    entity = MideaSelect(device, "fresh_air_exhaust_mode")

    assert not entity.available
    entity.select_option("high")
    device.set_attribute.assert_not_called()

    values["fresh_air_exhaust_power"] = False
    assert entity.available
    entity.select_option("high")
    device.set_attribute.assert_called_once_with("fresh_air_exhaust_mode", "high")


def test_select_write_respects_reported_swing_direction(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Do not allow a direct select write for an unreported swing direction."""
    install_config(
        {
            "airflow_horizontal": {
                "type": Platform.SELECT,
                "options": ["fixed"],
                "required_swing_mode": "horizontal",
            },
        },
    )
    device, _ = device_factory()
    device.capabilities = {"swing_modes": ["vertical"]}
    device.capabilities_reported = True
    entity = MideaSelect(device, "airflow_horizontal")

    assert not entity.available
    entity.select_option("fixed")
    device.set_attribute.assert_not_called()

    device.capabilities = {"swing_modes": ["vertical", "horizontal"]}
    assert entity.available
    entity.select_option("fixed")
    device.set_attribute.assert_called_once_with("airflow_horizontal", "fixed")


def test_airflow_select_availability_tracks_capabilities(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Disable an airflow select when a later B5 update removes its direction."""
    install_config(
        {
            "airflow_horizontal": {
                "type": Platform.SELECT,
                "options": [],
                "required_swing_mode": "horizontal",
            },
        },
    )
    device, _ = device_factory()
    device.supported_swing_modes = ["off", "vertical", "horizontal", "both"]
    entity = MideaSelect(device, "airflow_horizontal")
    entity.hass = Mock()
    entity.schedule_update_if_running = Mock()
    assert entity.available

    device.supported_swing_modes = ["off", "vertical"]
    entity.update_state({"capabilities": {"swing_modes": ["vertical"]}})

    assert not entity.available
    entity.schedule_update_if_running.assert_called_once_with()


def test_integer_and_dishwasher_selection(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Convert integer options and use the dishwasher public setter."""
    install_config(
        {
            "level": {
                "type": Platform.SELECT,
                "options": [1, 2],
                "option_type": "int",
            },
        },
    )
    device, _ = device_factory()
    MideaSelect(device, "level").select_option("2")
    device.set_attribute.assert_called_with("level", 2)

    install_config(
        {
            "mode": {
                "type": Platform.SELECT,
                "options": ["eco", "boost"],
            },
        },
    )
    MideaSelect(device, "mode").select_option("eco")
    device.set_attribute.assert_called_with("mode", "eco")

    install_config(
        {
            "mode": {
                "type": Platform.SELECT,
                "options": ["eco", "boost"],
            },
        },
    )
    MideaSelect(device, "mode").select_option("eco")
    device.set_attribute.assert_called_with("mode", "eco")


def test_update_state_and_lookup(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Refresh power-sensitive selects and reverse-map option labels."""
    install_config(
        {
            "mode": {
                "type": Platform.SELECT,
                "options": ["a"],
                "available_power_attribute": "power",
            },
        },
    )
    device, _ = device_factory()
    entity = MideaSelect(device, "mode")
    entity.hass = Mock()
    entity.schedule_update_if_running = Mock()
    entity.update_state({"power": True})
    assert entity.schedule_update_if_running.call_count == 1
    entity.update_state({"mode": "a"})
    assert entity.schedule_update_if_running.call_count == 3
    entity.update_state({"unrelated": True})
    assert entity.schedule_update_if_running.call_count == 3
    assert MideaSelect._get_dict_key_by_value({1: "a"}, "a") == 1
    assert MideaSelect._get_dict_key_by_value({1: "a"}, "b") is None
