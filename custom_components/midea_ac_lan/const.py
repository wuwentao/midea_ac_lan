"""Const for Midea Lan."""

from enum import IntEnum
from threading import RLock
from typing import TYPE_CHECKING, Any, cast
from weakref import WeakKeyDictionary

from homeassistant.const import Platform
from midealan.cloud import SUPPORTED_CLOUDS

if TYPE_CHECKING:
    from midealan.device import MideaDevice

DOMAIN = "midea_ac_lan"
COMPONENT = "component"
DEVICES = "devices"

CONF_KEY = "key"
CONF_MODEL = "model"
CONF_SUBTYPE = "subtype"
CONF_ACCOUNT = "account"
CONF_SERVER = "server"
CONF_SN = "sn"
CONF_SN8 = "sn8"
CONF_MANUFACTURER_CODE = "manufacturer_code"
CONF_CLOUD_NAME = "cloud_name"
CONF_REFRESH_INTERVAL = "refresh_interval"
CONF_MAC = "mac"
# Marks an entry for a udp_version >= 4 ("TLS") device. These devices use a
# provisioned app certificate instead of the classic V3 token/key handshake.
CONF_TLS = "tls"
# Opt-in flag (stored per-device in the entry options) that drives a dead-LAN
# TLS device entirely over the Midea cloud transparent-control channel. These
# appliances complete the LAN handshake but answer no control/query frame over
# the LAN, so the integration routes their traffic through the cloud instead.
CONF_CLOUD_CONTROL = "cloud_control"

# Local storage for per-device JSON configs, e.g. `.storage/midea_ac_lan/`.
STORAGE_PATH = f".storage/{DOMAIN}"
# Shared cloud credential store under STORAGE_PATH. One Midea account per
# install serves every cloud feature (E1 filter report, E3 usage report, and
# TLS cloud control), so the account/password/server live in a single file
# rather than being duplicated into each device's entry options.
ACCOUNT_STORE_FILE = "account.json"
# Serialize account file operations with publication to the per-install cache.
CLOUD_ACCOUNT_LOCK = "cloud_account_lock"
# Entries that already captured cloud clients, regardless of later option changes.
CLOUD_CONSUMERS = "cloud_consumers"
# HA finishes component setup after its initial entries report LOADED.
SETUP_COMPLETE = "setup_complete"
# Entries waiting to replace a client captured during setup.
PENDING_CLOUD_RELOADS = "pending_cloud_reloads"
# hass.data[DOMAIN] key holding the credentials loaded from ACCOUNT_STORE_FILE
# at entry setup, so the on-loop report coordinators can read them without
# blocking the event loop on file I/O.
CLOUD_CREDENTIALS = "cloud_credentials"
# hass.data[DOMAIN] key holding shared cloud client instances. One client per
# account lets the library serialize login and backoff across all appliances.
CLOUD_CLIENTS = "cloud_clients"

# Select DEFAULT_CLOUD from the list of supported cloud. Index 1 (SmartHome)
# exposes the E3 dayReportV2 usage report through its per-cloud proxy alias, so
# the preset-login flow and the E3 usage sensors share the same default cloud.
DEFAULT_CLOUD: str = list(SUPPORTED_CLOUDS)[1]

EXTRA_SENSOR = [Platform.SENSOR, Platform.BINARY_SENSOR]
EXTRA_SWITCH = [
    Platform.SWITCH,
    Platform.LOCK,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.TIME,
]
EXTRA_CONTROL = [
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.WATER_HEATER,
    Platform.FAN,
    Platform.HUMIDIFIER,
    Platform.LIGHT,
    *EXTRA_SWITCH,
]

PENDING_MODE_COMMANDS: WeakKeyDictionary[object, tuple[str, bool]] = WeakKeyDictionary()
PENDING_MODE_BASELINES: WeakKeyDictionary[object, bool | None] = WeakKeyDictionary()
PENDING_MODE_DEPARTED: WeakKeyDictionary[object, bool] = WeakKeyDictionary()
PENDING_MODE_GENERATIONS: WeakKeyDictionary[object, int] = WeakKeyDictionary()
PENDING_MODE_LOCK = RLock()
ALL_PLATFORM = EXTRA_SENSOR + EXTRA_CONTROL


def normalize_manufacturer_code(value: object | None) -> str | None:
    """Normalize LAN integer and cloud string manufacturer identities.

    Returns
    -------
    A four-character code, or None when no identity was supplied.

    """
    if value is None:
        return None
    if isinstance(value, int):
        return f"{value:04x}"
    code = str(value).strip()
    return code.zfill(4) if code else None


def supports_model(model: object, config: dict[str, Any]) -> bool:
    """Return if the entity config applies to the device model.

    Returns
    -------
    True if the entity is available for the device model.

    """
    excluded_models = config.get("excluded_models")
    if excluded_models and str(model) in cast("list[str]", excluded_models):
        return False
    models = config.get("models")
    return not models or str(model) in cast("list[str]", models)


def supports_capability(
    device: "MideaDevice | None",
    config: dict[str, Any],
    *,
    selected: bool = False,
) -> bool:
    """Check the effective AC capability, including explicit user overrides.

    Returns
    -------
    Whether the device supports the configured feature.

    """
    capability = config.get("available_capability")
    if capability is None:
        return True
    # Preserve saved options during discovery without enabling the entity.
    if device is None:
        return selected
    capabilities = getattr(device, "capabilities", {})
    if capability in capabilities:
        return bool(capabilities[capability])
    return selected or device.model in config.get("capability_fallback_models", ())


