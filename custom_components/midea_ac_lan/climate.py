"""Midea Climate entries."""

import json
import logging
from math import floor, isfinite
from typing import Any, ClassVar, cast, override

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    PRESET_AWAY,
    PRESET_BOOST,
    PRESET_COMFORT,
    PRESET_ECO,
    PRESET_NONE,
    PRESET_SLEEP,
    SWING_BOTH,
    SWING_HORIZONTAL,
    SWING_OFF,
    SWING_ON,
    SWING_VERTICAL,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_TEMPERATURE,
    CONF_CUSTOMIZE,
    CONF_DEVICE_ID,
    CONF_SWITCHES,
    MAJOR_VERSION,
    MINOR_VERSION,
    PRECISION_HALVES,
    PRECISION_WHOLE,
    Platform,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from midealan.device import DeviceType
from midealan.devices.ac import DeviceAttributes as ACAttributes
from midealan.devices.ac import MideaACDevice
from midealan.devices.ac.message import BB_DRY_MODES
from midealan.devices.c1 import DeviceAttributes as C1Attributes
from midealan.devices.c1 import MideaC1Device
from midealan.devices.c3 import DeviceAttributes as C3Attributes
from midealan.devices.c3 import MideaC3Device
from midealan.devices.cc import DeviceAttributes as CCAttributes
from midealan.devices.cc import MideaCCDevice
from midealan.devices.cf import DeviceAttributes as CFAttributes
from midealan.devices.cf import MideaCFDevice
from midealan.devices.ed import DeviceAttributes as EDAttributes
from midealan.devices.ed import MideaEDDevice
from midealan.devices.fb import DeviceAttributes as FBAttributes
from midealan.devices.fb import MideaFBDevice

from .const import DEVICES, DOMAIN, FanSpeed, supports_device
from .midea_devices import MIDEA_DEVICES
from .midea_entity import MideaEntity
from .native_temperature import NativeTemperatureCompat

_LOGGER = logging.getLogger(__name__)


TEMPERATURE_MAX = 30
TEMPERATURE_MIN = 16

