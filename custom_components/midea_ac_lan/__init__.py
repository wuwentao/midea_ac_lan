"""Init for Midea LAN.

integration load process:
1. component setup: `async_setup`
    1.1 use `hass.services.async_register` to register service
2. config entry setup: `async_setup_entry`
    2.1 forward the Config Entry to the platform `async_forward_entry_setups`
    2.2 register listener `update_listener`
3. unloading a config entry: `async_unload_entry`
"""

import asyncio
import logging
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import homeassistant.helpers.config_validation as cv
import homeassistant.helpers.device_registry as dr
import homeassistant.helpers.entity_registry as er
import voluptuous as vol
from homeassistant import exceptions as ha_exceptions
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_CUSTOMIZE,
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_SWITCHES,
    CONF_TOKEN,
    CONF_TYPE,
    EVENT_COMPONENT_LOADED,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.typing import ConfigType
from homeassistant.setup import ATTR_COMPONENT
from homeassistant.util.json import load_json
from midealan.device import DeviceType, MideaDevice, ProtocolVersion
from midealan.devices import device_selector
from midealan.devices.ac import DeviceAttributes as ACAttributes
from midealan.devices.ac.message import BB_DRY_MODES, BREEZE_MODE_CODES
from midealan.discover import discover

from .cloud import (
    CloudSendFactory,
    account_lock,
    build_cloud_sender,
    finish_account_write,
    lift_account_credentials,
    load_account_credentials,
    track_cloud_consumer,
)
from .const import (
    ALL_PLATFORM,
    CLOUD_CONSUMERS,
    CLOUD_CREDENTIALS,
    CONF_ACCOUNT,
    CONF_CLOUD_CONTROL,
    CONF_CLOUD_NAME,
    CONF_KEY,
    CONF_MAC,
    CONF_MANUFACTURER_CODE,
    CONF_MODEL,
    CONF_REFRESH_INTERVAL,
    CONF_SERVER,
    CONF_SN,
    CONF_SN8,
    CONF_SUBTYPE,
    CONF_TLS,
    DEVICES,
    DOMAIN,
    EXTRA_SWITCH,
    PENDING_MODE_LOCK,
    SETUP_COMPLETE,
    STORAGE_PATH,
    clear_pending_mode_command,
    confirms_pending_mode_report,
    normalize_manufacturer_code,
    normalize_mode_value,
    pending_mode_baseline,
    pending_mode_command,
    pending_mode_generation,
    set_guarded_mode_attribute,
    supports_device,
)
from .midea_devices import MIDEA_DEVICES
from .tls_storage import cert_bundle_from_storage

if TYPE_CHECKING:
    from midealan.tls import CertBundle

_LOGGER = logging.getLogger(__name__)

_ATTRIBUTE_ALIASES: dict[int, dict[str, str]] = {
    DeviceType.E7: {"function_no": "function_num"},
    DeviceType.EB: {"function_no": "function_num"},
}


async def _close_device(device: MideaDevice) -> None:
    """Close a Midea device connection without failing unload/setup cleanup."""
    try:
        await device.close()
    except (OSError, ConnectionError, AttributeError) as e:
        _LOGGER.warning("Failed to close Midea socket cleanly: %s", e)


def _device_store(hass: HomeAssistant) -> dict[int, MideaDevice]:
    """Return the integration's loaded device map.

    Returns
    -------
    Device id to Midea device mapping.

    """
    return cast(
        "dict[int, MideaDevice]",
        hass.data.setdefault(DOMAIN, {}).setdefault(DEVICES, {}),
    )


def _subscribe_pending_mode_updates(device: MideaDevice) -> Callable[[], None] | None:
    """Track mode reports independently of the optional switch entities.

    Returns
    -------
    An unsubscribe callback, or None if the device has no guarded modes.

    """
    entities = cast("dict", MIDEA_DEVICES[device.device_type]["entities"])
    mode_attributes = {
        config.get("state_attribute", key)
        for key, config in entities.items()
        if config.get("off_only_when_active")
    }
    if not mode_attributes:
        return None

    def clear_on_update(status: dict[str, Any]) -> None:
        """Clear only when a report confirms the latest requested mode."""
        with PENDING_MODE_LOCK:
            pending = pending_mode_command(device)
            if pending is None:
                return
            generation = pending_mode_generation(device)
            attribute, _expected = pending
            if attribute not in mode_attributes:
                return
            if (
                attribute in status
                and normalize_mode_value(status[attribute])
                == pending_mode_baseline(device)
                and any(
                    mode != attribute
                    and mode in status
                    and normalize_mode_value(status[mode]) is True
                    for mode in mode_attributes
                )
            ):
                clear_pending_mode_command(device)
                return
            if attribute not in status:
                return
            reported = normalize_mode_value(status[attribute])
            if confirms_pending_mode_report(device, attribute, reported) and (
                pending_mode_command(device) == pending
                and pending_mode_generation(device) == generation
            ):
                clear_pending_mode_command(device)

    def unsubscribe() -> None:
        """Detach the report callback and discard unconfirmed state."""
        device.unregister_update(clear_on_update)
        with PENDING_MODE_LOCK:
            clear_pending_mode_command(device)

    device.register_update(clear_on_update)
    return unsubscribe


