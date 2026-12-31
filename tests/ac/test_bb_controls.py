"""BB airflow and humidity controls."""

from types import SimpleNamespace

import pytest
from homeassistant.components.climate import HVACMode
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_SWITCHES,
    CONF_TYPE,
)

from custom_components.midea_ac_lan import select, switch
from custom_components.midea_ac_lan.config_flow import MideaLanOptionsFlowHandler
from custom_components.midea_ac_lan.const import (
    CONF_MODEL,
    CONF_SUBTYPE,
    DEVICES,
    DOMAIN,
    supports_device,
)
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


@pytest.mark.parametrize("present", [True, False])
async def test_bb_humidity_options_before_dry(
    device_factory: DeviceFactory,
    present: bool,
) -> None:
    """Offer the humidity selector outside Dry only on supporting devices."""
    device, _ = device_factory(
        attributes={"mode": 1, "cool_hot_sense": False if present else None},
    )
    device.dry_modes = ["dry", "dryauto"] if present else []
    entry = SimpleNamespace(
        data={
            CONF_TYPE: 0xAC,
            CONF_DEVICE_ID: device.device_id,
            CONF_MODEL: "22396923",
            CONF_SUBTYPE: 1,
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(data={DOMAIN: {DEVICES: {device.device_id: device}}})
    result = await handler.async_step_init()
    switches = result["data_schema"].schema[CONF_SWITCHES]
    assert ("dry_mode" in switches.options) is present

    assert ("cool_hot_sense" in switches.options) is present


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
