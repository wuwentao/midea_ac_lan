"""Switch for Midea Lan."""

from dataclasses import dataclass
from typing import Any, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_SWITCHES,
    STATE_OFF,
    STATE_ON,
    Platform,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import ToggleEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from midealan.device import DeviceType, MideaDevice
from midealan.devices.ed import DeviceAttributes as EDAttributes
from midealan.devices.ed import MideaEDDevice

from .const import (
    DEVICES,
    DOMAIN,
    clear_pending_mode_command,
    normalize_entity_options,
    pending_mode_command,
    set_pending_mode_command,
    supports_device,
)
from .midea_devices import MIDEA_DEVICES
from .midea_entity import MideaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switches for device."""
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    device = hass.data[DOMAIN][DEVICES].get(device_id)
    entity_configs = cast(
        "dict",
        MIDEA_DEVICES[device.device_type]["entities"],
    )
    extra_switches = normalize_entity_options(
        set(config_entry.options.get(CONF_SWITCHES, [])),
        entity_configs,
    )
    switches = []
    for entity_key, config in entity_configs.items():
        if (
            config["type"] != Platform.SWITCH
            or not supports_device(
                device.model,
                device.subtype,
                config,
                device.manufacturer_code,
            )
            or (not config.get("default") and entity_key not in extra_switches)
        ):
            continue
        required_attribute = config.get("required_attribute")
        if (
            required_attribute is not None
            and required_attribute not in device.attributes
        ):
            continue
        if device.device_type == DeviceType.ED and entity_key == "tea_bar":
            dev: MideaSwitch = MideaEDTeaBarBoilSwitch(device, entity_key)
        elif device.device_type == DeviceType.ED and entity_key == "tea_bar_child_lock":
            dev = MideaEDTeaBarChildLockSwitch(device, entity_key)
        elif config.get("restore_last_value"):
            dev = MideaRestoreSwitch(device, entity_key)
        else:
            dev = MideaSwitch(device, entity_key)
        switches.append(dev)
    async_add_entities(switches)


class MideaSwitch(MideaEntity, ToggleEntity):
    """Represent a Midea switch."""

    def __init__(self, device: MideaDevice, entity_key: str) -> None:
        """Initialize a Midea switch."""
        super().__init__(device, entity_key)
        self._optimistic_value: bool | None = None

    @property
    def is_on(self) -> bool | None:
        """Whether the switch is on."""
        value = self._device.get_attribute(self._state_attribute_key)
        if value is None and self._config.get("optimistic"):
            return self._optimistic_value
        if "on_value" in self._config:
            return bool(value == self._config["on_value"])
        return cast("bool", value)

    @property
    def assumed_state(self) -> bool:
        """Whether the switch state is based on the last command."""
        return bool(self._config.get("optimistic"))

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Turn on switch."""
        if self._config.get("off_only_when_active"):
            set_pending_mode_command(
                self._device,
                self._state_attribute_key,
                True,
            )
        self._device.set_attribute(
            attr=self._attribute_key,
            value=self._config.get("on_value", True),
        )
        if self._config.get("optimistic"):
            self._optimistic_value = True
            if self.hass:
                self.schedule_update_if_running()

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Turn off switch."""
        if self._config.get("off_only_when_active"):
            pending = pending_mode_command(self._device)
            requested_other_mode = bool(
                pending is not None
                and pending[0] != self._state_attribute_key
                and pending[1],
            )
            if requested_other_mode or (
                self.is_on is not True and pending != (self._state_attribute_key, True)
            ):
                return
        self._device.set_attribute(
            attr=self._attribute_key,
            value=self._config.get("off_value", False),
        )
        if self._config.get("off_only_when_active"):
            set_pending_mode_command(
                self._device,
                self._state_attribute_key,
                False,
            )
        if self._config.get("optimistic"):
            self._optimistic_value = False
            if self.hass:
                self.schedule_update_if_running()

    @callback
    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Forget an unconfirmed command once the device reports the attribute."""
        if self._config.get("off_only_when_active"):
            entities = cast(
                "dict",
                MIDEA_DEVICES[self._device.device_type]["entities"],
            )
            mode_attributes = {
                config.get("state_attribute", key)
                for key, config in entities.items()
                if config.get("off_only_when_active")
            }
            if mode_attributes.intersection(status):
                clear_pending_mode_command(self._device)
        super().update_state(status)

    async def async_turn_on(
        self,
        **kwargs: Any,  # ruff: ignore[any-type, unused-method-argument]
    ) -> None:
        """Turn on a CA switch through its awaited device transaction."""
        if self._device.device_type == DeviceType.CA:
            await self._device.async_set_attribute(
                attr=self._attribute_key,
                value=self._config.get("on_value", True),
            )
            return
        await self.hass.async_add_executor_job(self.turn_on)

    async def async_turn_off(
        self,
        **kwargs: Any,  # ruff: ignore[any-type, unused-method-argument]
    ) -> None:
        """Turn off a CA switch through its awaited device transaction."""
        if self._device.device_type == DeviceType.CA:
            await self._device.async_set_attribute(
                attr=self._attribute_key,
                value=self._config.get("off_value", False),
            )
            return
        await self.hass.async_add_executor_job(self.turn_off)