def _remove_unsupported_entities(
    hass: HomeAssistant,
    device: MideaDevice,
) -> None:
    """Remove stale entities that do not apply to this model and subtype."""
    registry = er.async_get(hass)
    entities = cast(
        "dict[str, dict[str, Any]]",
        MIDEA_DEVICES[device.device_type]["entities"],
    )
    for entity_key, config in entities.items():
        if supports_device(
            device.model,
            device.subtype,
            config,
            device.manufacturer_code,
        ):
            continue
        unique_id = f"{DOMAIN}.{device.device_id}_{entity_key}"
        entity_domain = cast("str", config["type"].value)
        entity_id = registry.async_get_entity_id(
            entity_domain,
            DOMAIN,
            unique_id,
        )
        if entity_id is None:
            legacy_entity_id = f"{entity_domain}.{device.device_id}_{entity_key}"
            if registry.async_get(legacy_entity_id) is not None:
                entity_id = legacy_entity_id
        if entity_id is not None:
            registry.async_remove(entity_id)


async def update_listener(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """Option flow signal update.

    Registered in `async_setup_entry` via
    `config_entry.async_on_unload(config_entry.add_update_listener(...))`, so it
    is attached when the entry loads and detached at unload. Reload the entry so
    the changed options (customize JSON, IP override, refresh interval, and the
    extra sensor/switch selection) are re-applied through the normal setup path.

    Reloading avoids the previous fire-and-forget re-setup, which awaited the
    platform unload but then re-forwarded setup via an untracked
    `async_create_task` — swallowing any setup error and racing the customize/
    ip/refresh application that followed.
    """
    await hass.config_entries.async_reload(config_entry.entry_id)


def _require_available(device: MideaDevice) -> None:
    """Apply the entity availability gate to direct service calls.

    Raises
    ------
    HomeAssistantError
        If the current transport is unavailable.

    """
    if not device.available:
        raise ha_exceptions.HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="device_unavailable",
        )


