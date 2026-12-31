"""BB airflow and dry mode controls."""

import pytest
import voluptuous as vol
from homeassistant.components.climate import HVACMode
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from midealan.const import DeviceType

from custom_components.midea_ac_lan import async_setup, select, switch
from custom_components.midea_ac_lan.const import DEVICES, DOMAIN, supports_device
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
    (dry_select,) = add.call_args.args[0]
    assert not dry_select.available
    assert not any(item.available for item in switches)
    values.update(dict.fromkeys(keys, False))
    values["mode"] = 6
    device.dry_modes = ["dry", "dryconstant"]
    assert all(item.available for item in switches)
    assert dry_select.available
    assert dry_select.current_option == "dryconstant"


async def test_bb_dry_mode_service(
    hass: HomeAssistant,
    device_factory: DeviceFactory,
) -> None:
    """Restrict the mode alias to supported Dry options."""
    device, _ = device_factory(device_type=DeviceType.AC)
    device.dry_modes = ["dry", "dryconstant"]
    await async_setup(hass, {})
    hass.data[DOMAIN][DEVICES] = {device.device_id: device}
    payload = {"device_id": device.device_id, "attribute": "dry_mode"}
    for invalid in (1, True, "1", "auto"):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN,
                "set_attribute",
                {**payload, "value": invalid},
                blocking=True,
            )
    with pytest.raises(ServiceValidationError, match="requested Dry Mode"):
        await hass.services.async_call(
            DOMAIN,
            "set_attribute",
            {**payload, "value": "dryauto"},
            blocking=True,
        )
    device.set_attribute.assert_not_called()
    await hass.services.async_call(
        DOMAIN,
        "set_attribute",
        {**payload, "value": "dryconstant"},
        blocking=True,
    )
    device.set_attribute.assert_called_once_with(attr="mode", value="dryconstant")


@pytest.mark.parametrize(
    "attribute",
    ["cool_hot_sense", "nobody_energy_save", "wind_straight", "wind_avoid"],
)
async def test_bb_switch_service(
    hass: HomeAssistant,
    device_factory: DeviceFactory,
    attribute: str,
) -> None:
    """Pass actual booleans to the BB switch writer."""
    device, _ = device_factory(device_type=DeviceType.AC, attributes={attribute: False})
    await async_setup(hass, {})
    hass.data[DOMAIN][DEVICES] = {device.device_id: device}
    payload = {"device_id": device.device_id, "attribute": attribute}
    for raw, expected in ((0, False), (1, True), (False, False), ("on", True)):
        await hass.services.async_call(
            DOMAIN,
            "set_attribute",
            {**payload, "value": raw},
            blocking=True,
        )
        device.set_attribute.assert_called_once_with(attr=attribute, value=expected)
        assert device.set_attribute.call_args.kwargs["value"] is expected
        device.set_attribute.reset_mock()
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "set_attribute",
            {**payload, "value": 2},
            blocking=True,
        )
    device.set_attribute.assert_not_called()
