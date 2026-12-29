"""Midea Humidifier entries."""

import logging
from typing import Any, cast

from homeassistant.components.humidifier import (
    HumidifierDeviceClass,
    HumidifierEntity,
    HumidifierEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, CONF_SWITCHES, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from midealan.device import DeviceType
from midealan.devices.a1 import MideaA1Device
from midealan.devices.fd import MideaFDDevice

from .const import DEVICES, DOMAIN
from .midea_devices import MIDEA_DEVICES
from .midea_entity import MideaEntity

_LOGGER = logging.getLogger(__name__)

TANK_FULL_LEVEL = 100


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up humidifier entries."""
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    device = hass.data[DOMAIN][DEVICES].get(device_id)
    extra_switches = config_entry.options.get(CONF_SWITCHES, [])
    devs: list[MideaA1Humidifier | MideaFDHumidifier] = []
    for entity_key, config in cast(
        "dict",
        MIDEA_DEVICES[device.device_type]["entities"],
    ).items():
        if config["type"] == Platform.HUMIDIFIER and (
            config.get("default") or entity_key in extra_switches
        ):
            if device.device_type == DeviceType.A1:
                devs.append(MideaA1Humidifier(device, entity_key))
            if device.device_type == DeviceType.FD:
                devs.append(MideaFDHumidifier(device, entity_key))
    async_add_entities(devs)


type MideaHumidifierDevice = MideaFDDevice | MideaA1Device


class MideaHumidifier(MideaEntity, HumidifierEntity):
    """Midea Humidifier Entries Base Class."""

    _device: MideaHumidifierDevice

    def __init__(self, device: MideaHumidifierDevice, entity_key: str) -> None:
        """Midea Humidifier entity init."""
        super().__init__(device, entity_key)

    @property
    def current_humidity(self) -> float | None:
        """Midea Humidifier current humidity."""
        return cast("float", self._device.get_attribute("current_humidity"))

    @property
    def target_humidity(self) -> float:
        """Midea Humidifier target humidity."""
        return cast("float", self._device.get_attribute("target_humidity"))

    @property
    def target_humidity_step(self) -> float:
        """Midea Humidifier target humidity step."""
        return 1.0

    @property
    def mode(self) -> str:
        """Midea Humidifier mode."""
        return cast("str", self._device.get_attribute("mode"))

    @property
    def available_modes(self) -> list[str] | None:
        """Midea Humidifier available modes."""
        return cast("list", self._device.modes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Midea Humidifier extra state attributes."""
        attrs: dict[str, Any] = dict(super().extra_state_attributes or {})

        # Water tank status reported by the device as attribute "tank".
        tank = self._device.get_attribute("tank")
        attrs["tank"] = tank

        # For A1 devices, use the library's pre-calculated tank_full attribute.
        # For other devices (like FD), assume 100 or more means the tank is full.
        if self._device.device_type == DeviceType.A1:
            attrs["tank_full"] = self._device.get_attribute("tank_full")
            attrs["humidity_step"] = self.target_humidity_step
        else:
            attrs["tank_full"] = (
                isinstance(tank, (int, float)) and tank >= TANK_FULL_LEVEL
            )

        return attrs

    def set_humidity(self, humidity: int) -> None:
        """Midea Humidifier set humidity."""
        step = self.target_humidity_step
        if step > 1:
            step_value = int(step)
            humidity = int((humidity / step_value) + 0.5) * step_value
            minimum = int(self.min_humidity)
            maximum = int(self.max_humidity)
            first_valid_step = ((minimum + step_value - 1) // step_value) * step_value
            last_valid_step = (maximum // step_value) * step_value
            humidity = max(first_valid_step, min(last_valid_step, humidity))
        self._device.set_attribute("target_humidity", humidity)

    def set_mode(self, mode: str) -> None:
        """Midea Humidifier set mode."""
        self._device.set_attribute("mode", mode)

    @property
    def is_on(self) -> bool:
        """Midea Humidifier is on."""
        return cast("bool", self._device.get_attribute(attr="power"))

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Humidifier turn on."""
        self._device.set_attribute(attr="power", value=True)

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Humidifier turn off."""
        self._device.set_attribute(attr="power", value=False)

    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Humidifier update state."""
        if not self.hass:
            _LOGGER.warning(
                "Humidifier update_state skipped for %s [%s]: HASS is None",
                self.name,
                type(self),
            )
            return
        self.schedule_update_if_running()


class MideaA1Humidifier(MideaHumidifier):
    """Midea A1 Humidifier Entries."""

    _device: MideaA1Device

    def __init__(self, device: MideaA1Device, entity_key: str) -> None:
        """Midea A1 Humidifier entity init."""
        super().__init__(device, entity_key)
        self._attr_min_humidity: float = 35
        self._attr_max_humidity: float = 85
        self._attr_device_class = HumidifierDeviceClass.DEHUMIDIFIER
        self._attr_supported_features = HumidifierEntityFeature.MODES

    @property
    def target_humidity_step(self) -> float:
        """Midea A1 target humidity step from library customization."""
        return float(self._device.humidity_step)


class MideaFDHumidifier(MideaHumidifier):
    """Midea FD Humidifier Entries."""

    _device: MideaFDDevice

    def __init__(self, device: MideaFDDevice, entity_key: str) -> None:
        """Midea FD Humidifier entity init."""
        super().__init__(device, entity_key)
        self._attr_min_humidity: float = 35
        self._attr_max_humidity: float = 85
        self._attr_device_class = HumidifierDeviceClass.HUMIDIFIER
        self._attr_supported_features = HumidifierEntityFeature.MODES