async def async_setup(  # ruff: ignore[complex-structure, too-many-statements]
    hass: HomeAssistant,
    _config: ConfigType,
) -> bool:
    """Set up midea_lan component when load this integration.

    Returns
    -------
    True if entry is configured.

    """
    # An entry can already report LOADED while HA still checks the result
    # of the initial setup. Defer account-driven reloads until both finish.
    ready = asyncio.Event()
    hass.data.setdefault(DOMAIN, {})[SETUP_COMPLETE] = ready

    @callback
    def component_loaded(event: Event) -> None:
        if event.data[ATTR_COMPONENT] != DOMAIN:
            return
        unsubscribe()
        ready.set()

    unsubscribe = hass.bus.async_listen(EVENT_COMPONENT_LOADED, component_loaded)
    attributes = []
    # Keep laundry option keys like "off", "0" and "1" out of cv.boolean.
    string_attributes = {
        "top_compartment_program",
        "bottom_compartment_program",
        "top_compartment_power",
        "bottom_compartment_power",
    }
    for device_entities in MIDEA_DEVICES.values():
        for attribute_name, attribute in cast(
            "dict",
            device_entities["entities"],
        ).items():
            attribute_key = (
                attribute_name
                if isinstance(attribute_name, str)
                else attribute_name.value
            )
            if attribute.get("options_method") == "get_parameter_options":
                string_attributes.add(attribute_key)
            if (
                attribute.get("type") in EXTRA_SWITCH
                and attribute_key not in attributes
            ):
                attributes.append(attribute_key)
    for aliases in _ATTRIBUTE_ALIASES.values():
        for legacy_attribute in aliases:
            if legacy_attribute not in attributes:
                attributes.append(legacy_attribute)

    set_attribute_base_schema = vol.Schema(
        {
            vol.Required("device_id"): vol.Coerce(int),
            vol.Required("attribute"): vol.In(attributes),
            vol.Required("value"): object,
        },
    )

    def validate_set_attribute_data(data: dict[str, Any]) -> dict[str, Any]:
        validated = set_attribute_base_schema(data)
        raw_value = validated["value"]
        if validated["attribute"] == ACAttributes.breeze_mode:
            # Preserve the literal "off" option before cv.boolean runs.
            validated["value"] = vol.In(BREEZE_MODE_CODES)(raw_value)
        elif validated["attribute"] in {
            ACAttributes.cool_hot_sense,
            ACAttributes.nobody_energy_save,
            ACAttributes.wind_straight,
            ACAttributes.wind_avoid,
        }:
            # BB switch writes require a real bool, including for service 0/1.
            validated["value"] = vol.Any(
                vol.All(vol.In((0, 1)), vol.Coerce(bool)),
                vol.All(str, cv.boolean),
            )(raw_value)
        elif validated["attribute"] == "dry_mode":
            # Numeric values would select unrelated HVAC modes via mode.
            validated["value"] = vol.In(tuple(BB_DRY_MODES.values()))(raw_value)
        elif validated["attribute"] in string_attributes:
            if isinstance(raw_value, bool):
                raise vol.Invalid("Select values must be strings or integers")
            validated["value"] = vol.Any(str, int)(raw_value)
        else:
            validated["value"] = vol.Any(int, cv.boolean, str)(raw_value)
        return cast("dict[str, Any]", validated)

    async def service_set_attribute(service: Any) -> None:  # ruff:ignore[any-type]
        """Set an attribute after the device reports support.

        Raises
        ------
        ServiceValidationError
            If the air conditioner has not reported the requested mode.

        """
        device_id: int = service.data["device_id"]
        requested_attr = service.data["attribute"]
        value = service.data["value"]
        dev: MideaDevice = hass.data[DOMAIN][DEVICES].get(device_id)
        if dev:
            _require_available(dev)
            attr = _ATTRIBUTE_ALIASES.get(dev.device_type, {}).get(
                requested_attr,
                requested_attr,
            )
            if attr == "fan_speed" and value == "auto":
                value = 102
            item = None
            if dev_ := MIDEA_DEVICES.get(dev.device_type):
                item = cast("dict", dev_["entities"]).get(attr)
            if (
                item is not None
                and not item.get("removed")
                and not supports_device(
                    dev.model,
                    dev.subtype,
                    item,
                    dev.manufacturer_code,
                )
            ):
                _LOGGER.error(
                    "Appliance [%s] does not support attribute %s",
                    device_id,
                    requested_attr,
                )
                return
            required_capability = item.get("required_capability") if item else None
            if required_capability:
                capabilities = getattr(dev, "capabilities", {})
                capabilities_reported = getattr(
                    dev,
                    "capabilities_reported",
                    False,
                )
                if (
                    isinstance(capabilities, Mapping)
                    and required_capability in capabilities
                ):
                    capability_available = bool(capabilities[required_capability])
                else:
                    # Preserve legacy devices that do not report B5. An explicit
                    # customize override remains authoritative even before B5.
                    capability_available = not capabilities_reported
                if not capability_available:
                    _LOGGER.error(
                        "Appliance [%s] has not reported capability %s "
                        "for attribute %s",
                        device_id,
                        required_capability,
                        requested_attr,
                    )
                    return
            required_any_capability = (
                item.get("required_any_capability") if item else None
            )
            if required_any_capability:
                capabilities = getattr(dev, "capabilities", {})
                capabilities_reported = getattr(
                    dev,
                    "capabilities_reported",
                    False,
                )
                reported = (
                    [
                        key
                        for key in required_any_capability
                        if isinstance(capabilities, Mapping) and key in capabilities
                    ]
                )
                capability_available = (
                    any(bool(capabilities[key]) for key in reported)
                    if reported
                    else not capabilities_reported
                )
                if not capability_available:
                    _LOGGER.error(
                        "Appliance [%s] has none of the required capabilities %s "
                        "for attribute %s",
                        device_id,
                        required_any_capability,
                        requested_attr,
                    )
                    return
            required_swing_mode = (
                item.get("required_swing_mode") if item else None
            )
            if required_swing_mode is not None:
                capabilities = getattr(dev, "capabilities", {})
                reported_modes = (
                    capabilities.get("swing_modes")
                    if isinstance(capabilities, Mapping)
                    else None
                )
                swing_available = (
                    required_swing_mode in reported_modes
                    if isinstance(reported_modes, list)
                    else not getattr(dev, "capabilities_reported", False)
                )
                if not swing_available:
                    _LOGGER.error(
                        "Appliance [%s] does not report %s swing support for %s",
                        device_id,
                        required_swing_mode,
                        requested_attr,
                    )
                    return
            required_device_property = (
                item.get("required_device_property") if item else None
            )
            if (
                required_device_property is not None
                and not bool(getattr(dev, required_device_property, True))
            ):
                _LOGGER.error(
                    "Appliance [%s] does not report support for %s",
                    device_id,
                    requested_attr,
                )
                return
            required_value_attributes = (
                (
                    item.get("available_value_attribute"),
                    item.get("required_attribute"),
                )
                if item
                else ()
            )
            for required_value_attribute in required_value_attributes:
                if (
                    required_value_attribute is not None
                    and dev.get_attribute(required_value_attribute) is None
                ):
                    _LOGGER.error(
                        "Appliance [%s] has not reported attribute %s for %s",
                        device_id,
                        required_value_attribute,
                        requested_attr,
                    )
                    return
            if item is not None and item.get("type") == Platform.SELECT:
                options: Any = item.get("options")
                options_dict_name = item.get("options_dict")
                options_method = item.get("options_method")
                if options_method:
                    options = getattr(dev, options_method)(attr)
                elif options_dict_name:
                    options = getattr(dev, options_dict_name, None)
                elif isinstance(options, str):
                    options = getattr(dev, options, None)
                if options is not None:
                    allowed_values = (
                        options.keys() if isinstance(options, Mapping) else options
                    )
                    if value not in allowed_values and str(value) not in {
                        str(option) for option in allowed_values
                    }:
                        _LOGGER.error(
                            "Appliance [%s] does not support option %s for %s",
                            device_id,
                            value,
                            requested_attr,
                        )
                        return
            if item is not None and item.get("type") in EXTRA_SWITCH:
                if (
                    attr == ACAttributes.breeze_mode
                    and dev.get_attribute(ACAttributes.breeze_mode) is None
                ):
                    msg = "This air conditioner has not reported a Breeze Mode"
                    raise ha_exceptions.ServiceValidationError(msg)
                if attr == "dry_mode" and value not in getattr(dev, "dry_modes", ()):
                    msg = "This air conditioner has not reported the requested Dry Mode"
                    raise ha_exceptions.ServiceValidationError(msg)
                if item.get("off_only_when_active"):
                    await hass.async_add_executor_job(
                        set_guarded_mode_attribute,
                        dev,
                        item.get("attribute", attr),
                        item.get("state_attribute", attr),
                        value,
                        item,
                    )
                elif dev.device_type == DeviceType.CA:
                    await dev.async_set_attribute(
                        attr=item.get("attribute", attr),
                        value=value,
                    )
                else:
                    dev.set_attribute(attr=item.get("attribute", attr), value=value)
            elif (
                dev.device_type == DeviceType.AC
                and attr == "fan_speed"
                and value in range(103)
            ):
                dev.set_attribute(attr=attr, value=value)
            else:
                _LOGGER.error(
                    "Appliance [%s] has no attribute %s or value is invalid",
                    device_id,
                    requested_attr,
                )

    def service_send_command(service: Any) -> None:  # ruff:ignore[any-type]
        """Send command to service func."""
        device_id = service.data.get("device_id")
        cmd_type = service.data.get("cmd_type")
        cmd_body = service.data.get("cmd_body")
        try:
            cmd_body = bytearray.fromhex(cmd_body)
        except ValueError:
            _LOGGER.exception(
                "Appliance [%s] invalid cmd_body, a hexadecimal string required",
                device_id,
            )
            return
        dev = hass.data[DOMAIN][DEVICES].get(device_id)
        if dev:
            _require_available(dev)
            dev.send_command(cmd_type, cmd_body)

    # register service func calls:
    # `service_set_attribute`, service.yaml key: `set_attribute`
    hass.services.async_register(
        DOMAIN,
        "set_attribute",
        service_set_attribute,
        schema=vol.Schema(validate_set_attribute_data),
    )

    # register service func calls:
    # `service_send_command`, service.yaml key: `send_command`
    hass.services.async_register(
        DOMAIN,
        "send_command",
        service_send_command,
        schema=vol.Schema(
            {
                vol.Required("device_id"): vol.Coerce(int),
                vol.Required("cmd_type"): vol.In([2, 3]),
                vol.Required("cmd_body"): str,
            },
        ),
    )

    return True