class MideaRestoreSwitch(MideaSwitch, RestoreEntity):
    """Restore the last Home Assistant state for unreported switches.

    Some Midea devices do not report the state of certain switches back
    to clients; ``midea-lan`` initializes those attributes with their
    defaults on each restart and attaches them to subsequent commands.
    Restoring the last Home Assistant state reapplies the saved
    preference on startup.
    """

    @dataclass
    class RestoreData(ExtraStoredData):
        """Keep the local setting even when HA stores the entity as unavailable."""

        is_on: bool

        def as_dict(self) -> dict[str, Any]:
            """Serialize the switch preference.

            Returns
            -------
            Serialized on/off preference.

            """
            return {"is_on": self.is_on}

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Persist the local preference independently from entity availability."""
        return self.RestoreData(is_on=bool(self.is_on))

    async def async_added_to_hass(self) -> None:
        """Register for device updates and restore the saved state."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        restored_on: bool | None = None
        if last_state is not None and last_state.state in {STATE_ON, STATE_OFF}:
            restored_on = last_state.state == STATE_ON
        else:
            extra_data = await self.async_get_last_extra_data()
            if extra_data is not None:
                restored_on = extra_data.as_dict().get("is_on")
        if not isinstance(restored_on, bool):
            return
        if restored_on == self.is_on:
            return
        if restored_on:
            await self.async_turn_on()
        else:
            await self.async_turn_off()


class MideaEDTeaBarBoilSwitch(MideaSwitch):
    """Accessible one-control switch for a subtype-395 tea bar."""

    _device: MideaEDDevice

    @property
    def is_on(self) -> bool:
        """Whether the automatic fill-and-boil cycle is active."""
        return bool(
            self._device.get_attribute(EDAttributes.boiling)
            or self._device.get_attribute(EDAttributes.dispensing),
        )

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Start the appliance's normal automatic fill-and-boil cycle."""
        self._device.set_attribute(EDAttributes.boiling, True)

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Stop the active boil cycle."""
        self._device.set_attribute(EDAttributes.boiling, False)


class MideaEDTeaBarChildLockSwitch(MideaSwitch):
    """Expose the tea-bar child lock with on/off switch semantics."""

    _device: MideaEDDevice

    @property
    def is_on(self) -> bool:
        """Whether the appliance child lock is enabled."""
        return bool(self._device.get_attribute(EDAttributes.child_lock))

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Enable the child lock using the official model command."""
        self._device.set_attribute(EDAttributes.child_lock, True)

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Disable the child lock using the official model command."""
        self._device.set_attribute(EDAttributes.child_lock, False)
