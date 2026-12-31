"""Sensor for Midea Lan."""

import asyncio
import logging
import math
import time
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, cast

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, CONF_SENSORS, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.typing import StateType
from midealan.device import MideaDevice
from midealan.devices.e1 import MideaE1Device
from midealan.devices.e3.cloud import E3DayReport

from .cloud import MideaCloudCoordinator, create_cloud_report_coordinator
from .const import CONF_REFRESH_INTERVAL, DEVICES, DOMAIN, supports_device
from .midea_devices import MIDEA_DEVICES
from .midea_entity import MideaEntity

if TYPE_CHECKING:
    from collections.abc import Callable

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors for device."""
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    device = hass.data[DOMAIN][DEVICES].get(device_id)
    extra_sensors = config_entry.options.get(CONF_SENSORS, [])
    sensors = []
    pending: set[str] = set()
    # Shared by all cloud usage sensors of the device; created lazily by the
    # first opted-in one and left None when no cloud account is stored.
    cloud_coordinator: (
        MideaCloudCoordinator[E3DayReport] | MideaCloudCoordinator[int] | None
    ) = None
    cloud_unconfigured = False
    for entity_key, config in cast(
        "dict",
        MIDEA_DEVICES[device.device_type]["entities"],
    ).items():
        if (
            config["type"] != Platform.SENSOR
            or not supports_device(device.model, device.subtype, config)
            or (not config.get("default") and entity_key not in extra_sensors)
        ):
            continue
        required_attribute = config.get("required_attribute")
        if (
            required_attribute is not None
            and required_attribute not in device.attributes
        ):
            if config.get("add_on_report"):
                pending.add(entity_key)
            continue
        if config.get("cloud_report") is not None:
            if cloud_coordinator is None and not cloud_unconfigured:
                cloud_coordinator = create_cloud_report_coordinator(
                    hass,
                    config_entry,
                    device_id,
                    device.name,
                    config["cloud_report"],
                )
                if cloud_coordinator is None:
                    cloud_unconfigured = True
                    _LOGGER.warning(
                        "Optional Midea cloud sensors are selected, but no usable "
                        "Midea cloud account is configured; skipping them",
                    )
            if cloud_coordinator is None:
                continue
            sensors.append(
                MideaCloudUsageSensor(device, entity_key, cloud_coordinator),
            )
        elif config.get("expire_transient_value"):
            refresh_interval = config_entry.options.get(CONF_REFRESH_INTERVAL, 30)
            sensors.append(
                MideaTransientSensor(
                    device,
                    entity_key,
                    max(30, 2 * refresh_interval),
                ),
            )
        elif config.get("estimate"):
            sensor = MideaEstimatedUsageSensor(device, entity_key)
            if not sensor.has_estimates:
                continue
            sensors.append(sensor)
        elif config.get("duration_from_minutes"):
            sensors.append(MideaMinuteDurationSensor(device, entity_key))
        elif config.get("state_from_flags"):
            sensors.append(MideaFlagStateSensor(device, entity_key))
        elif config.get("restore_last_value"):
            sensors.append(MideaLastValueSensor(device, entity_key))
        else:
            sensors.append(MideaSensor(device, entity_key))
    if cloud_coordinator is not None:
        if cloud_coordinator.prime_in_background:
            config_entry.async_create_background_task(
                hass,
                cloud_coordinator.async_refresh(),
                "midea_ac_lan first cloud report refresh",
            )
        else:
            await cloud_coordinator.async_refresh()
    async_add_entities(sensors)
    if pending:
        _watch_sensor_reports(device, config_entry, async_add_entities, pending)


def _watch_sensor_reports(
    device: MideaDevice,
    entry: ConfigEntry,
    add_entities: AddEntitiesCallback,
    pending: set[str],
) -> None:
    """Add each late-reported channel once, including reports during setup."""
    loop = asyncio.get_running_loop()

    @callback
    def add_reported() -> None:
        ready = pending.intersection(device.attributes)
        if ready:
            pending.difference_update(ready)
            add_entities([MideaSensor(device, key) for key in sorted(ready)])

    def on_report(status: dict[str, Any]) -> None:
        if not pending.isdisjoint(status):
            # Leave the device listener iteration before adding entities.
            loop.call_soon_threadsafe(add_reported)

    @callback
    def unload() -> None:
        pending.clear()
        device.unregister_update(on_report)

    device.register_update(on_report)
    entry.async_on_unload(unload)
    add_reported()


class MideaSensor(MideaEntity, SensorEntity):
    """Represent a Midea sensor."""

    def __init__(self, device: MideaDevice, entity_key: str) -> None:
        """Initialize Midea sensor."""
        super().__init__(device, entity_key)
        # Timer configuration: "down" for countdown, "up" for countup
        self._timer = self._config.get("timer")
        self._timer_base_value: int | None = None
        self._timer_last_update: float | None = None
        self._timer_listener = None

    @property
    def native_value(self) -> StateType:
        """Native value of the sensor."""
        value = self._device.get_attribute(self._entity_key)
        if value in self._config.get("missing_values", []):
            return None
        # If an options mapping exists, translate the raw value to its enum key.
        options = self._config.get("options")
        if options is not None and isinstance(value, int | str):
            # For an enum sensor an unmapped value is not a valid state, so
            # report it as unknown (None) instead of leaking the raw int.
            return cast("StateType", options.get(value))

        # Timer mode: calculate elapsed time
        if self._timer and isinstance(value, int):
            now = time.time()
            if self._timer_last_update is not None:
                elapsed = int(now - self._timer_last_update)
                if self._timer == "down":
                    # Countdown: value decreases by elapsed seconds
                    return cast("StateType", max(0, value - elapsed))
                if self._timer == "up":
                    # Countup: value increases by elapsed seconds
                    return cast("StateType", value + elapsed)
            return cast("StateType", value)

        return cast("StateType", value)

    @property
    def device_class(self) -> SensorDeviceClass:
        """Device class of the sensor."""
        return cast("SensorDeviceClass", self._config.get("device_class"))

    @property
    def state_class(self) -> SensorStateClass | None:
        """State class of the sensor."""
        return cast("SensorStateClass | None", self._config.get("state_class"))

    @property
    def options(self) -> list[str] | None:
        """List of possible states for an enum sensor."""
        if self.device_class != SensorDeviceClass.ENUM:
            return None
        options = self._config.get("options")
        return list(options.values()) if options else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Unit of measurement for the sensor."""
        return cast("str | None", self._config.get("unit"))

    @property
    def suggested_display_precision(self) -> int | None:
        """Suggested number of decimal digits for display."""
        return cast("int | None", self._config.get("suggested_display_precision"))

    @property
    def suggested_unit_of_measurement(self) -> str | None:
        """Preferred display unit for device-class conversion."""
        return cast("str | None", self._config.get("suggested_unit"))

    @property
    def capability_attributes(self) -> dict[str, Any] | None:
        """Capability attributes of the sensor."""
        if self.options is not None:
            return {"options": self.options}
        return {"state_class": self.state_class} if self.state_class else {}

    async def async_added_to_hass(self) -> None:
        """Subscribe to device updates and start timer tracking."""
        await super().async_added_to_hass()
        # Start timer tracking if configured
        if self._timer:
            value = self._device.get_attribute(self._entity_key)
            if isinstance(value, int):
                self._timer_base_value = value
                self._timer_last_update = time.time()
            # Register 1-second interval update
            self._timer_listener = async_track_time_interval(
                self.hass,
                self._async_timer_update,
                timedelta(seconds=1),
            )

    async def async_will_remove_from_hass(self) -> None:
        """Unsubscribe from device updates and stop timer tracking."""
        await super().async_will_remove_from_hass()
        if self._timer_listener:
            self._timer_listener()
            self._timer_listener = None

    @callback
    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Update entity state."""
        if self._timer and self._entity_key in status:
            value = self._device.get_attribute(self._entity_key)
            if isinstance(value, int):
                self._timer_base_value = value
                self._timer_last_update = time.time()
        super().update_state(status)

    @callback
    def _async_timer_update(self, _now: Any) -> None:  # ruff:ignore[any-type]
        """Update timer state every second."""
        self.schedule_update_ha_state()


class MideaTransientSensor(MideaSensor):
    """Expire transient diagnostic telemetry if full reports stop."""

    def __init__(self, device: MideaDevice, entity_key: str, timeout: int) -> None:
        """Hold only a fresh value from this subscription."""
        super().__init__(device, entity_key)
        self._timeout = timeout
        self._reported_value: StateType = None
        self._cancel_expiry: Callable[[], None] | None = None
        self._active = False

    @property
    def native_value(self) -> StateType:
        """Last value received within the freshness window."""
        options = self._config.get("options")
        if options is not None and isinstance(self._reported_value, int | str):
            return cast("StateType", options.get(self._reported_value))
        return self._reported_value

    async def async_will_remove_from_hass(self) -> None:
        """Cancel the pending expiry when the sensor is removed."""
        self._active = False
        self._cancel_value_expiry()
        await super().async_will_remove_from_hass()

    async def async_added_to_hass(self) -> None:
        """Subscribe before accepting updates from the device thread."""
        self._active = True
        await super().async_added_to_hass()

    def _cancel_value_expiry(self) -> None:
        if self._cancel_expiry is not None:
            self._cancel_expiry()
            self._cancel_expiry = None

    @callback
    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Dispatch device updates onto Home Assistant's event loop.

        Raises:
            RuntimeError: If dispatch fails while the event loop remains open.

        """
        if self.hass is None:
            return
        if self.hass.is_stopping or self.hass.loop.is_closed():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is self.hass.loop:
            self._async_update_state(status)
        else:
            try:
                self.hass.add_job(self._async_update_state, status)
            except RuntimeError:
                # The device thread can race with the loop closing on shutdown.
                if not self.hass.loop.is_closed():
                    raise

    @callback
    def _async_update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Refresh the deadline on every complete report."""
        if not self._active:
            return
        if status.get("available") is False or self._entity_key in status:
            self._cancel_value_expiry()
            self._reported_value = (
                None if status.get("available") is False else status[self._entity_key]
            )
            if self._reported_value is not None:
                self._cancel_expiry = async_call_later(
                    self.hass,
                    self._timeout,
                    self._async_expire_transient_value,
                )
        super().update_state(status)

    @callback
    def _async_expire_transient_value(self, _now: datetime) -> None:
        """Publish unknown when the value expires while connected."""
        self._cancel_expiry = None
        self._reported_value = None
        self.schedule_update_if_running()


class MideaCloudUsageSensor(MideaSensor):
    """Represent a statistic reported by the Midea cloud.

    The value does not come from the LAN device but from the cloud report
    coordinator, so availability follows the coordinator instead of the
    device connection.
    """

    def __init__(
        self,
        device: MideaDevice,
        entity_key: str,
        coordinator: MideaCloudCoordinator[E3DayReport] | MideaCloudCoordinator[int],
    ) -> None:
        """Initialize cloud usage sensor."""
        super().__init__(device, entity_key)
        self._coordinator = coordinator

    @property
    def native_value(self) -> StateType:
        """Newest value of the configured cloud report field."""
        report = self._coordinator.data
        if report is None or isinstance(report, int):
            return report
        return cast(
            "StateType",
            getattr(report, cast("str", self._config["cloud_report"])),
        )

    @property
    def available(self) -> bool:
        """Whether the last cloud report fetch succeeded."""
        return bool(
            self._coordinator.last_update_success
            and self._coordinator.data is not None,
        )

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Date the E3 cloud day report covers, when applicable."""
        report = self._coordinator.data
        return (
            {}
            if report is None or isinstance(report, int)
            else {
                "report_date": report.report_date.isoformat(),
            }
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to device and coordinator updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.async_add_listener(
                self._handle_coordinator_update,
            ),
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write the refreshed cloud report value."""
        self.schedule_update_if_running()


class MideaMinuteDurationSensor(MideaSensor):
    """Present a whole-minute appliance duration as hours and minutes."""

    _HOUR_PRECISION = 6

    @property
    def native_value(self) -> StateType:
        """Convert source minutes to hours for HA's duration formatter."""
        raw_value = self._device.get_attribute(self._entity_key)
        if raw_value is None:
            return None
        minutes = max(0, int(cast("int", raw_value)))
        if minutes == 0:
            return 0

        # HA's duration formatter decomposes decimal hours with floor(). Round
        # upward below the appliance's one-minute resolution so values such as
        # 61 minutes cannot render as 1 hour 0 minutes through float truncation.
        scale = 10**self._HOUR_PRECISION
        return math.ceil((minutes / 60) * scale) / scale

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        """Keep the exact appliance value available for automations."""
        raw_value = self._device.get_attribute(self._entity_key)
        return {
            "remaining_minutes": max(0, int(cast("int", raw_value or 0))),
        }


class MideaFlagStateSensor(MideaSensor):
    """Derive one state from boolean attributes in configured priority order.

    The required ``state_from_flags`` config maps each flag attribute to its
    state string. The sensor reports the first set flag, even if multiple
    flags are set, and is unknown (None) while none of them is.
    This derived state does not enforce mutual exclusion on the device.
    """

    @property
    def native_value(self) -> StateType:
        """State of the first flag that is currently set."""
        for attribute, state in self._flags_to_state().items():
            if self._device.get_attribute(attribute):
                return state
        return None

    @property
    def options(self) -> list[str] | None:
        """States the sensor can report."""
        if self.device_class != SensorDeviceClass.ENUM:
            return None
        return list(self._flags_to_state().values())

    @callback
    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Update the state when any of the mapped flags changes."""
        super().update_state(status)
        if self.hass and any(
            attribute in status for attribute in self._flags_to_state()
        ):
            self.schedule_update_if_running()

    def _flags_to_state(self) -> dict[str, str]:
        """Flag attribute to state mapping from the entity config.

        Returns
        -------
        State strings keyed by their flag attribute names.

        """
        return cast("dict[str, str]", self._config["state_from_flags"])


class MideaLastValueSensor(MideaSensor, RestoreSensor):
    """Retain a sporadically reported value across entity reloads."""

    def __init__(self, device: MideaDevice, entity_key: str) -> None:
        """Initialize a sensor whose source is not present in every report."""
        super().__init__(device, entity_key)
        self._restored_value: int | None = None

    @property
    def native_value(self) -> StateType:
        """Prefer the device value and otherwise use the last HA state."""
        value = super().native_value
        return self._restored_value if value is None else value

    async def async_added_to_hass(self) -> None:
        """Restore the last value only when the new device has none."""
        await super().async_added_to_hass()
        if super().native_value is not None:
            return
        if last_sensor_data := await self.async_get_last_sensor_data():
            try:
                self._restored_value = int(last_sensor_data.native_value)
            except (TypeError, ValueError):
                self._restored_value = None


class MideaEstimatedUsageSensor(MideaSensor, RestoreEntity):
    """Represent estimated dishwasher usage accumulated per run.

    The dishwasher does not report actual energy/water usage, so this sensor
    accumulates a fixed per-mode estimate (from the product manual) once each
    time a wash run *completes*. Completion is detected by the device
    ``progress`` attribute reaching ``"complete"``; a cancelled or errored run
    never reaches that state and is therefore not counted. The estimate table
    is keyed by mode code, so it doesn't depend on the library's mode names,
    and provided by ``midea-lan`` for the detected model.
    """

    # Values reported by midea-lan since 2026.9.2 (lowercase keys).
    _COMPLETE_PROGRESS = "complete"
    _RUNNING_STATUS = "running"

    def __init__(self, device: MideaDevice, entity_key: str) -> None:
        """Initialize estimated usage sensor."""
        super().__init__(device, entity_key)
        self._native_value: float = 0.0
        self._last_progress: str | None = None
        self._running_mode: str | None = None

    async def async_added_to_hass(self) -> None:
        """Register for device updates and restore the accumulated value."""
        await super().async_added_to_hass()
        if last_state := await self.async_get_last_state():
            try:
                self._native_value = float(last_state.state)
            except (TypeError, ValueError):
                self._native_value = 0.0
        self._last_progress = cast(
            "str | None",
            self._device.get_attribute("progress"),
        )
        if self._device.get_attribute("status") == self._RUNNING_STATUS:
            self._running_mode = cast("str | None", self._device.get_attribute("mode"))

    @property
    def native_value(self) -> StateType:
        """Accumulated estimated usage."""
        return round(self._native_value, 3)

    @property
    def has_estimates(self) -> bool:
        """Whether midea-lan provides estimates for this device model."""
        return bool(self._values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Estimate metadata for the sensor."""
        modes = self._modes()
        return {
            "estimate_source": "fixed_per_wash_mode",
            "known_modes": [modes.get(code, str(code)) for code in self._values()],
            "last_progress": self._last_progress,
            "running_mode": self._running_mode,
        }

    def _values(self) -> dict[int, float]:
        """Return this model's per-run estimate, keyed by mode code.

        Returns
        -------
        Estimate per mode code, empty if the model has no figures.

        """
        estimate = self._config["estimate"]
        return cast(
            "dict[int, float]",
            getattr(self._device, estimate["values_method"])(estimate["kind"]),
        )

    def _modes(self) -> dict[int, str]:
        """Return the dishwasher's mode names keyed by code.

        Returns
        -------
        Mode names keyed by mode code.

        """
        if isinstance(self._device, MideaE1Device):
            return self._device.supported_modes
        return {}

    def _mode_code(self, mode: str | None) -> int | None:
        """Return the code of a reported mode name.

        Returns
        -------
        The mode code, or None if the name is unknown.

        """
        modes = self._modes()
        return next((code for code, name in modes.items() if name == mode), None)

    def update_state(self, status: Any) -> None:  # ruff:ignore[any-type]
        """Accumulate the estimate once when a dishwasher run completes."""
        current_status = self._device.get_attribute("status")
        current_progress = cast(
            "str | None",
            self._device.get_attribute("progress"),
        )
        current_mode = cast("str | None", self._device.get_attribute("mode"))

        # Remember the mode selected while the machine is actually running so we
        # can still attribute usage after it stops reporting the mode on finish.
        if current_status == self._RUNNING_STATUS:
            self._running_mode = current_mode

        # Count once, on the edge into the "Complete" progress state. A cancel or
        # error transition never reaches "Complete", so it is not counted.
        if (
            current_progress == self._COMPLETE_PROGRESS
            and self._last_progress != self._COMPLETE_PROGRESS
        ):
            mode = self._running_mode or current_mode
            values = self._values()
            code = self._mode_code(mode)
            if code in values:
                self._native_value += values[code]
            self._running_mode = None

        self._last_progress = current_progress
        super().update_state(status)
        if self.hass and (
            "progress" in status or "status" in status or "mode" in status
        ):
            self.schedule_update_if_running()