def _load_tls_cert(hass: HomeAssistant, device_id: int) -> "CertBundle | None":
    """Load the provisioned certificate bundle for one TLS device.

    Returns
    -------
    The restored certificate bundle, or None for missing/corrupt storage.

    """
    record_file = Path(hass.config.path(STORAGE_PATH, f"{device_id}.json"))
    if not record_file.exists():
        return None
    stored = load_json(str(record_file), default={})
    if not isinstance(stored, Mapping):
        return None
    return cert_bundle_from_storage(stored)


async def _prepare_cloud_control(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_id: int,
) -> tuple[CloudSendFactory | None, bool]:
    """Cache the shared cloud credentials and build the dead-LAN cloud sender.

    Load the shared ``account.json`` credentials once per setup and cache them
    so the on-loop report coordinators can read them without blocking on file
    I/O. Legacy per-entry credentials are lifted into the shared store earlier,
    by the 2.3 -> 2.4 entry migration, so here the store is simply read.

    Returns
    -------
    tuple[CloudSendFactory | None, bool]
        The transparent-send factory and the cloud-only flag. A cloud-only
        device gets a factory and runs entirely over
        the cloud; every other device gets ``(None, False)`` and stays on its
        normal LAN path.

    """
    # A pending read must not restore an account that was replaced or removed.
    async with account_lock(hass):
        credentials = await hass.async_add_executor_job(load_account_credentials, hass)
        domain_data = hass.data[DOMAIN]
        cached = domain_data.get(CLOUD_CREDENTIALS)
        # Preserve a populated cache on an empty read. Explicit removal clears it.
        if credentials.get(CONF_ACCOUNT) or not (
            isinstance(cached, Mapping) and cached.get(CONF_ACCOUNT)
        ):
            domain_data[CLOUD_CREDENTIALS] = credentials
        factory = build_cloud_sender(hass, config_entry, device_id)
    domain_data.setdefault(CLOUD_CONSUMERS, set()).discard(config_entry.entry_id)
    if factory is not None:
        track_cloud_consumer(hass, config_entry)
        # Mark in the HA log that this device is driven entirely over the Midea
        # cloud (not the LAN). The library emits a matching "[cloud] cloud-only
        # run mode started" line once its supervisor runs; together they make
        # the run mode unmistakable in a debug log, since cloud control has a
        # very different latency and failure model than the LAN path.
        _LOGGER.debug(
            "[%s] cloud-only control mode enabled; driving device over the "
            "Midea cloud instead of the LAN",
            device_id,
        )
    return factory, factory is not None


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:  # ruff: ignore[too-many-locals, too-many-statements]
    """Set up platform for current integration.

    Returns
    -------
    True if entry is configured.

    Raises
    ------
    ConfigEntryNotReady
        If cloud-only credentials are unavailable.
    CancelledError
        If setup is cancelled (e.g. Home Assistant stops), after closing the device.

    """
    device_type = config_entry.data.get(CONF_TYPE)
    if device_type == CONF_ACCOUNT:
        return True
    if device_type == DeviceType.CA and not config_entry.data.get(CONF_CLOUD_CONTROL):
        await _async_prepare_manufacturer_code(hass, config_entry)
    name = config_entry.data.get(CONF_NAME)
    device_id: int = config_entry.data[CONF_DEVICE_ID]
    if name is None:
        name = f"{device_id}"
    if device_type is None:
        device_type = 0xAC
    token: str = config_entry.data.get(CONF_TOKEN) or ""
    key: str = config_entry.data.get(CONF_KEY) or ""
    ip_address = config_entry.options.get(CONF_IP_ADDRESS, None)
    if ip_address is None:
        ip_address = config_entry.data.get(CONF_IP_ADDRESS)
    refresh_interval = config_entry.options.get(CONF_REFRESH_INTERVAL)
    port: int = config_entry.data[CONF_PORT]
    model: str = config_entry.data[CONF_MODEL]
    subtype = config_entry.data.get(CONF_SUBTYPE, 0)
    protocol: ProtocolVersion = ProtocolVersion(config_entry.data[CONF_PROTOCOL])
    customize: str = config_entry.options.get(CONF_CUSTOMIZE, "")
    mac: str | None = config_entry.data.get(CONF_MAC)
    serial_number: str | None = config_entry.data.get(CONF_SN)
    # Cloud-derived identity fields (sn8/manufacturer_code/cloud_name) are read
    # inline at the device_selector call below to keep the local-variable count
    # within the lint limit.
    # TLS (udp_version >= 4) devices restore the certificate/private key that
    # was provisioned during config flow. This mirrors the official app's
    # CertDBBean storage and avoids retaining the user's cloud password.
    cert_bundle: CertBundle | None = None
    if config_entry.data.get(CONF_TLS):
        cert_bundle = await hass.async_add_executor_job(
            _load_tls_cert,
            hass,
            device_id,
        )
        if cert_bundle is None:
            _LOGGER.error(
                "Can't load the TLS certificate for device %s; re-add the "
                "device while logged in to the Midea cloud",
                device_id,
            )
            return False
    elif (
        protocol == ProtocolVersion.V3
        and not config_entry.data.get(CONF_CLOUD_CONTROL)
        and (key == "" or token == "")
    ):
        _LOGGER.error("For V3 devices, the key and the token is required")
        return False
    # An explicitly cloud-controlled device runs entirely over
    # the cloud transparent channel; otherwise this returns (None, False) and
    # the device stays on its normal LAN path.
    cloud_send_factory, cloud_only = await _prepare_cloud_control(
        hass,
        config_entry,
        device_id,
    )
    if config_entry.data.get(CONF_CLOUD_CONTROL) and not cloud_only:
        raise ConfigEntryNotReady(
            "Restore the original cloud account for cloud-only control",
        )
    # device_selector in `midealan/devices/__init__.py`
    device = await hass.async_add_import_executor_job(
        device_selector,
        name,
        device_id,
        device_type,
        ip_address,
        port,
        token,
        key,
        protocol,
        model,
        subtype,
        customize,
        mac,
        serial_number,
        config_entry.data.get(CONF_SN8),
        config_entry.data.get(CONF_MANUFACTURER_CODE),
        config_entry.data.get(CONF_CLOUD_NAME),
        cert_bundle,
        cloud_send_factory,
        cloud_only,
    )
    if device:
        if refresh_interval is not None:
            device.set_refresh_interval(refresh_interval)
        await device.open()
        _device_store(hass)[device_id] = device
        remove_mode_listener = _subscribe_pending_mode_updates(device)

        async def _async_close_on_stop(_event: Event) -> None:
            """Stop the device service task so it can't delay HA's exit."""
            # close() cancels the supervisor task and releases the stream on the
            # event loop it runs on, so await it directly.
            await _close_device(device)

        # Home Assistant does not unload config entries on shutdown, so without
        # this the device service task keeps running (e.g. sleeping up to
        # 600 s between reconnect attempts) and delays the process exit.
        # Registered before the platform forward so a stop during setup is covered.
        remove_stop_listener = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STOP,
            _async_close_on_stop,
        )
        try:
            _remove_unsupported_entities(hass, device)
            # Forward the setup of an entry to all platforms
            await hass.config_entries.async_forward_entry_setups(
                config_entry,
                ALL_PLATFORM,
            )
        except (Exception, asyncio.CancelledError):
            # On supported HA versions a forwarding failure or cancellation
            # bypasses `async_on_unload`, so detach the listener explicitly to
            # avoid leaking it (and the closed device) on the EventBus.
            remove_stop_listener()
            if remove_mode_listener is not None:
                remove_mode_listener()
            _device_store(hass).pop(device_id, None)
            await _close_device(device)
            raise
        # Keep the stop listener until the entry is unloaded or reloaded.
        config_entry.async_on_unload(remove_stop_listener)
        if remove_mode_listener is not None:
            config_entry.async_on_unload(remove_mode_listener)
        # Listener `update_listener` is
        # attached when the entry is loaded
        # and detached when it's unloaded
        config_entry.async_on_unload(config_entry.add_update_listener(update_listener))

        return True
    return False


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Clean up entities, unsubscribe event listener and close all connections.

    Returns
    -------
    True if entry is unloaded.

    """
    device_type = config_entry.data.get(CONF_TYPE)
    if device_type == CONF_ACCOUNT:
        return True
    # Unload the platforms first; only tear the device down if that succeeded,
    # and report the real result so a failed platform unload isn't masked.
    # bool() keeps mypy happy: async_unload_platforms is typed to return Any.
    unload_ok = bool(
        await hass.config_entries.async_unload_platforms(
            config_entry,
            ALL_PLATFORM,
        ),
    )
    if unload_ok:
        device_id = config_entry.data.get(CONF_DEVICE_ID)
        if device_id is not None:
            dm = _device_store(hass).pop(device_id, None)
            if dm is not None:
                await _close_device(dm)
    return unload_ok


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate old entry.

    Returns
    -------
    True if entry is migrated.

    """
    # 1 -> 2:  convert device identifiers from int to str
    if config_entry.version == 1:
        _LOGGER.debug("Migrating configuration from version 1")

        hass.config_entries.async_update_entry(config_entry, version=2)

        # Migrate device.
        await _async_migrate_device_identifiers(hass, config_entry)

        _LOGGER.debug("Migration to configuration version 2 successful")

    # 2.1 -> 2.2: backfill mac address and serial number for existing devices
    entry_version_2 = 2
    migration_minor_version = config_entry.minor_version
    if config_entry.version == entry_version_2 and config_entry.minor_version == 1:
        _LOGGER.debug("Migrating configuration from version 2.1")

        if await _async_backfill_mac_and_sn(hass, config_entry):
            hass.config_entries.async_update_entry(config_entry, minor_version=2)
            migration_minor_version = 2

            _LOGGER.debug("Migration to configuration version 2.2 successful")
        else:
            _LOGGER.debug(
                "Device %s did not respond to discovery;"
                " mac/serial number migration will be retried on next start",
                config_entry.data.get(CONF_DEVICE_ID),
            )
            # The attribute rename is independent and idempotent. Apply it now,
            # but retain 2.1 so identity discovery is retried next startup.
            _migrate_function_num(hass, config_entry, advance_version=False)
            # Lift cloud credentials too, independently of the deferred mac/sn
            # backfill, so they are never left orphaned in options; keep 2.1 so
            # the backfill is retried next start.
            await _migrate_cloud_credentials(
                hass,
                config_entry,
                advance_version=False,
            )
            return True

    # 2.2 -> 2.3: rename the E7/EB function number attribute without losing an
    # optional selection or orphaning its existing entity registry entry.
    entry_minor_version_2 = 2
    if (
        config_entry.version == entry_version_2
        and migration_minor_version == entry_minor_version_2
    ):
        _migrate_function_num(hass, config_entry, advance_version=True)
        migration_minor_version = 3

    # 2.3 -> 2.4: lift legacy per-entry cloud credentials into the shared
    # account.json store and drop them from the entry options, so the whole
    # install sources one Midea account from a single file.
    entry_minor_version_3 = 3
    if (
        config_entry.version == entry_version_2
        and migration_minor_version == entry_minor_version_3
    ):
        await _migrate_cloud_credentials(hass, config_entry, advance_version=True)

    return True