FAN_SILENT = "silent"
FAN_FULL_SPEED = "full"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up climate entries."""
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    device = hass.data[DOMAIN][DEVICES].get(device_id)
    extra_switches = config_entry.options.get(CONF_SWITCHES, [])
    devs: list[
        MideaACClimate
        | MideaCCClimate
        | MideaCFClimate
        | MideaC3Climate
        | MideaC1Climate
        | MideaFBClimate
        | MideaEDTeaBarClimate
    ] = []
    for entity_key, config in cast(
        "dict",
        MIDEA_DEVICES[device.device_type]["entities"],
    ).items():
        if (
            config["type"] == Platform.CLIMATE
            and supports_device(device.model, device.subtype, config)
            and (config.get("default") or entity_key in extra_switches)
        ):
            if device.device_type == DeviceType.AC:
                # add config_entry args to fix indoor_humidity error bug
                devs.append(MideaACClimate(device, entity_key, config_entry))
            elif device.device_type == DeviceType.CC:
                devs.append(MideaCCClimate(device, entity_key))
            elif device.device_type == DeviceType.CF:
                devs.append(MideaCFClimate(device, entity_key))
            elif device.device_type == DeviceType.C3:
                devs.append(MideaC3Climate(device, entity_key, config["zone"]))
            elif device.device_type == DeviceType.C1:
                devs.append(MideaC1Climate(device, entity_key))
            elif device.device_type == DeviceType.FB:
                devs.append(MideaFBClimate(device, entity_key))
            elif device.device_type == DeviceType.ED:
                devs.append(MideaEDTeaBarClimate(device, entity_key))
    for entity in devs:
        if isinstance(entity, MideaClimate):
            entity.configure_extra_climate_attributes(config_entry)
    async_add_entities(devs)


type MideaSetTemperatureDevice = (
    MideaACDevice | MideaCCDevice | MideaCFDevice | MideaC3Device | MideaFBDevice
)
type MideaClimateDevice = MideaSetTemperatureDevice | MideaC1Device


class MideaClimate(NativeTemperatureCompat, MideaEntity, ClimateEntity):
    """Midea Climate Entries Base Class."""

    # https://developers.home-assistant.io/blog/2024/01/24/climate-climateentityfeatures-expanded
    _enable_turn_on_off_backwards_compatibility: bool = (
        False  # maybe remove after 2025.1
    )

    _device: MideaClimateDevice

    _attr_max_temp: float = TEMPERATURE_MAX
    _attr_min_temp: float = TEMPERATURE_MIN
    _attr_native_target_temperature_high: float | None = TEMPERATURE_MAX
    _attr_native_target_temperature_low: float | None = TEMPERATURE_MIN
    _attr_native_temperature_unit: str = UnitOfTemperature.CELSIUS

    def __init__(self, device: MideaClimateDevice, entity_key: str) -> None:
        """Midea Climate entity init."""
        super().__init__(device, entity_key)
        self._expose_extra_climate_attributes = False

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea Climate supported features."""
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.FAN_MODE
            | ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.SWING_MODE
        )
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def hvac_mode(self) -> HVACMode:
        """Midea Climate hvac mode."""
        if self._device.get_attribute("power"):
            mode = cast("int", self._device.get_attribute("mode"))
            # Guard against an out-of-range/undefined device mode so a malformed
            # frame cannot raise IndexError on every state render.
            if 0 <= mode < len(self.hvac_modes):
                return self.hvac_modes[mode]
        return HVACMode.OFF

    @property
    def native_target_temperature(self) -> float:
        """Midea Climate target temperature."""
        return cast("float", self._device.get_attribute("target_temperature"))

    @property
    def native_current_temperature(self) -> float | None:
        """Midea Climate current temperature."""
        return cast("float | None", self._device.get_attribute("indoor_temperature"))

    @property
    def preset_mode(self) -> str:
        """Midea Climate preset mode."""
        if self._device.get_attribute("comfort_mode"):
            mode = PRESET_COMFORT
        elif self._device.get_attribute("eco_mode"):
            mode = PRESET_ECO
        elif self._device.get_attribute("boost_mode"):
            mode = PRESET_BOOST
        elif self._device.get_attribute("sleep_mode"):
            mode = PRESET_SLEEP
        elif self._device.get_attribute("frost_protect"):
            mode = PRESET_AWAY
        else:
            mode = PRESET_NONE
        return str(mode)

    @property
    def extra_state_attributes(self) -> dict:
        """Midea Climate extra state attributes.

        By default, this is intentionally empty. Returning the whole device
        attribute dict rewrote
        this control entity's recorder row whenever any telemetry value
        (indoor/outdoor temperature, compressor, power, energy, ...) drifted,
        even while the climate state itself was unchanged. The control-relevant
        state is already carried by the native climate attributes
        (hvac_mode/action, target/current temperature, fan, swing, preset) and
        by the dedicated per-attribute sensor entities, so expose nothing extra.
        """
        if self._expose_extra_climate_attributes:
            return cast("dict", self._device.attributes)
        return {}

    def configure_extra_climate_attributes(self, config_entry: ConfigEntry) -> None:
        """Parse the opt-in legacy climate attribute compatibility setting."""
        customize = config_entry.options.get(CONF_CUSTOMIZE, "")
        if not customize:
            return
        try:
            params = json.loads(customize)
        except (ValueError, TypeError):
            return
        if isinstance(params, dict):
            self._expose_extra_climate_attributes = (
                params.get("extra_climate_attributes") is True
            )

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Climate turn on."""
        self._device.set_attribute(attr="power", value=True)

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Climate turn off."""
        self._device.set_attribute(attr="power", value=False)

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Midea Climate set temperature."""
        if ATTR_TEMPERATURE not in kwargs:
            return
        temperature = float(int((float(kwargs[ATTR_TEMPERATURE]) * 2) + 0.5)) / 2
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            try:
                mode = self.hvac_modes.index(hvac_mode.lower()) if hvac_mode else None
                target_device = cast("MideaSetTemperatureDevice", self._device)
                target_device.set_target_temperature(
                    target_temperature=temperature,
                    mode=mode,
                    zone=None,
                )
            except ValueError:
                _LOGGER.exception("Error setting temperature with: %s", kwargs)

    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Midea Climate set hvac mode."""
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self._device.set_attribute(
                attr="mode",
                value=self.hvac_modes.index(hvac_mode),
            )

    def set_preset_mode(self, preset_mode: str) -> None:
        """Midea Climate set preset mode."""
        old_mode = self.preset_mode
        preset_mode = preset_mode.lower()
        # Not every subclass declares a preset list.
        supported = getattr(self, "_attr_preset_modes", None)
        if supported is not None:
            supported = self.preset_modes
        if supported is not None and preset_mode not in supported:
            _LOGGER.debug("Ignoring unsupported preset mode: %s", preset_mode)
            return
        if preset_mode == PRESET_AWAY:
            self._device.set_attribute(attr="frost_protect", value=True)
        elif preset_mode == PRESET_COMFORT:
            self._device.set_attribute(attr="comfort_mode", value=True)
        elif preset_mode == PRESET_SLEEP:
            self._device.set_attribute(attr="sleep_mode", value=True)
        elif preset_mode == PRESET_ECO:
            self._device.set_attribute(attr="eco_mode", value=True)
        elif preset_mode == PRESET_BOOST:
            self._device.set_attribute(attr="boost_mode", value=True)
        elif old_mode == PRESET_AWAY:
            self._device.set_attribute(attr="frost_protect", value=False)
        elif old_mode == PRESET_COMFORT:
            self._device.set_attribute(attr="comfort_mode", value=False)
        elif old_mode == PRESET_SLEEP:
            self._device.set_attribute(attr="sleep_mode", value=False)
        elif old_mode == PRESET_ECO:
            self._device.set_attribute(attr="eco_mode", value=False)
        elif old_mode == PRESET_BOOST:
            self._device.set_attribute(attr="boost_mode", value=False)

    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea Climate update state."""
        if not self.hass:
            _LOGGER.warning(
                "Climate update_state skipped for %s [%s]: HASS is None",
                self.name,
                type(self),
            )
            return
        self.schedule_update_if_running()


class MideaEDTeaBarClimate(NativeTemperatureCompat, MideaEntity, ClimateEntity):
    """On/off heater and temperature control for the subtype-395 tea bar."""

    _enable_turn_on_off_backwards_compatibility = False
    _device: MideaEDDevice
    _attr_hvac_modes: ClassVar[list[HVACMode]] = [HVACMode.OFF, HVACMode.HEAT]
    _attr_max_temp = 100
    _attr_min_temp = 40
    _attr_target_temperature_step = PRECISION_WHOLE
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_target_temperature_high: float | None = None
    _attr_native_target_temperature_low: float | None = None

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Expose the official boil toggle and direct target control."""
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def hvac_mode(self) -> HVACMode:
        """Report heat only while the automatic fill-and-boil cycle is active."""
        active = bool(
            self._device.get_attribute(EDAttributes.boiling)
            or self._device.get_attribute(EDAttributes.dispensing),
        )
        return HVACMode.HEAT if active else HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        """Distinguish idle from the automatic fill-and-boil cycle."""
        active = bool(
            self._device.get_attribute(EDAttributes.boiling)
            or self._device.get_attribute(EDAttributes.dispensing),
        )
        return HVACAction.HEATING if active else HVACAction.OFF

    @property
    def native_current_temperature(self) -> float | None:
        """Current kettle temperature."""
        return cast(
            "float | None",
            self._device.get_attribute(EDAttributes.current_temperature),
        )

    @property
    def native_target_temperature(self) -> float | None:
        """Selected boil target temperature."""
        return cast(
            "float | None",
            self._device.get_attribute(EDAttributes.target_temperature),
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose only tea-bar states backed by the official protocol."""
        return {
            str(EDAttributes.heating): self._device.get_attribute(
                EDAttributes.heating,
            ),
            str(EDAttributes.dispensing): self._device.get_attribute(
                EDAttributes.dispensing,
            ),
            str(EDAttributes.keep_warm_remaining): self._device.get_attribute(
                EDAttributes.keep_warm_remaining,
            ),
        }

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Start boiling with the official selected-temperature command."""
        if ATTR_TEMPERATURE not in kwargs:
            return
        self._device.set_attribute(
            EDAttributes.boil_temperature,
            float(kwargs[ATTR_TEMPERATURE]),
        )

    @override
    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Use the official normal-boil command for heat and stop for off."""
        if hvac_mode == HVACMode.HEAT:
            self.turn_on()
        elif hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            _LOGGER.warning("Ignoring unsupported tea bar HVAC mode: %s", hvac_mode)

    @override
    def turn_on(self) -> None:
        """Start the official automatic fill-and-boil-to-100 cycle."""
        self._device.set_attribute(EDAttributes.boiling, True)

    @override
    def turn_off(self) -> None:
        """Stop the active cycle with the official heat-start off command."""
        self._device.set_attribute(EDAttributes.boiling, False)

    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Schedule a Home Assistant state update."""
        if not self.hass:
            _LOGGER.warning(
                "Climate update_state skipped for %s [%s]: HASS is None",
                self.name,
                type(self),
            )
            return
        self.schedule_update_if_running()


class MideaACClimate(MideaClimate):  # ruff: ignore[too-many-public-methods]
    """Midea AC Climate Entries."""

    # This entity implements Home Assistant's complete climate control API.
    # pylint: disable=too-many-public-methods

    _device: MideaACDevice

    def __init__(
        self,
        device: MideaACDevice,
        entity_key: str,
        config_entry: ConfigEntry,
    ) -> None:
        """Midea AC Climate entity init."""
        super().__init__(device, entity_key)
        # fixed positional map: device "mode" int -> HVACMode. DO NOT reorder,
        # the device mode value indexes into this list.
        self._mode_index = [
            HVACMode.OFF,
            HVACMode.AUTO,
            HVACMode.COOL,
            HVACMode.DRY,
            HVACMode.HEAT,
            HVACMode.FAN_ONLY,
        ]
        self._attr_hvac_modes = list(self._mode_index)
        # customize overrides parsed once; B5 capabilities read dynamically
        # (they arrive after the first refresh, so hvac_modes/supported_features
        # are computed lazily — priority: customize > B5 > defaults)
        self._customize_swing: bool | None = None
        self._customize_hvac_modes: list[HVACMode] | None = None
        self._customize_preset_modes: list[str] | None = None
        self._customize_fan_modes: list[str] | None = None
        self._fan_speeds: dict[str, int] = {
            FAN_SILENT: 20,
            FAN_LOW: 40,
            FAN_MEDIUM: 60,
            FAN_HIGH: 80,
            FAN_FULL_SPEED: 100,
            FAN_AUTO: 102,
        }
        self._attr_swing_modes: list[str] = [
            SWING_OFF,
            SWING_VERTICAL,
            SWING_HORIZONTAL,
            SWING_BOTH,
        ]
        self._attr_preset_modes = [
            PRESET_NONE,
            PRESET_COMFORT,
            PRESET_ECO,
            PRESET_BOOST,
            PRESET_SLEEP,
            PRESET_AWAY,
        ]
        self._attr_fan_modes = list(self._fan_speeds.keys())
        # fix error humidity value, disable indoor_humidity
        # add config_entry args to fix indoor_humidity error bug
        self._indoor_humidity_enabled = (
            "sensors" in config_entry.options
            and "indoor_humidity" in config_entry.options["sensors"]
        )
        self._parse_capability_customize(config_entry)

    @property
    def _uses_lua_fahrenheit(self) -> bool:
        """Whether the library reports a vendor-mapped Fahrenheit setpoint."""
        return bool(getattr(self._device, "uses_fahrenheit_setpoint", False))

    def _target_celsius_to_native(self, value: float) -> float:
        """Convert a Lua setpoint Celsius value to the entity's native unit.

        Returns:
            The setpoint in the unit exposed by Home Assistant.

        """
        converter = getattr(self._device, "target_temperature_for_display", None)
        if callable(converter):
            return float(converter(value))
        return value

    def _target_native_to_celsius(self, value: float) -> float:
        """Convert an entity-native setpoint to the device's Celsius value.

        Returns:
            The setpoint in Celsius for the Midea LAN command.

        """
        converter = getattr(self._device, "target_temperature_from_display", None)
        if callable(converter):
            return float(converter(value))
        return value

    @property
    def native_temperature_unit(self) -> str:
        """Live native unit used by the model's setpoint protocol."""
        return (
            str(UnitOfTemperature.FAHRENHEIT)
            if self._uses_lua_fahrenheit
            else str(UnitOfTemperature.CELSIUS)
        )

    @property
    def native_target_temperature(self) -> float:
        """Midea AC target temperature in the live native unit."""
        value = cast(
            "float",
            self._device.get_attribute(ACAttributes.target_temperature),
        )
        return self._target_celsius_to_native(value)

    @property
    def native_current_temperature(self) -> float | None:
        """Midea AC indoor temperature in the live native unit.

        Lua's Fahrenheit lookup applies to the setpoint field only. Indoor
        temperature is a physical Celsius reading, so it uses the ordinary
        arithmetic conversion when the entity is exposed in Fahrenheit.
        """
        value = self._device.get_attribute(ACAttributes.indoor_temperature)
        if not isinstance(value, (int, float)):
            return None
        celsius = float(value)
        if not self._uses_lua_fahrenheit:
            return celsius
        return celsius * 9.0 / 5.0 + 32.0

    @property
    def native_target_temperature_low(self) -> float:
        """Lowest target temperature in the live native unit."""
        return self.min_temp

    @property
    def native_target_temperature_high(self) -> float:
        """Highest target temperature in the live native unit."""
        return self.max_temp

    def _parse_capability_customize(self, config_entry: ConfigEntry) -> None:
        """Parse the swing / hvac_modes customize overrides (highest priority).

        ``{"swing": false, "hvac_modes": ["off", "cool", "dry", "fan_only"]}``
        """
        customize = config_entry.options.get(CONF_CUSTOMIZE, "")
        if not customize:
            return
        try:
            params = json.loads(customize)
        except (ValueError, TypeError):
            return
        if not isinstance(params, dict):
            return
        if "swing" in params:
            self._customize_swing = bool(params["swing"])
        modes = params.get("hvac_modes")
        if isinstance(modes, list):
            valid = {mode.value: mode for mode in self._mode_index}
            wanted: list[HVACMode] = []
            for name in modes:
                hvac = valid.get(str(name))
                if hvac is not None and hvac not in wanted:
                    wanted.append(hvac)
            if HVACMode.OFF not in wanted:
                wanted.insert(0, HVACMode.OFF)
            if any(hvac != HVACMode.OFF for hvac in wanted):
                self._customize_hvac_modes = wanted
        presets = params.get("preset_modes")
        if isinstance(presets, list):
            valid_presets = {
                PRESET_NONE,
                PRESET_COMFORT,
                PRESET_ECO,
                PRESET_BOOST,
                PRESET_SLEEP,
                PRESET_AWAY,
            }
            wanted_p: list[str] = []
            for name in presets:
                preset = str(name)
                if preset in valid_presets and preset not in wanted_p:
                    wanted_p.append(preset)
            if PRESET_NONE not in wanted_p:
                wanted_p.insert(0, PRESET_NONE)
            # honor even an empty / none-only list (user wants no presets)
            self._customize_preset_modes = wanted_p
        fan_modes_override = params.get("fan_modes")
        if isinstance(fan_modes_override, list):
            valid_fans = list(self._fan_speeds.keys())
            wanted_f: list[str] = []
            for name in fan_modes_override:
                fan = str(name)
                if fan in valid_fans and fan not in wanted_f:
                    wanted_f.append(fan)
            if wanted_f:
                self._customize_fan_modes = wanted_f

    @property
    def swing_modes(self) -> list[str]:
        """Swing combinations actually supported (customize > B5 > defaults)."""
        if self._customize_swing is False:
            return [SWING_OFF]
        if self._customize_swing is True:
            return list(self._attr_swing_modes)
        caps = getattr(self._device, "capabilities", {})
        if isinstance(caps, dict):
            reported = caps.get("swing_modes")
            if isinstance(reported, list):
                vertical = "vertical" in reported
                horizontal = "horizontal" in reported
                modes = [SWING_OFF]
                if vertical:
                    modes.append(SWING_VERTICAL)
                if horizontal:
                    modes.append(SWING_HORIZONTAL)
                if vertical and horizontal:
                    modes.append(SWING_BOTH)
                return modes
            if getattr(self._device, "capabilities_reported", False):
                return [SWING_OFF]
        return list(self._attr_swing_modes)

    def _capability_swing(self) -> bool:
        """Whether at least one swing direction is supported."""
        return len(self.swing_modes) > 1

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """hvac_modes: customize > B5 capabilities > default full set.

        Read dynamically so capabilities decoded after the first refresh are
        reflected (they are not yet available when the entity is created).
        """
        if self._customize_hvac_modes is not None:
            return self._customize_hvac_modes
        caps = getattr(self._device, "capabilities", {})
        if not isinstance(caps, dict) or not caps:
            return list(self._mode_index)
        modes_list = caps.get("modes")
        if not isinstance(modes_list, list):
            return list(self._mode_index)
        hvac_modes = [HVACMode.OFF]
        if "auto" in modes_list:
            hvac_modes.append(HVACMode.AUTO)
        if "cool" in modes_list:
            hvac_modes.append(HVACMode.COOL)
        if "dry" in modes_list:
            hvac_modes.append(HVACMode.DRY)
        if "heat" in modes_list:
            hvac_modes.append(HVACMode.HEAT)
        # fan-only is always available on AC devices
        hvac_modes.append(HVACMode.FAN_ONLY)
        return hvac_modes

    @property
    def preset_modes(self) -> list[str]:
        """preset_modes: customize > B5 capabilities > default full set.

        B5 only declares eco and turbo (and heat implies away). comfort and
        sleep have no capability flag, so they are kept unless overridden via
        the customize ``preset_modes`` option.
        """
        all_presets = [
            PRESET_NONE,
            PRESET_COMFORT,
            PRESET_ECO,
            PRESET_BOOST,
            PRESET_SLEEP,
            PRESET_AWAY,
        ]
        if self._customize_preset_modes is not None:
            return self._customize_preset_modes
        caps = getattr(self._device, "capabilities", {})
        if not isinstance(caps, dict) or not caps:
            return all_presets
        modes_list = caps.get("modes")
        has_heat = isinstance(modes_list, list) and "heat" in modes_list
        keep = {
            PRESET_NONE: True,
            PRESET_COMFORT: True,
            PRESET_ECO: bool(caps.get("eco")),
            PRESET_BOOST: bool(caps.get("turbo_cool") or caps.get("turbo_heat")),
            PRESET_SLEEP: True,
            PRESET_AWAY: has_heat,
        }
        return [preset for preset in all_presets if keep[preset]]

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea AC Climate supported features."""
        features = super().supported_features
        if not self._capability_swing():
            features &= ~ClimateEntityFeature.SWING_MODE
        # drop the preset control entirely when no real preset is available
        if not any(preset != PRESET_NONE for preset in self.preset_modes):
            features &= ~ClimateEntityFeature.PRESET_MODE
        return features

    @property
    def hvac_mode(self) -> HVACMode:
        """Midea AC Climate hvac mode (device mode int -> fixed map)."""
        if self._device.get_attribute("power"):
            mode = cast("int", self._device.get_attribute("mode"))
            # Only confirmed BB variants extend the normal AC mode range.
            variants = getattr(self._device, "dry_modes", None)
            if (
                mode in {6, 7}
                and isinstance(variants, list)
                and BB_DRY_MODES[mode] in variants
            ):
                return HVACMode.DRY
            # The AC `mode` field is a 3-bit value (0-7) but `_mode_index` only
            # maps 0-5; guard so an out-of-spec 6/7 cannot raise IndexError.
            if 0 <= mode < len(self._mode_index):
                return self._mode_index[mode]
        return HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction | None:
        """Midea AC Climate hvac action, from the compressor group data.

        None (unknown) when the device doesn't answer the group 1 query,
        and in auto mode while the compressor runs (heating or cooling is
        not known from the reported data).
        """
        hvac_mode = self.hvac_mode
        if hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        # HVACAction.DEFROSTING exists since Home Assistant 2024.8
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 8) and self._device.get_attribute(
            ACAttributes.defrosting,
        ):
            return HVACAction.DEFROSTING  # pylint: disable=no-member
        if hvac_mode == HVACMode.FAN_ONLY:
            return HVACAction.FAN
        compressor_frequency = self._device.get_attribute(
            ACAttributes.compressor_frequency,
        )
        if compressor_frequency is None:
            return None
        if compressor_frequency == 0:
            return HVACAction.IDLE
        if hvac_mode == HVACMode.DRY:
            return HVACAction.DRYING
        if hvac_mode == HVACMode.AUTO:
            return None
        if hvac_mode == HVACMode.HEAT:
            return HVACAction.HEATING
        return HVACAction.COOLING

    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Midea AC Climate set hvac mode (via the fixed map index)."""
        if hvac_mode not in self.hvac_modes:
            _LOGGER.debug("Ignoring unsupported HVAC mode: %s", hvac_mode)
            return
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self._device.set_attribute(
                attr="mode",
                value=self._mode_index.index(hvac_mode),
            )

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Midea AC Climate set temperature (raw mode via the fixed map).

        ``hvac_modes`` is a filtered subset here, so the raw protocol mode must
        come from the fixed ``_mode_index`` and not from the displayed list.
        """
        if ATTR_TEMPERATURE not in kwargs:
            return
        temperature = self._target_native_to_celsius(float(kwargs[ATTR_TEMPERATURE]))
        temperature_step = self._device.temperature_step
        if (
            isinstance(temperature_step, bool)
            or not isinstance(temperature_step, (int, float))
            or not isfinite(temperature_step)
            or temperature_step <= 0
        ):
            temperature_step = 0.5
        temperature = (
            floor((temperature / temperature_step) + 0.5) * temperature_step
        )
        temperature = round(temperature, 2)
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode is not None and hvac_mode not in self.hvac_modes:
            _LOGGER.debug(
                "Ignoring temperature request with unsupported HVAC mode: %s",
                hvac_mode,
            )
            return
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            try:
                mode = self._mode_index.index(hvac_mode.lower()) if hvac_mode else None
                self._device.set_target_temperature(
                    target_temperature=temperature,
                    mode=mode,
                    zone=None,
                )
            except ValueError:
                _LOGGER.exception("Error setting temperature with: %s", kwargs)

    @property
    def fan_mode(self) -> str:
        """Midea AC Climate fan mode."""
        fan_speed = cast("int", self._device.get_attribute(ACAttributes.fan_speed))
        if fan_speed > FanSpeed.AUTO:
            current_mode = str(FAN_AUTO)
        elif fan_speed > FanSpeed.FULL_SPEED:
            current_mode = str(FAN_FULL_SPEED)
        elif fan_speed > FanSpeed.HIGH:
            current_mode = str(FAN_HIGH)
        elif fan_speed > FanSpeed.MEDIUM:
            current_mode = str(FAN_MEDIUM)
        elif fan_speed > FanSpeed.LOW:
            current_mode = str(FAN_LOW)
        else:
            current_mode = str(FAN_SILENT)

        valid_modes = self.fan_modes
        if valid_modes and current_mode not in valid_modes:
            return str(FAN_AUTO) if str(FAN_AUTO) in valid_modes else valid_modes[0]
        return current_mode

    @property
    def fan_modes(self) -> list[str] | None:
        """fan_modes: customize > B5 capabilities > default full set.

        Read dynamically so capabilities decoded after the first refresh are
        reflected (they are not yet available when the entity is created).

        The B5 ``b5_wind_speed`` byte is a single capability profile (1-7), not
        a bitmask: value 1 (``fan_custom``) means the fan is stepless/inverter
        and accepts every speed, so all discrete modes are valid. Mapping
        ``fan_custom`` to ``full`` alone collapsed the list to ``["full"]`` on
        such units (issue #904); short-circuit to the full set instead.
        """
        if self._customize_fan_modes is not None:
            return self._customize_fan_modes
        caps = getattr(self._device, "capabilities", {})
        if not isinstance(caps, dict) or not caps:
            return list(self._fan_speeds.keys())
        if "fan_speeds" not in caps:
            return list(self._fan_speeds.keys())
        fan_speeds_list = caps["fan_speeds"]
        if not isinstance(fan_speeds_list, list):
            return []
        # stepless/inverter fan: expose every discrete speed, not just "full"
        if "custom" in fan_speeds_list:
            return list(self._fan_speeds.keys())
        cap_by_fan = {
            FAN_SILENT: "silent",
            FAN_LOW: "low",
            FAN_MEDIUM: "medium",
            FAN_HIGH: "high",
            FAN_FULL_SPEED: "custom",
            FAN_AUTO: "auto",
        }
        return [
            name for name in self._fan_speeds if cap_by_fan.get(name) in fan_speeds_list
        ]

    @property
    def target_temperature_step(self) -> float:
        """Midea AC Climate target temperature step."""
        if self._uses_lua_fahrenheit:
            return float(PRECISION_WHOLE)
        temperature_step = self._device.temperature_step
        if (
            isinstance(temperature_step, bool)
            or not isinstance(temperature_step, (int, float))
            or not isfinite(temperature_step)
            or temperature_step <= 0
        ):
            return float(PRECISION_HALVES)
        return float(temperature_step)

    @property
    def swing_mode(self) -> str:
        """Midea AC Climate swing mode, normalized to the reported capabilities."""
        swing_mode = (
            1 if self._device.get_attribute(ACAttributes.swing_vertical) else 0
        ) + (2 if self._device.get_attribute(ACAttributes.swing_horizontal) else 0)
        reported_mode = self._attr_swing_modes[swing_mode]
        # Firmware can retain/report a louver bit that B5 says this model does
        # not support. Never expose a state outside the entity's own options.
        return reported_mode if reported_mode in self.swing_modes else SWING_OFF

    @property
    def current_humidity(self) -> float | None:
        """Current indoor humidity, or None if unavailable."""
        # fix error humidity, disable indoor_humidity in web UI
        # https://github.com/wuwentao/midea_ac_lan/pull/641
        if not self._indoor_humidity_enabled:
            return None
        raw = self._device.get_attribute("indoor_humidity")
        if isinstance(raw, (int, float)) and raw not in {0, 0xFF}:
            return float(raw)
        # indoor_humidity is 0 or 255, return None
        # https://github.com/wuwentao/midea_ac_lan/pull/614
        return None

    @property
    def outdoor_temperature(self) -> float:
        """Midea AC Climate outdoor temperature."""
        return cast(
            "float",
            self._device.get_attribute(ACAttributes.outdoor_temperature),
        )

    @property
    def min_temp(self) -> float:
        """Midea AC Climate min temperature (from device capability)."""
        value = self._device.get_attribute(ACAttributes.min_temperature)
        if not isinstance(value, (int, float)):
            value = TEMPERATURE_MIN
        return self._target_celsius_to_native(value)

    @property
    def max_temp(self) -> float:
        """Midea AC Climate max temperature (from device capability)."""
        value = self._device.get_attribute(ACAttributes.max_temperature)
        if not isinstance(value, (int, float)):
            value = TEMPERATURE_MAX
        return self._target_celsius_to_native(value)

    def set_fan_mode(self, fan_mode: str) -> None:
        """Midea AC Climate set fan mode."""
        if fan_mode not in (self.fan_modes or []):
            _LOGGER.debug("Ignoring unsupported fan mode: %s", fan_mode)
            return
        fan_speed = self._fan_speeds.get(fan_mode)
        if fan_speed is not None:
            self._device.set_attribute(attr=ACAttributes.fan_speed, value=fan_speed)

    def set_swing_mode(self, swing_mode: str) -> None:
        """Midea AC Climate set swing mode."""
        if swing_mode not in self.swing_modes:
            _LOGGER.debug("Ignoring unsupported swing mode: %s", swing_mode)
            return
        swing = self._attr_swing_modes.index(swing_mode)
        swing_vertical = swing & 1 > 0
        swing_horizontal = swing & 2 > 0
        self._device.set_swing(
            swing_vertical=swing_vertical,
            swing_horizontal=swing_horizontal,
        )


class MideaCCClimate(MideaClimate):
    """Midea CC Climate Entries Base Class."""

    _device: MideaCCDevice

    def __init__(self, device: MideaCCDevice, entity_key: str) -> None:
        """Midea CC Climate entity init."""
        super().__init__(device, entity_key)
        self._attr_hvac_modes = [
            HVACMode.OFF,
            HVACMode.FAN_ONLY,
            HVACMode.DRY,
            HVACMode.HEAT,
            HVACMode.COOL,
            HVACMode.AUTO,
        ]
        self._attr_swing_modes = [SWING_OFF, SWING_ON]
        self._attr_preset_modes = [PRESET_NONE, PRESET_SLEEP, PRESET_ECO]

    @property
    def fan_modes(self) -> list[str] | None:
        """Midea CC Climate fan modes."""
        return cast("list", self._device.fan_modes)

    @property
    def fan_mode(self) -> str:
        """Midea CC Climate fan mode."""
        return cast("str", self._device.get_attribute(CCAttributes.fan_speed))

    @property
    def target_temperature_step(self) -> float:
        """Midea CC Climate target temperature step."""
        return cast(
            "float",
            self._device.get_attribute(CCAttributes.temperature_precision),
        )

    @property
    def swing_mode(self) -> str:
        """Midea CC Climate swing mode."""
        return str(
            SWING_ON if self._device.get_attribute(CCAttributes.swing) else SWING_OFF,
        )

    def set_fan_mode(self, fan_mode: str) -> None:
        """Midea CC Climate set fan mode."""
        self._device.set_attribute(attr=CCAttributes.fan_speed, value=fan_mode)

    def set_swing_mode(self, swing_mode: str) -> None:
        """Midea CC Climate set swing mode."""
        self._device.set_attribute(
            attr=CCAttributes.swing,
            value=swing_mode == SWING_ON,
        )


class MideaCFClimate(MideaClimate):
    """Midea CF Climate Entries."""

    _device: MideaCFDevice

    _attr_target_temperature_step: float | None = PRECISION_WHOLE

    def __init__(self, device: MideaCFDevice, entity_key: str) -> None:
        """Midea CF Climate entity init."""
        super().__init__(device, entity_key)
        self._attr_hvac_modes = [
            HVACMode.OFF,
            HVACMode.AUTO,
            HVACMode.COOL,
            HVACMode.HEAT,
        ]

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea CF Climate supported features."""
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def min_temp(self) -> float:
        """Midea CF Climate min temperature."""
        return cast("float", self._device.get_attribute(CFAttributes.min_temperature))

    @property
    def max_temp(self) -> float:
        """Midea CF Climate max temperature."""
        return cast("float", self._device.get_attribute(CFAttributes.max_temperature))

    @property
    def native_target_temperature_low(self) -> float:
        """Midea CF Climate target temperature."""
        return cast("float", self._device.get_attribute(CFAttributes.min_temperature))

    @property
    def native_target_temperature_high(self) -> float:
        """Midea CF Climate target temperature high."""
        return cast("float", self._device.get_attribute(CFAttributes.max_temperature))

    @property
    def native_current_temperature(self) -> float:
        """Midea CF Climate current temperature."""
        return cast(
            "float",
            self._device.get_attribute(CFAttributes.current_temperature),
        )


class MideaC3Climate(MideaClimate):
    """Midea C3 Climate Entries."""

    _device: MideaC3Device

    _powers: ClassVar[list[C3Attributes]] = [
        C3Attributes.zone1_power,
        C3Attributes.zone2_power,
    ]

    def __init__(self, device: MideaC3Device, entity_key: str, zone: int) -> None:
        """Midea C3 Climate entity init."""
        super().__init__(device, entity_key)
        self._zone = zone
        self._attr_hvac_modes = [
            HVACMode.OFF,
            HVACMode.AUTO,
            HVACMode.COOL,
            HVACMode.HEAT,
        ]
        self._power_attr = MideaC3Climate._powers[zone]

    def _temperature(self, minimum: bool) -> list[str]:
        """Midea C3 Climate temperature.

        Returns
        -------
        List of temperatures

        """
        # fmt: off
        value = (C3Attributes.temperature_min
            if minimum
            else C3Attributes.temperature_max)
        # fmt: on
        return cast("list[str]", self._device.get_attribute(value))

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea C3 Climate supported features."""
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def target_temperature_step(self) -> float:
        """Midea C3 Climate target temperature step."""
        zone_temp_type = cast(
            "list[str]",
            self._device.get_attribute(C3Attributes.zone_temp_type),
        )
        return float(
            PRECISION_WHOLE if zone_temp_type[self._zone] else PRECISION_HALVES,
        )

    @property
    def min_temp(self) -> float:
        """Midea C3 Climate min temperature."""
        return cast(
            "float",
            self._temperature(True)[self._zone],
        )

    @property
    def max_temp(self) -> float:
        """Midea C3 Climate max temperature."""
        return cast(
            "float",
            self._temperature(False)[self._zone],
        )

    @property
    def native_target_temperature_low(self) -> float:
        """Midea C3 Climate target temperature low."""
        return cast(
            "float",
            self._temperature(True)[self._zone],
        )

    @property
    def native_target_temperature_high(self) -> float:
        """Midea C3 Climate target temperature high."""
        return cast(
            "float",
            self._temperature(False)[self._zone],
        )

    def turn_on(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea C3 Climate turn on."""
        self._device.set_attribute(attr=self._power_attr, value=True)

    def turn_off(self, **kwargs: Any) -> None:  # ruff:ignore[any-type, unused-method-argument]
        """Midea C3 Climate turn off."""
        self._device.set_attribute(attr=self._power_attr, value=False)

    @property
    def hvac_mode(self) -> HVACMode:
        """Midea C3 Climate hvac mode."""
        mode = self._device.get_attribute(C3Attributes.mode)
        if (
            self._device.get_attribute(self._power_attr)
            and isinstance(mode, int)
            and 0 <= mode < len(self.hvac_modes)
        ):
            return self.hvac_modes[mode]
        return HVACMode.OFF

    @property
    def native_target_temperature(self) -> float:
        """Midea C3 Climate target temperature."""
        target_temperature = cast(
            "list[str]",
            self._device.get_attribute(C3Attributes.target_temperature),
        )
        return cast(
            "float",
            target_temperature[self._zone],
        )

    @property
    def native_current_temperature(self) -> float | None:
        """Midea C3 Climate current temperature.

        Select the sensor from the configured zone temperature type, which is
        independent of whether the zone is currently powered. Water zones use
        T1 for zone 1 and the mixed-circuit outlet Tw2 for zone 2; room zones
        use the room sensor Ta. An unknown type returns None.
        """
        temp_types = self._device.get_attribute(C3Attributes.zone_temp_type)
        if not isinstance(temp_types, list) or len(temp_types) <= self._zone:
            return None
        water = temp_types[self._zone]
        if water is None:
            return None
        if water:
            attribute = (C3Attributes.temp_t1, C3Attributes.temp_tw2)[self._zone]
        else:
            attribute = C3Attributes.temp_ta
        value = self._device.get_attribute(attribute)
        return None if value is None else float(cast("float", value))

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Midea C3 Climate set temperature."""
        if ATTR_TEMPERATURE not in kwargs:
            return
        temperature = float(int((float(kwargs[ATTR_TEMPERATURE]) * 2) + 0.5)) / 2
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            try:
                mode = self.hvac_modes.index(hvac_mode.lower()) if hvac_mode else None
                self._device.set_target_temperature(
                    target_temperature=temperature,
                    mode=mode,
                    zone=self._zone,
                )
            except ValueError:
                _LOGGER.exception("Error setting temperature with: %s", kwargs)

    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Midea C3 Climate set hvac mode."""
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self._device.set_mode(self._zone, self.hvac_modes.index(hvac_mode))


class MideaC1Climate(MideaClimate):
    """Midea C1 electric wall-hung boiler (space heating as climate)."""

    _device: MideaC1Device

    _attr_max_temp: float = 60
    _attr_min_temp: float = 30
    _attr_native_target_temperature_high: float | None = 60
    _attr_native_target_temperature_low: float | None = 30
    _attr_target_temperature_step: float | None = PRECISION_WHOLE

    def __init__(self, device: MideaC1Device, entity_key: str) -> None:
        """Midea C1 climate entity init."""
        super().__init__(device, entity_key)
        self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
        self._attr_preset_modes: list[str] = self._device.heating_modes

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea C1 climate supported features."""
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
        )
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def hvac_mode(self) -> HVACMode:
        """Midea C1 climate hvac mode."""
        return (
            HVACMode.HEAT
            if self._device.get_attribute(C1Attributes.power)
            else HVACMode.OFF
        )

    @property
    def preset_mode(self) -> str:
        """Midea C1 climate preset mode (comfort / activity / sleep)."""
        mode = cast("str", self._device.get_attribute(C1Attributes.heating_mode))
        if mode == "unknown" and self._attr_preset_modes:
            return self._attr_preset_modes[0]
        return mode

    @property
    def native_current_temperature(self) -> float | None:
        """Midea C1 climate current temperature."""
        raw = self._device.get_attribute(C1Attributes.current_temperature)
        if isinstance(raw, int | float):
            return float(raw)
        return None

    @property
    def native_target_temperature(self) -> float:
        """Midea C1 climate heating target setpoint."""
        raw = self._device.get_attribute(C1Attributes.heating_target_temperature)
        if isinstance(raw, int | float):
            return float(raw)
        return float(self.min_temp)

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Midea C1 climate set heating target temperature."""
        if ATTR_TEMPERATURE not in kwargs:
            return
        temperature = float(round(float(kwargs[ATTR_TEMPERATURE])))
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
            return
        # Writing heating_target_temperature only sends MessageSetHeating, not a
        # power-on command. When the service call carries an explicit non-OFF
        # mode, turn the boiler on first so a combined change on an off device
        # actually starts heating instead of silently staying off.
        if hvac_mode is not None:
            self.turn_on()
        self._device.set_attribute(
            attr=C1Attributes.heating_target_temperature,
            value=temperature,
        )

    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Midea C1 climate set hvac mode."""
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self.turn_on()

    def set_preset_mode(self, preset_mode: str) -> None:
        """Midea C1 climate set heating schedule mode.

        Send the requested preset's own stored setpoint together with the mode
        change. The device library's plain ``heating_mode`` setter re-applies
        the cached general ``heating_target_temperature`` under the new mode, so
        switching presets would otherwise carry over the previous mode's target
        instead of that preset's per-mode setpoint. Fall back to the plain mode
        change when the per-mode setpoint has not been reported yet.
        """
        # Lua mode codes: user=1, activity=2, sleep=3 (see midealan c1.message).
        per_mode = {
            "user": (1, C1Attributes.user_mode_target_temperature),
            "activity": (2, C1Attributes.activity_mode_target_temperature),
            "sleep": (3, C1Attributes.sleep_mode_target_temperature),
        }.get(preset_mode)
        if per_mode is not None:
            mode_code, per_mode_attr = per_mode
            raw = self._device.get_attribute(per_mode_attr)
            if isinstance(raw, int | float):
                self._device.set_heating_target_temperature(
                    float(raw),
                    heating_mode=mode_code,
                )
                return
        self._device.set_attribute(
            attr=C1Attributes.heating_mode,
            value=preset_mode,
        )


class MideaFBClimate(MideaClimate):
    """Midea FB Climate Entries."""

    _device: MideaFBDevice

    _attr_max_temp: float = 35
    _attr_min_temp: float = 5
    _attr_native_target_temperature_high: float | None = 35
    _attr_native_target_temperature_low: float | None = 5
    _attr_target_temperature_step: float | None = PRECISION_WHOLE

    def __init__(self, device: MideaFBDevice, entity_key: str) -> None:
        """Midea FB Climate entity init."""
        super().__init__(device, entity_key)
        self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
        self._attr_preset_modes: list[str] = self._device.modes

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Midea FB Climate supported features."""
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
        )
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 2):
            features |= ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TURN_ON
        return features

    @property
    def preset_mode(self) -> str:
        """Midea FB Climate preset mode."""
        return cast("str", self._device.get_attribute(attr=FBAttributes.mode))

    @property
    def hvac_mode(self) -> HVACMode:
        """Midea FB Climate hvac mode."""
        return (
            HVACMode.HEAT
            if self._device.get_attribute(attr=FBAttributes.power)
            else HVACMode.OFF
        )

    @property
    def native_current_temperature(self) -> float:
        """Midea FB Climate current temperature."""
        return cast(
            "float",
            self._device.get_attribute(FBAttributes.current_temperature),
        )

    def set_temperature(self, **kwargs: Any) -> None:  # ruff:ignore[any-type]
        """Midea FB Climate set temperature."""
        if ATTR_TEMPERATURE not in kwargs:
            return
        temperature = float(int((float(kwargs[ATTR_TEMPERATURE]) * 2) + 0.5)) / 2
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self._device.set_target_temperature(
                target_temperature=temperature,
                mode=None,
            )

    def set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Midea FB Climate set hvac mode."""
        if hvac_mode == HVACMode.OFF:
            self.turn_off()
        else:
            self.turn_on()

    def set_preset_mode(self, preset_mode: str) -> None:
        """Midea FB Climate set preset mode."""
        self._device.set_attribute(attr=FBAttributes.mode, value=preset_mode)
