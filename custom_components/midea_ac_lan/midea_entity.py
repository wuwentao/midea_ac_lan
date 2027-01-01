"""Base entity for Midea Lan."""

import logging
from collections.abc import Mapping
from typing import Any, cast

from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import callback

if (MAJOR_VERSION, MINOR_VERSION) >= (2023, 9):
    from homeassistant.helpers.device_registry import DeviceInfo
else:
    from homeassistant.helpers.entity import (  # type: ignore[attr-defined]
        DeviceInfo,
    )
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, format_mac
from homeassistant.helpers.entity import Entity
from midealan.device import MideaDevice

from .const import DOMAIN
from .midea_devices import MIDEA_DEVICES

_LOGGER = logging.getLogger(__name__)


class MideaEntity(Entity):
    """Base Midea entity."""

    def __init__(self, device: MideaDevice, entity_key: str) -> None:
        """Initialize Midea base entity."""
        self._device = device
        self._config = cast(
            "dict",
            MIDEA_DEVICES[self._device.device_type]["entities"],
        )[entity_key]
        self._entity_key = entity_key
        self._attribute_key = self._config.get("attribute", entity_key)
        self._state_attribute_key = self._config.get(
            "state_attribute",
            self._attribute_key,
        )
        self._unique_id = f"{DOMAIN}.{self._device.device_id}_{entity_key}"
        # Keep entity_id unset so HA restores the registry value for existing
        # users and applies its configured format when an ID is explicitly
        # recreated. The unique_id above remains the stable registry key.
        self._device_name = self._device.name

        # HA language setting:
        # 1. hass.config.language: Settings / System / General settings
        # 2. user language setting in user profile setting
        # Entity name translation based on hass.config.language
        # add language in /config/configuration.yaml will disable web UI setting
        # homeassistant:
        #    language: zh-Hans  # ruff:ignore[commented-out-code]

        # Translating the name and attributes of entities:
        # https://developers.home-assistant.io/blog/2023/03/27/entity_name_translations/#translating-entity-name
        # https://developers.home-assistant.io/docs/internationalization/core
        # translation_key: if defined, Home Assistant will try to find a
        # translation in translations/<lang>.json.
        # If translation exists -> UI shows the translated string.
        # If translation not found -> fallback to "name" / device_class / entity_id.
        # translation_key_by_model: a model whose panel names differ (e.g. a
        # dishwasher's programs) can use its own key, so its state names match.
        by_model = self._config.get("translation_key_by_model", {})
        self._attr_translation_key = by_model.get(
            str(self._device.model),
            self._config.get("translation_key"),
        )

        # has_entity_name: MUST be True in modern HA (old False behavior is deprecated).
        self._attr_has_entity_name = True

        # Step 1: translation_key is defined
        # - If translation is found in the current language:
        #       -> UI displays the translated string.
        if self._attr_translation_key is not None:
            # skip set attr_name and use translation_key
            pass
            # set attr_name to None will only show device name without translaion_key
        # Step 2: No translation_key
        # but english "name" is explicitly set in config:
        #       -> UI displays this name directly (highest priority).
        elif self._config.get("name") is not None:
            self._attr_name = self._config["name"]
        # Step 3: No translation_key, no name,
        # fallback to device_class default label.
        # Example: device_class = temperature -> "Temperature".
        elif "device_class" in self._config:
            self._attr_name = None  # Let HA generate from device_class
        # Step 4: Nothing available (no translation_key, no name, no
        # device_class). With has_entity_name=True HA already prepends the
        # device name, so the entity's own name must be None — the entity then
        # represents the device's main feature and shows just the device name.
        # (The previous fallback embedded the device name itself, yielding a
        # doubled "DeviceName DeviceName", or "DeviceName None" when a null
        # "name" key was present.)
        else:
            self._attr_name = None

        # Optional entity registry hints from the device config:
        # - entity_category: mark an entity as CONFIG/DIAGNOSTIC so HA groups it
        #   away from the main controls.
        # - entity_registry_enabled_default: hide noisy/raw entities by default;
        #   users can still opt in from the entity registry.
        entity_category = self._config.get("entity_category")
        if entity_category is not None:
            self._attr_entity_category = entity_category
        registry_enabled_default = self._config.get(
            "entity_registry_enabled_default",
        )
        if registry_enabled_default is not None:
            self._attr_entity_registry_enabled_default = registry_enabled_default

    @property
    def device(self) -> MideaDevice:
        """Underlying Midea device instance."""
        return self._device

    @property
    def device_info(self) -> DeviceInfo:
        """Device registry info for the entity."""
        info: DeviceInfo = {
            "manufacturer": "Midea",
            "model": f"{MIDEA_DEVICES[self._device.device_type]['name']} "
            f"{self._device.model}"
            f" ({self._device.subtype})",
            "identifiers": {(DOMAIN, str(self._device.device_id))},
            "name": self._device_name,
        }
        if self._device.mac:
            info["connections"] = {
                (CONNECTION_NETWORK_MAC, format_mac(self._device.mac)),
            }
        if self._device.serial_number:
            info["serial_number"] = self._device.serial_number
        return info

    @property
    def unique_id(self) -> str:
        """Unique id of the entity."""
        return self._unique_id

    @property
    def should_poll(self) -> bool:
        """Whether the integration should poll for updates."""
        return False

    def _required_capability_available(self) -> bool:
        """Whether this entity's optional hardware feature was reported."""
        required_capability = self._config.get("required_capability")
        if not required_capability:
            return True
        capabilities = getattr(self._device, "capabilities", {})
        if not isinstance(capabilities, Mapping):
            return not getattr(self._device, "capabilities_reported", False)
        # A missing capability map on a legacy protocol keeps the existing
        # controls available. Explicit customize overrides still take effect,
        # even before a B5 response is available.
        if required_capability not in capabilities:
            return not getattr(self._device, "capabilities_reported", False)
        return bool(capabilities[required_capability])

    def _required_any_capability_available(self) -> bool:
        """Whether at least one of the alternative hardware features exists."""
        required = self._config.get("required_any_capability")
        if not required:
            return True
        capabilities = getattr(self._device, "capabilities", {})
        if not isinstance(capabilities, Mapping):
            return not getattr(self._device, "capabilities_reported", False)
        reported = [key for key in required if key in capabilities]
        if not reported:
            return not getattr(self._device, "capabilities_reported", False)
        return any(bool(capabilities[key]) for key in reported)

    def _required_device_property_available(self) -> bool:
        """Whether the library confirms this optional device feature."""
        property_name = self._config.get("required_device_property")
        # Older midea-lan releases do not expose this feature property. Keep
        # their historical behavior until the library API is available.
        return property_name is None or bool(
            getattr(self._device, property_name, True),
        )

    def _required_swing_mode_available(self) -> bool:
        """Whether the B5 profile reports this swing direction."""
        required_swing_mode = self._config.get("required_swing_mode")
        if required_swing_mode is None:
            return True
        capabilities = getattr(self._device, "capabilities", {})
        reported_modes = (
            capabilities.get("swing_modes")
            if isinstance(capabilities, Mapping)
            else None
        )
        if isinstance(reported_modes, list):
            return required_swing_mode in reported_modes
        return not getattr(self._device, "capabilities_reported", False)

    def _required_attribute_available(self) -> bool:
        """Whether this entity's optional reported state has been received."""
        value_attribute = self._config.get("available_value_attribute")
        required_attribute = self._config.get("required_attribute")
        return (
            (
                value_attribute is None
                or self._device.get_attribute(value_attribute) is not None
            )
            and (
                required_attribute is None
                or self._device.get_attribute(required_attribute) is not None
            )
        )

    @property
    def available(self) -> bool:
        """Whether the entity is available."""
        if not self._device.available:
            return False
        if (
            not self._required_capability_available()
            or not self._required_any_capability_available()
            or not self._required_device_property_available()
            or not self._required_swing_mode_available()
        ):
            return False
        state_attribute = self._config.get("available_attribute")
        if state_attribute and not self._device.get_attribute(state_attribute):
            return False
        return self._required_attribute_available()

    @property
    def icon(self) -> str:
        """Icon for the entity."""
        return cast("str", self._config.get("icon"))

    async def async_added_to_hass(self) -> None:
        """Subscribe to device updates once the entity is added to HA.

        Registering the callback here (rather than in ``__init__``) ensures an
        entity that is constructed but never added to HA never receives updates,
        which avoids the recurring "HASS is None" warnings.
        """
        await super().async_added_to_hass()
        self._device.register_update(self.update_state)

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from device updates when the entity is removed from HA."""
        await super().async_will_remove_from_hass()
        self._device.unregister_update(self.update_state)

    @callback
    def schedule_update_if_running(self) -> None:
        """Schedule a state write unless HA is shutting down.

        Shared by the base ``update_state`` and by the per-device-type
        subclasses that override it (climate, fan, light, water_heater,
        humidifier), so the shutdown guard lives in exactly one place and the
        main control entities are protected too (issues #798 and #809).

        The caller is responsible for the ``self.hass is None`` guard.

        Raises:
            RuntimeError: If ``schedule_update_ha_state()`` fails for a reason
                other than the event loop being closed during shutdown.

        """
        if self.hass.is_stopping:
            _LOGGER.debug(
                "MideaEntity update_state for %s [%s]: HASS is stopping",
                self.name,
                type(self),
            )
            return

        # A device background thread can still deliver an update after the HA
        # event loop has been closed during shutdown. Scheduling a state write
        # then raises RuntimeError because the loop is already closed (issues
        # #798 and #809). The is_stopping guard above covers the common case,
        # but a race remains between that check and the schedule call, so also
        # guard against the closed loop and swallow the residual RuntimeError.
        if self.hass.loop.is_closed():
            return
        try:
            self.schedule_update_ha_state()
        except RuntimeError:
            # Only swallow the shutdown race; re-raise any unrelated RuntimeError.
            if not self.hass.loop.is_closed():
                raise
            _LOGGER.debug(
                "Ignoring update for %s: event loop closed during shutdown",
                self.name,
            )

    @callback
    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Update entity state."""
        if not self.hass:
            # Defensive guard for the is_stopping access below. Since the update
            # callback is now registered in async_added_to_hass (#869), hass is
            # always set on the normal path, so this is debug (like is_stopping).
            _LOGGER.debug(
                "MideaEntity update_state for %s [%s] with status %s: HASS is None",
                self.name,
                type(self),
                status,
            )
            return

        availability_update_attributes = self._config.get(
            "availability_update_attributes",
            [],
        )
        if (
            self._state_attribute_key not in status
            and "available" not in status
            and self._config.get("available_attribute") not in status
            and "capabilities" not in status
            and not any(key in status for key in availability_update_attributes)
        ):
            return

        self.schedule_update_if_running()