def _migrate_function_num(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    *,
    advance_version: bool,
) -> None:
    """Migrate the released E7/EB function_no selection and entity identity."""
    legacy_attribute = "function_no"
    current_attribute = "function_num"
    options = dict(config_entry.options)

    if config_entry.data.get(CONF_TYPE) in _ATTRIBUTE_ALIASES:
        selected_controls = options.get(CONF_SWITCHES)
        if (
            isinstance(selected_controls, list)
            and legacy_attribute in selected_controls
        ):
            options[CONF_SWITCHES] = [
                current_attribute if item == legacy_attribute else item
                for item in selected_controls
            ]

        device_id = config_entry.data.get(CONF_DEVICE_ID)
        if device_id is not None:
            registry = er.async_get(hass)
            legacy_unique_id = f"{DOMAIN}.{device_id}_{legacy_attribute}"
            entity_id = registry.async_get_entity_id(
                Platform.NUMBER,
                DOMAIN,
                legacy_unique_id,
            )
            if entity_id is None:
                legacy_entity_id = f"{Platform.NUMBER}.{device_id}_{legacy_attribute}"
                legacy_entry = registry.async_get(legacy_entity_id)
                if (
                    legacy_entry is not None
                    and legacy_entry.domain == Platform.NUMBER
                    and legacy_entry.platform == DOMAIN
                    and legacy_entry.config_entry_id == config_entry.entry_id
                    and legacy_entry.unique_id == legacy_unique_id
                ):
                    entity_id = legacy_entity_id
            if entity_id is not None:
                registry.async_update_entity(
                    entity_id,
                    new_unique_id=f"{DOMAIN}.{device_id}_{current_attribute}",
                )

    update: dict[str, Any] = {}
    if options != config_entry.options:
        update["options"] = options
    if advance_version:
        update["minor_version"] = 3
    if update:
        hass.config_entries.async_update_entry(config_entry, **update)