def supports_device(
    model: object,
    subtype: object,
    config: dict[str, Any],
    manufacturer_code: object | None = None,
) -> bool:
    """Return if the entity config applies to this device identity.

    Returns
    -------
    True if the entity supports the device model and subtype.

    """
    if config.get("removed"):
        return False
    excluded_manufacturer_codes = cast(
        "list[str]",
        config.get("excluded_manufacturer_codes", []),
    )
    if normalize_manufacturer_code(manufacturer_code) in excluded_manufacturer_codes:
        return False
    normalized_subtype = int(cast("int", subtype))
    excluded_devices = cast(
        "list[tuple[str, int]]",
        config.get("excluded_devices", []),
    )
    if (str(model), normalized_subtype) in excluded_devices:
        return False
    excluded_subtypes = config.get("excluded_subtypes")
    if excluded_subtypes and normalized_subtype in cast(
        "list[int]",
        excluded_subtypes,
    ):
        return False
    subtypes = config.get("subtypes")
    return supports_model(model, config) and (
        not subtypes or normalized_subtype in cast("list[int]", subtypes)
    )


def normalize_entity_options(
    selected_options: set[str],
    entities: dict[Any, Any],
) -> set[str]:
    """Add canonical keys corresponding to configured legacy option aliases.

    Returns
    -------
    A copy of the selected keys, including canonical aliases where applicable.

    """
    normalized = set(selected_options)
    for entity_key, config in entities.items():
        aliases = cast("list[str]", config.get("option_aliases", []))
        if any(alias in selected_options for alias in aliases):
            normalized.add(str(entity_key))
    return normalized


def pending_mode_command(device: object) -> tuple[str, bool] | None:
    """Return the latest unreported mutually exclusive mode request.

    Returns
    -------
    The pending state attribute and requested enabled value, if any.

    """
    return PENDING_MODE_COMMANDS.get(device)


def pending_mode_generation(device: object) -> int:
    """Return the identity counter for the latest pending mode command.

    Returns
    -------
    The monotonically increasing command generation.

    """
    return PENDING_MODE_GENERATIONS.get(device, 0)


def pending_mode_baseline(device: object) -> bool | None:
    """Return the pre-command value for the latest pending mode command.

    Returns
    -------
    The reported mode value before the command, if known.

    """
    return PENDING_MODE_BASELINES.get(device)


def set_pending_mode_command(
    device: object,
    attribute: str,
    value: bool | None,
    baseline: bool | None = None,
) -> None:
    """Track the latest requested mode until a device status report arrives."""
    if value is None:
        PENDING_MODE_COMMANDS.pop(device, None)
        PENDING_MODE_BASELINES.pop(device, None)
        PENDING_MODE_DEPARTED.pop(device, None)
    else:
        PENDING_MODE_GENERATIONS[device] = pending_mode_generation(device) + 1
        PENDING_MODE_COMMANDS[device] = (attribute, value)
        PENDING_MODE_BASELINES[device] = baseline
        PENDING_MODE_DEPARTED[device] = False


def confirms_pending_mode_report(
    device: object,
    attribute: str,
    value: bool | None,
) -> bool:
    """Return whether a report confirms a pending mode transition.

    Returns
    -------
    True when the report differs from the cached pre-command state and matches
    the requested mode state.

    """
    pending = pending_mode_command(device)
    if pending is None or pending[0] != attribute or value is None:
        return False
    baseline = PENDING_MODE_BASELINES.get(device)
    if value != baseline:
        PENDING_MODE_DEPARTED[device] = True
    # A repeated enable is already satisfied when the pre-command state was
    # enabled; any later report either reconfirms it or supersedes it.
    if pending[1] and baseline is True:
        return True
    return value == pending[1] and PENDING_MODE_DEPARTED.get(device, False)


def clear_pending_mode_command(device: object) -> None:
    """Clear the latest unreported mutually exclusive mode request."""
    set_pending_mode_command(device, "", None)


def normalize_mode_value(value: object) -> bool | None:
    """Normalize the boolean values accepted by the attribute service.

    Returns
    -------
    A boolean for bool/int 0/1, otherwise None.

    """
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in {0, 1}:
        return bool(value)
    return None


def set_guarded_mode_attribute(
    device: "MideaDevice",
    attribute: str,
    state_attribute: str,
    value: Any,  # ruff:ignore[any-type]
    config: dict[str, Any],
) -> bool:
    """Serialize mode tracking and writes across service/switch entry points.

    Returns
    -------
    True if a command was sent; False if an inactive off request was skipped.

    """
    with PENDING_MODE_LOCK:
        pending = pending_mode_command(device)
        if value == config.get("off_value", False) and (
            device.get_attribute(state_attribute) != config.get("on_value", True)
            and pending != (state_attribute, True)
        ):
            return False
        normalized = normalize_mode_value(value)
        if normalized is not None:
            # E2 modes share one clear command. Only the latest enable may
            # authorize a clear before a device-confirmed report arrives.
            set_pending_mode_command(
                device,
                state_attribute,
                normalized == config.get("on_value", True),
                normalize_mode_value(device.get_attribute(state_attribute)),
            )
        device.set_attribute(attr=attribute, value=value)
        return True


class FanSpeed(IntEnum):
    """FanSpeed reference values."""

    LOW = 20
    MEDIUM = 40
    HIGH = 60
    FULL_SPEED = 80
    AUTO = 100
