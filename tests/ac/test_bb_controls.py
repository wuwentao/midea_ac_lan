"""BB airflow and humidity controls."""

import pytest
from homeassistant.components.climate import HVACMode

from custom_components.midea_ac_lan import select, switch
from custom_components.midea_ac_lan.const import supports_device
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES
from custom_components.midea_ac_lan.select import MideaSelect
from tests.helpers import DeviceFactory, InstallConfig, setup_context
from tests.test_climate import make_ac


@pytest.mark.parametrize(("mode", "option"), [(6, "dryconstant"), (7, "dryauto")])
def test_bb_dry_modes(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
    mode: int,
    option: str,
) -> None:
    """Only treat confirmed extended modes as Dry and preserve Auto."""
    entity, device, _ = make_ac(
        device_factory,
        install_config,
        model="22396923",
        attributes={"power": True, "mode": mode},
    )
    device.dry_modes = ["dry", option]
    assert entity.hvac_mode == HVACMode.DRY
    device.dry_modes = []
    assert entity.hvac_mode == HVACMode.OFF
    entity.set_hvac_mode(HVACMode.AUTO)
    device.set_attribute.assert_called_once_with(attr="mode", value=1)


def test_bb_dry_mode_select(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Use reported options and dispatch the requested variant."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert isinstance(entities, dict)
    for name in (
        "dry_mode",
        "cool_hot_sense",
        "nobody_energy_save",
        "wind_straight",
        "wind_avoid",
    ):
        config = entities[name]
        assert supports_device("22396923", 1, config)
        assert supports_device("22396923", 2, config)
        assert supports_device("22396945", 1, config)
        assert not config.get("default")
    install_config({"dry_mode": entities["dry_mode"]})
    device, values = device_factory(attributes={"mode": 6})
    device.dry_modes = ["dry", "dryconstant", "dryauto"]
    entity = MideaSelect(device, "dry_mode")
    assert entity.current_option == "dryconstant"
    entity.select_option("dryauto")
    device.set_attribute.assert_called_once_with("mode", "dryauto")
    values["mode"] = 1
    assert entity.current_option is None


async def test_selected_bb_controls_after_reload(
    device_factory: DeviceFactory,
    install_config: InstallConfig,
) -> None:
    """Keep saved controls unavailable until the first BB status arrives."""
    entities = MIDEA_DEVICES[0xAC]["entities"]
    assert isinstance(entities, dict)
    keys = ["cool_hot_sense", "nobody_energy_save", "wind_straight", "wind_avoid"]
    install_config({key: entities[key] for key in [*keys, "dry_mode"]})
    device, values = device_factory()
    device.dry_modes = []
    hass, entry, add = setup_context(device)
    for platform in (switch, select):
        await platform.async_setup_entry(hass, entry, add)
        assert not add.call_args.args[0]
    hass, entry, add = setup_context(device, switches=[*keys, "dry_mode"])
    await switch.async_setup_entry(hass, entry, add)
    switches = add.call_args.args[0]
    assert [item._entity_key for item in switches] == keys
    await select.async_setup_entry(hass, entry, add)
    (humidity,) = add.call_args.args[0]
    assert not humidity.available
    assert not any(item.available for item in switches)
    values.update(dict.fromkeys(keys, False))
    values["mode"] = 6
    device.dry_modes = ["dry", "dryconstant"]
    assert all(item.available for item in switches)
    assert humidity.available
    assert humidity.current_option == "dryconstant"