async def _migrate_cloud_credentials(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    *,
    advance_version: bool,
) -> None:
    """Lift legacy per-entry cloud credentials into the shared store.

    Pre-2.4 entries kept the Midea cloud account in ``config_entry.options``
    (written by the old E1/E3 options flow). Seed the shared ``account.json``
    from the first entry that carries both an account and a password -- the
    loader keeps the first non-empty record, so this is idempotent and
    collision-safe across the per-entry migrations Home Assistant runs at
    startup -- then drop the three credential keys from the entry options so the
    account lives in exactly one place.

    ``advance_version`` bumps the entry to minor version 4. The 2.1 -> 2.2
    mac/serial backfill can defer and keep the entry at 2.1 for a later retry;
    the credential lift still runs there with ``advance_version=False`` so the
    legacy keys are never orphaned in options that ``resolve_cloud_credentials``
    no longer reads, while the version bump waits for the deferred chain.
    """
    options = config_entry.options
    if options.get(CONF_ACCOUNT) and options.get(CONF_PASSWORD):
        async with account_lock(hass):
            await finish_account_write(
                hass.async_add_executor_job(
                    lift_account_credentials,
                    hass,
                    config_entry,
                ),
            )
    pruned = {
        key: value
        for key, value in options.items()
        if key not in {CONF_ACCOUNT, CONF_PASSWORD, CONF_SERVER}
    }
    update: dict[str, Any] = {}
    if advance_version:
        update["minor_version"] = 4
    if pruned != dict(options):
        update["options"] = pruned
    if update:
        hass.config_entries.async_update_entry(config_entry, **update)


