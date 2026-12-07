"""Const for Midea Lan."""

from enum import IntEnum
from typing import Any, cast
from weakref import WeakKeyDictionary

from homeassistant.const import Platform
from midealan.cloud import SUPPORTED_CLOUDS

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
# hass.data[DOMAIN] key holding the credentials loaded from ACCOUNT_STORE_FILE
# at entry setup, so the on-loop report coordinators can read them without
# blocking the event loop on file I/O.
CLOUD_CREDENTIALS = "cloud_credentials"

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


def set_pending_mode_command(
    device: object,
    attribute: str,
    value: bool | None,
) -> None:
    """Track the latest requested mode until a device status report arrives."""
    if value is None:
        PENDING_MODE_COMMANDS.pop(device, None)
    else:
        PENDING_MODE_COMMANDS[device] = (attribute, value)


def clear_pending_mode_command(device: object) -> None:
    """Clear the latest unreported mutually exclusive mode request."""
    set_pending_mode_command(device, "", None)


class FanSpeed(IntEnum):
    """FanSpeed reference values."""

    LOW = 20
    MEDIUM = 40
    HIGH = 60
    FULL_SPEED = 80
    AUTO = 100