async def _async_backfill_mac_and_sn(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> bool:
    """Best-effort discovery to backfill mac address and serial number.

    Returns
    -------
    True if the entry already had the data, has no IP/device id to look up,
    or was successfully updated. False if the device did not answer
    discovery and the migration should be retried on a later start.

    """
    if config_entry.data.get(CONF_TYPE) == CONF_ACCOUNT:
        return True
    if config_entry.data.get(CONF_MAC) or config_entry.data.get(CONF_SN):
        return True
    # Honor an IP override set via the options flow (e.g. after a DHCP change),
    # mirroring async_setup_entry; the data IP may be stale.
    ip_address = config_entry.options.get(CONF_IP_ADDRESS)
    if ip_address is None:
        ip_address = config_entry.data.get(CONF_IP_ADDRESS)
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    if ip_address is None or device_id is None:
        return True
    try:
        found_devices = await hass.async_add_executor_job(
            lambda: discover(ip_address=ip_address),
        )
    except Exception:
        # Best-effort migration: any discovery failure (socket error, malformed
        # reply from a legacy device, parse error) must not break entry setup.
        # Retry on the next start instead.
        _LOGGER.debug(
            "Discovery for device %s failed; mac/serial number migration"
            " will be retried on next start",
            device_id,
            exc_info=True,
        )
        return False
    device = found_devices.get(int(device_id))
    if device is None:
        return False
    hass.config_entries.async_update_entry(
        config_entry,
        data={
            **config_entry.data,
            CONF_MAC: device.get(CONF_MAC),
            CONF_SN: device.get(CONF_SN),
        },
    )
    return True


async def _async_backfill_manufacturer_code(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> bool:
    """Best-effort LAN identity backfill for existing and local-only entries.

    Returns
    -------
    True when discovery supplied a manufacturer code and it was persisted.

    """
    ip_address = config_entry.options.get(CONF_IP_ADDRESS)
    if ip_address is None:
        ip_address = config_entry.data.get(CONF_IP_ADDRESS)
    device_id = config_entry.data.get(CONF_DEVICE_ID)
    if ip_address is None or device_id is None:
        return False
    try:
        found_devices = await hass.async_add_executor_job(
            lambda: discover(ip_address=ip_address),
        )
    except Exception:
        _LOGGER.debug(
            "Discovery for device %s failed; manufacturer identity remains unknown",
            device_id,
            exc_info=True,
        )
        return False
    device = found_devices.get(int(device_id))
    code = normalize_manufacturer_code(
        device.get(CONF_MANUFACTURER_CODE) if device is not None else None,
    )
    if code is None:
        return False
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_MANUFACTURER_CODE: code},
    )
    return True


async def _async_prepare_manufacturer_code(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> bool:
    """Normalize a stored identity or backfill it through LAN discovery.

    Returns
    -------
    True when the entry has a canonical manufacturer code after this call.

    """
    raw_code = config_entry.data.get(CONF_MANUFACTURER_CODE)
    code = normalize_manufacturer_code(raw_code)
    if code is None:
        return await _async_backfill_manufacturer_code(hass, config_entry)
    if code != raw_code:
        hass.config_entries.async_update_entry(
            config_entry,
            data={**config_entry.data, CONF_MANUFACTURER_CODE: code},
        )
    return True


async def _async_migrate_device_identifiers(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> None:
    """Migrate the device identifiers to the new format."""
    device_registry = dr.async_get(hass)
    device_entry_found = False
    for device_entry in dr.async_entries_for_config_entry(
        device_registry,
        config_entry.entry_id,
    ):
        for identifier in device_entry.identifiers:
            # Device found in registry. Update identifiers.
            new_identifiers = {
                (
                    DOMAIN,
                    str(identifier[1]),
                ),
            }
            _LOGGER.debug(
                "Migrating device identifiers from %s to %s",
                device_entry.identifiers,
                new_identifiers,
            )
            device_registry.async_update_device(
                device_id=device_entry.id,
                new_identifiers=new_identifiers,
            )
            # Device entry found. Leave inner for loop.
            device_entry_found = True
            break

        # Leave outer for loop if device entry is already found.
        if device_entry_found:
            break
