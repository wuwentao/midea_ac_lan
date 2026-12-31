"""Config flow for Midea LAN.

Setup current integration and add device entry via the web UI
enable by adding `config_flow: true` in `manifest.json`

`MideaLanConfigFlow`: add device entry
`MideaLanOptionsFlowHandler`: update the options of a config entry

job process:
1. run `async_step_user` when select `Add Device` from web UI
2. default auto discovery action run `async_step_discovery`
3. device available, run `async_step_auto` to show available device list in web UI
    3.1 check local device json with `_load_device_config`
        3.1.1 device exist with `_check_storage_device`,
              send json data to `async_step_manually`
        3.1.2 device NOT exist, get device data from cloud,
              send to `async_step_manually`
            - check login with `async_step_login`
4. add selected device detail with `async_step_manually`
5. run `_save_device_config` and `async_create_entry`
"""

import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from aiohttp import ClientError, ClientPayloadError
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
    ConfigFlow,
    OptionsFlow,
)
from homeassistant.const import (
    CONF_CUSTOMIZE,
    CONF_DEVICE,
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_SENSORS,
    CONF_SWITCHES,
    CONF_TOKEN,
    CONF_TYPE,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import (
    async_create_clientsession,
    async_get_clientsession,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.json import save_json
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util.json import load_json
from midealan.cloud import (
    PRESET_ACCOUNT_DATA,
    SUPPORTED_CLOUDS,
    MideaCloud,
    get_midea_cloud,
)
from midealan.device import DeviceType, MideaDevice, ProtocolVersion
from midealan.devices import device_selector
from midealan.discover import discover
from midealan.exceptions import CloudError, MideaLanError
from midealan.setup_diagnostics import (
    CloudErrorCode,
    SetupFailure,
    SetupStage,
    capture_connection_errors,
    probe_failure,
    record_connection_error,
    summarize_connection_errors,
)

if TYPE_CHECKING:
    from aiohttp import ClientSession
    from midealan.tls import CertBundle

from homeassistant.config_entries import ConfigFlowResult  # pylint: disable=E0611

from .cloud import (
    _CloudSender,
    _supports_transparent_send,
    account_cloud_sender,
    account_country,
    account_lock,
    finish_account_write,
    load_account_credentials,
    remove_account_credentials,
    save_account_credentials,
)
from .const import (
    CLOUD_CLIENTS,
    CLOUD_CONSUMERS,
    CLOUD_CREDENTIALS,
    CONF_ACCOUNT,
    CONF_CLOUD_CONTROL,
    CONF_CLOUD_NAME,
    CONF_COUNTRY_CODE,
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
    COUNTRY_CODE_OPTIONS,
    DEFAULT_CLOUD,
    DEVICES,
    DOMAIN,
    EXTRA_CONTROL,
    EXTRA_SENSOR,
    PENDING_CLOUD_RELOADS,
    REGIONAL_CLOUDS,
    SETUP_COMPLETE,
    STORAGE_PATH,
    normalize_entity_options,
    normalize_manufacturer_code,
    supports_device,
)
from .midea_devices import MIDEA_DEVICES
from .tls_storage import cert_bundle_from_storage, cert_bundle_to_storage

_LOGGER = logging.getLogger(__name__)

# Keep this many leading characters of an account visible when masking it for
# the debug log, so a reporter can still recognize which account a login line
# refers to without the full email / phone / username reaching a shared log.
_ACCOUNT_VISIBLE_CHARS = 3

# SmartHome and Meiju issue LAN credentials only for appliances owned by the
# authenticated account. A preset account cannot provide a user's appliance
# token, even when the preset login itself succeeds.
_ACCOUNT_BOUND_CLOUDS = ("SmartHome", "美的美居")


def _has_cloud_status(device_type: int, decoded: dict[str, Any]) -> bool:
    """Check that the cloud reply provided appliance data.

    Returns
    -------
    Whether the reply contains decoded status fields.

    """
    # C1 derives status even on short frames. A full status includes power, even off.
    if device_type == DeviceType.C1:
        return "power" in decoded
    return bool(decoded)


def _mask_account(account: str | None) -> str:
    """Mask an account for logging while keeping it recognizable.

    Keep at most the first ``_ACCOUNT_VISIBLE_CHARS`` characters of the local
    part (split on the last ``@``) and mask the rest, always masking at least
    its last character so no nonempty account is logged in full. For an email
    the domain is preserved (e.g. ``sem*********@gmail.com``), so the line stays
    recognizable without exposing the whole address. If nothing would actually
    be hidden (no local part such as ``@example.com``, or the characters to mask
    were already ``*``), the whole value is masked instead.

    Returns
    -------
    The account with its tail masked, safe to write to the debug log.

    """
    if not account:
        return str(account)
    # Split on the last "@" so a quoted local part that itself contains "@"
    # (e.g. '"a@b"@example.com') stays wholly in the masked local part instead
    # of leaking into the domain. rpartition puts the value in the tail when
    # there is no "@", so fall back to treating the whole value as the local part.
    local, sep, domain = account.rpartition("@")
    if not sep:
        local, domain = account, ""
    # Always hide at least the last character of the local part.
    visible = max(0, min(_ACCOUNT_VISIBLE_CHARS, len(local) - 1))
    masked = f"{local[:visible]}{'*' * (len(local) - visible)}{sep}{domain}"
    # If the result still equals the input, nothing was hidden (empty local
    # part, or the masked chars were already "*"); mask the value in full.
    if masked == account:
        return "*" * len(account)
    return masked


def _is_account_bound_cloud(cloud_name: str | None) -> bool:
    """Return whether the cloud requires account ownership.

    Returns
    -------
    True when the cloud requires account ownership for appliance credentials.

    """
    return bool(
        cloud_name
        and any(
            cloud_name == name or cloud_name.startswith(f"{name}-")
            for name in _ACCOUNT_BOUND_CLOUDS
        ),
    )


def _uses_cloud_account(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Check for clients that must be rebuilt after an account change.

    Returns
    -------
    True for active entries that use cloud control or usage reports.

    """
    if entry.disabled_by is not None or entry.state not in {
        ConfigEntryState.LOADED,
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.SETUP_RETRY,
    }:
        return False
    if (
        entry.data.get(CONF_CLOUD_CONTROL)
        or entry.entry_id in hass.data[DOMAIN].get(CLOUD_CONSUMERS, ())
        or (entry.data.get(CONF_TLS) and entry.options.get(CONF_CLOUD_CONTROL))
    ):
        return True
    device = MIDEA_DEVICES.get(entry.data.get(CONF_TYPE), {})
    entities = cast("dict", device.get("entities", {}))
    return any(
        entities.get(key, {}).get("cloud_report")
        for key in entry.options.get(CONF_SENSORS, ())
    )


async def _commit_account(
    hass: HomeAssistant,
    credentials: dict[str, str] | None,
) -> None:
    """Persist and publish under the caller's account lock."""
    if credentials is None:
        await hass.async_add_executor_job(remove_account_credentials, hass)
    else:
        await hass.async_add_executor_job(
            save_account_credentials,
            hass,
            credentials[CONF_ACCOUNT],
            credentials[CONF_PASSWORD],
            credentials[CONF_SERVER],
            credentials.get(CONF_COUNTRY_CODE),
        )
    data = hass.data[DOMAIN]
    data.pop(CLOUD_CLIENTS, None)
    data.pop("login_data", None)
    data.pop("login_mode", None)
    data[CLOUD_CREDENTIALS] = credentials or {}
    data["account_revision"] = object()


async def _reload_cloud_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Reload a cloud consumer and report failures even after the flow ends.

    Returns
    -------
    True on successful reload.

    """
    try:
        reloaded = await hass.config_entries.async_reload(entry.entry_id)
    except HomeAssistantError:
        reloaded = False
    if reloaded:
        return True
    _LOGGER.error(
        "Cloud account changed but entry %s could not reload. Reload it in "
        "Home Assistant to retire the previous cloud client",
        entry.entry_id,
    )
    return False


@callback
def _reload_after_setup(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Defer reload until HA allows unloading the entry with the old client."""
    pending = hass.data[DOMAIN].setdefault(PENDING_CLOUD_RELOADS, set())
    if entry.entry_id in pending:
        return
    pending.add(entry.entry_id)

    async def reload_when_ready() -> None:
        await hass.data[DOMAIN][SETUP_COMPLETE].wait()
        pending.remove(entry.entry_id)
        # Options may have changed since setup captured the old sender.
        if entry.disabled_by is None and entry.state in {
            ConfigEntryState.LOADED,
            ConfigEntryState.SETUP_RETRY,
        }:
            await _reload_cloud_entry(hass, entry)

    @callback
    def entry_changed(_change: ConfigEntryChange, changed: ConfigEntry) -> None:
        if changed is not entry or entry.state is ConfigEntryState.SETUP_IN_PROGRESS:
            return
        unsubscribe()
        hass.async_create_task(reload_when_ready())

    unsubscribe = async_dispatcher_connect(
        hass,
        SIGNAL_CONFIG_ENTRY_CHANGED,
        entry_changed,
    )


async def _reload_cloud_entries(hass: HomeAssistant) -> bool:
    """Rebuild live senders and report coordinators outside the account lock.

    Returns
    -------
    False if any immediate reload failed.

    """
    success = True
    for entry in hass.config_entries.async_entries(DOMAIN):
        if not _uses_cloud_account(hass, entry):
            continue
        if entry.state is ConfigEntryState.SETUP_IN_PROGRESS:
            _reload_after_setup(hass, entry)
        elif not await _reload_cloud_entry(hass, entry):
            success = False
    return success


ADD_WAY = ["discovery", "manually", "list", "cache", "cloud_account", "remove_account"]


SKIP_LOGIN = "Skip Login (input any user/password)"


class MideaLanConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Define current integration setup steps.

    Use ConfigFlow handle to support config entries
    ConfigFlow will manage the creation of entries from user input, discovery
    """

    VERSION = 2
    MINOR_VERSION = 4

    def __init__(self) -> None:
        """MideaLanConfigFlow class."""
        self._lan_failures: dict[int, dict[str, Any]] = {}
        self.available_device: dict = {}
        self.devices: dict = {}
        self.found_device: dict[str, Any] = {}
        self.manual_device_name: str | None = None
        self.manual_device_model: str | None = None
        self.manual_device_subtype: int | None = None
        self.supports: dict = {}
        self.unsorted: dict[int, Any] = {}
        self.account: dict = {}
        self.cloud: MideaCloud | None = None
        self._login_data: dict[str, str] | None = None
        self.session: ClientSession | None = None
        for device_type, device_info in MIDEA_DEVICES.items():
            self.unsorted[device_type] = device_info["name"]

        sorted_device_names = sorted(self.unsorted.items(), key=lambda x: x[1])
        for item in sorted_device_names:
            self.supports[item[0]] = item[1]
        # preset account
        self.preset_account: str = bytes.fromhex(
            format((PRESET_ACCOUNT_DATA[0] ^ PRESET_ACCOUNT_DATA[1]), "X"),
        ).decode("utf-8", errors="ignore")
        # preset password
        self.preset_password: str = bytes.fromhex(
            format((PRESET_ACCOUNT_DATA[0] ^ PRESET_ACCOUNT_DATA[2]), "X"),
        ).decode("utf-8", errors="ignore")
        self.preset_cloud_name: str = DEFAULT_CLOUD

    def _added_with_cloud_name(self) -> str | None:
        """Return the cloud account/service the device is being added with.

        Falls back to the preset cloud name when no interactive login happened
        (e.g. the "skip login" path reuses the preset account).

        Returns
        -------
        The cloud server name, or None when it cannot be determined.

        """
        login_data = self.hass.data.get(DOMAIN, {}).get("login_data", {})
        return login_data.get(CONF_SERVER) or self.preset_cloud_name

    def _save_device_config(self, data: dict[str, Any]) -> None:
        """Save device config to json file with device id."""
        storage_path = Path(self.hass.config.path(STORAGE_PATH))
        storage_path.mkdir(parents=True, exist_ok=True)
        record_file = storage_path.joinpath(f"{data[CONF_DEVICE_ID]!s}.json")
        save_json(str(record_file), data)

    def _load_device_config(self, device_id: int | str) -> Any:  # ruff:ignore[any-type]
        """Load device config from json file with device id.

        Returns
        -------
        Device configuration (json)

        """
        record_file = Path(
            self.hass.config.path(f"{STORAGE_PATH}", f"{device_id}.json"),
        )
        if record_file.exists():
            with record_file.open(encoding="utf-8") as f:
                return load_json(f.name, default={})
        return {}

    @staticmethod
    def _check_storage_device(device: dict, storage_device: dict) -> bool:
        """Check input device with storage_device.

        Returns
        -------
        True if storage device exist

        """
        # Certificate-authenticated devices are restored only by the dedicated
        # TLS branch. A damaged bundle must continue to cloud provisioning,
        # never fall back to the classic token/key manual flow.
        if device.get("sn_encrypted") or storage_device.get(CONF_SUBTYPE) is None:
            return False
        return not (
            device.get(CONF_PROTOCOL) == ProtocolVersion.V3
            and (
                storage_device.get(CONF_TOKEN) is None
                or storage_device.get(CONF_KEY) is None
            )
        )

    def _already_configured(self, device_id: int | str, ip_address: str) -> bool:
        """Check device from json with device_id or ip address.

        Returns
        -------
        True if device is already configured

        """
        for entry in self._async_current_entries():
            configured_device_id = entry.data.get(CONF_DEVICE_ID)
            if (
                configured_device_id is not None
                and str(device_id) == str(configured_device_id)
            ) or ip_address == entry.data.get(CONF_IP_ADDRESS):
                return True
        return False

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """Define config flow steps.

        Using `async_step_<step_id>` and `async_step_user` will be the first step,
        then select discovery mode

        Returns
        -------
        Config flow result

        """
        # user select a device discovery mode
        if user_input is not None:
            # default is auto discovery mode
            if user_input["action"] == "discovery":
                return await self.async_step_discovery()
            # manual input device detail
            if user_input["action"] == "manually":
                self.found_device = {}
                return await self.async_step_manually()
            # remove cached login data and input new one
            if user_input["action"] == "cache":
                return await self.async_step_cache()
            if user_input["action"] == "cloud_account":
                return await self.async_step_cloud_account()
            if user_input["action"] == "remove_account":
                return await self.async_step_remove_account()
            # only list all devices
            return await self.async_step_list()
        # user not input, show device discovery select form in UI
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("action", default="discovery"): SelectSelector(
                        SelectSelectorConfig(options=ADD_WAY, translation_key="action"),
                    ),
                },
            ),
            errors={"base": error} if error else None,
        )

    async def async_step_region(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask for the account region only after a supported server is selected.

        Returns
        -------
        The region form or the next step of the original login flow.

        """
        if user_input is None:
            return self.async_show_form(
                step_id="region",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONF_COUNTRY_CODE, default="auto"): SelectSelector(
                            SelectSelectorConfig(
                                options=COUNTRY_CODE_OPTIONS,
                                mode=SelectSelectorMode.DROPDOWN,
                            ),
                        ),
                    },
                ),
            )
        resume, login, revision = self._pending_region
        del self._pending_region
        # A concurrent removal must also win while the region form is open.
        if revision is not self.hass.data.get(DOMAIN, {}).get("account_revision"):
            return await resume()
        return await resume({**login, CONF_COUNTRY_CODE: user_input[CONF_COUNTRY_CODE]})

    async def async_step_cloud_account(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Verify a personal login independently of appliance discovery.

        Returns
        -------
        The account form or the result of saving a verified login.

        """
        errors = {}
        if user_input is not None:
            revision = self.hass.data.get(DOMAIN, {}).get("account_revision")
            account = user_input[CONF_ACCOUNT].strip()
            password = user_input[CONF_PASSWORD]
            server = user_input[CONF_SERVER]
            if (
                account
                and password
                and server in REGIONAL_CLOUDS
                and CONF_COUNTRY_CODE not in user_input
            ):
                self._pending_region = (
                    self.async_step_cloud_account,
                    user_input,
                    revision,
                )
                return await self.async_step_region()
            country = account_country(server, user_input.get(CONF_COUNTRY_CODE))
            try:
                valid = (
                    account
                    and password
                    and await self._check_cloud_login(
                        server,
                        account,
                        password,
                        force_login=True,
                        country_code=country,
                    )
                )
            except (ClientError, MideaLanError, TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                if valid:
                    return await finish_account_write(
                        self._async_apply_account(
                            {
                                CONF_ACCOUNT: account,
                                CONF_PASSWORD: password,
                                CONF_SERVER: server,
                                **({CONF_COUNTRY_CODE: country} if country else {}),
                            },
                            revision=revision,
                        ),
                    )
                errors["base"] = "login_failed"

        stored = user_input or await self.hass.async_add_executor_job(
            load_account_credentials,
            self.hass,
        )
        server = stored.get(CONF_SERVER)
        return self.async_show_form(
            step_id="cloud_account",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SERVER,
                        default=server if server in SUPPORTED_CLOUDS else DEFAULT_CLOUD,
                    ): vol.In(list(SUPPORTED_CLOUDS)),
                    vol.Required(
                        CONF_ACCOUNT,
                        default=stored.get(CONF_ACCOUNT) or "",
                    ): str,
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD),
                    ),
                },
            ),
            errors=errors,
        )

    async def async_step_remove_account(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Request confirmation before deleting the shared credentials.

        Returns
        -------
        The confirmation form or the result of removing the account.

        """
        if user_input is not None:
            return await finish_account_write(self._async_apply_account(None))
        return self.async_show_form(
            step_id="remove_account",
            data_schema=vol.Schema({}),
        )

    async def _async_apply_account(
        self,
        credentials: dict[str, str] | None,
        *,
        revision: object | None = None,
    ) -> ConfigFlowResult:
        """Commit the change before retiring any cached login or cloud client.

        Returns
        -------
        A terminal message without creating an appliance entry.

        """
        # Keep the file and cache in commit order. Release before reloading:
        # setup takes the same lock to read and publish the stored credentials.
        async with account_lock(self.hass):
            if credentials is not None and revision is not self.hass.data[DOMAIN].get(
                "account_revision",
            ):
                self.cloud = None
                return await self.async_step_cloud_account()
            try:
                await _commit_account(self.hass, credentials)
            except (OSError, HomeAssistantError):
                return self.async_abort(reason="account_storage_error")

        reason = "account_removed" if credentials is None else "account_saved"
        if not await _reload_cloud_entries(self.hass):
            reason = "account_reload_failed"
        return self.async_abort(reason=reason)

    async def async_step_cache(
        self,
        user_input: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """Remove cached login data and can input a new one.

        Returns
        -------
        Config flow result

        """
        # user input data exist
        if user_input is not None:
            # key is not None
            async with account_lock(self.hass):
                self.hass.data[DOMAIN].pop("login_data", None)
                self.hass.data[DOMAIN].pop("login_mode", None)
            return await self.async_step_user()
        # show cache info form in UI
        return self.async_show_form(
            step_id="cache",
            data_schema=vol.Schema(
                {
                    vol.Required("action", default="remove"): vol.In(
                        {"action": "remove"},
                    ),
                },
            ),
            errors={"base": error} if error else None,
        )

    async def async_step_login(
        self,
        user_input: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """User login steps.

        Returns
        -------
        Config flow result

        """
        revision = self.hass.data.get(DOMAIN, {}).get("account_revision")
        # get cloud servers configs
        cloud_servers = await MideaCloud.get_cloud_servers()
        default_keys = await MideaCloud.get_default_keys()
        # add skip login option to web UI with key 99
        cloud_servers[next(iter(default_keys))] = SKIP_LOGIN
        # user input data exist
        if user_input is not None:
            country = None
            # check skip login option
            if user_input[CONF_SERVER] == next(iter(default_keys)):
                # use preset account and DEFAULT_CLOUD cloud
                _LOGGER.debug("skip login matched, cloud_servers: %s", cloud_servers)
                cloud_server = DEFAULT_CLOUD
                account = self.preset_account
                password = self.preset_password
                login_mode = "preset"
            # use input data
            else:
                _LOGGER.debug("user input login matched")
                cloud_server = cloud_servers[user_input[CONF_SERVER]]
                account = user_input[CONF_ACCOUNT]
                password = user_input[CONF_PASSWORD]
                login_mode = "input"
                if (
                    cloud_server in REGIONAL_CLOUDS
                    and CONF_COUNTRY_CODE not in user_input
                ):
                    self._pending_region = (self.async_step_login, user_input, revision)
                    return await self.async_step_region()
                country = account_country(
                    cloud_server,
                    user_input.get(CONF_COUNTRY_CODE),
                )

            if not await self._check_cloud_login(
                cloud_name=cloud_server,
                account=account,
                password=password,
                country_code=country,
                force_login=True,
            ):
                _LOGGER.debug(
                    "Login failed with %s account in %s",
                    login_mode,
                    cloud_server,
                )
                error = "cloud_login_failed"
                if isinstance(self.cloud, MideaCloud):
                    error = self.cloud.request_failure(
                        SetupStage.CLOUD_LOGIN,
                        CloudErrorCode.CLOUD_LOGIN_FAILED,
                    ).code
                return await self.async_step_login(error=error)
            credentials = {
                CONF_ACCOUNT: account,
                CONF_PASSWORD: password,
                CONF_SERVER: cloud_server,
            }
            if country:
                credentials[CONF_COUNTRY_CODE] = country
            if not await finish_account_write(
                self._publish_login(credentials, login_mode, revision),
            ):
                self.cloud = None
                return await self.async_step_login()
            return await self.async_step_auto()
        # user not login, show login form in UI
        return self.async_show_form(
            step_id="login",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ACCOUNT): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Required(CONF_SERVER, default=1): vol.In(cloud_servers),
                },
            ),
            errors={"base": error} if error else None,
        )

    async def _publish_login(
        self,
        credentials: dict[str, str],
        login_mode: str,
        revision: object,
    ) -> bool:
        """Publish a discovery login and retire any previous clients.

        Returns
        -------
        False if another flow committed while authentication was pending.

        """
        async with account_lock(self.hass):
            data = self.hass.data[DOMAIN]
            if revision is not data.get("account_revision"):
                return False
            if login_mode == "input":
                await _commit_account(self.hass, credentials)
            data["login_data"] = self._login_data = credentials
            data["login_mode"] = login_mode
        if login_mode == "input":
            await _reload_cloud_entries(self.hass)
        return True

    async def async_step_list(
        self,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """List all devices and show device info in web UI.

        Returns
        -------
        Config flow result

        """
        # get all devices list
        all_devices = await self.hass.async_add_executor_job(discover)
        # available devices exist
        if len(all_devices) > 0:
            table = (
                "Appliance code|Type|IP address|SN|Supported|Reason\n"
                ":--:|:--:|:--:|:--:|:--:|:--:"
            )
            green = "<font color=gree>YES</font>"
            red = "<font color=red>NO</font>"
            for device_id, device in all_devices.items():
                supported = device.get(CONF_TYPE) in self.supports
                # TLS devices (udp_version >= 4) encrypt their SN on the LAN,
                # so discover() returns an empty sn and flags sn_encrypted.
                # Show a hint instead of a blank cell so the user understands
                # the SN is resolved from the cloud, not missing due to a bug.
                sn = device.get("sn") or (
                    "encrypted (from cloud)" if device.get("sn_encrypted") else ""
                )
                # For an unsupported device, explain why so the user can file an
                # actionable report instead of a blank "device not found". Prefer
                # the reason midea-lan's discover() attaches (it describes the
                # protocol-level cause, e.g. no device package, or a TLS
                # transport still being verified); fall back to a generic note
                # when running against an older midea-lan that has no such field.
                # Guarded with .get() so the absent field degrades gracefully.
                reason = (
                    ""
                    if supported
                    else device.get("support_reason") or "not yet supported"
                )
                table += (
                    f"\n{device_id}|{f'{device.get(CONF_TYPE):02X}'}|"
                    f"{device.get(CONF_IP_ADDRESS)}|"
                    f"{sn}|"
                    f"{green if supported else red}|"
                    f"{reason}"
                )
        # no available device
        else:
            table = "Not found"
        # show devices list result in UI
        return self.async_show_form(
            step_id="list",
            description_placeholders={"table": table},
            errors={"base": error} if error else None,
        )

    async def async_step_discovery(
        self,
        discovery_info: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """Discovery device with auto mode or ip address.

        Returns
        -------
        Config flow result

        """
        # input is not None, using ip_address to discovery device
        if discovery_info is not None:
            # auto mode, ip_address is None
            if discovery_info[CONF_IP_ADDRESS].lower() == "auto":
                ip_address = None
            # ip exist
            else:
                ip_address = discovery_info[CONF_IP_ADDRESS]
            # use midea-lan discover() to get devices list with ip_address
            self.devices = await self.hass.async_add_executor_job(
                lambda: discover(list(self.supports.keys()), ip_address=ip_address),
            )
            self.available_device = {}
            for device_id, device in self.devices.items():
                # TLS devices (udp_version >= 4) can't expose their SN on the
                # LAN; token/key and SN are resolved from the cloud by
                # device_id, so an empty LAN SN here is expected, not a bug.
                if device.get("sn_encrypted"):
                    _LOGGER.debug(
                        "Device %s (%s) is a TLS device: its SN is encrypted "
                        "on the LAN and is resolved from the cloud account",
                        device_id,
                        device.get(CONF_IP_ADDRESS),
                    )
                # remove exist devices and only return new devices
                if not self._already_configured(
                    str(device_id),
                    device[CONF_IP_ADDRESS],
                ):
                    # fmt: off
                    self.available_device[device_id] = (
                        f"{device_id} ({self.supports.get(device.get(CONF_TYPE))})"
                    )
                    # fmt: on
            if len(self.available_device) > 0:
                return await self.async_step_auto()
            return await self.async_step_discovery(error="no_devices")
        # show discovery device input form with auto or ip address in web UI
        return self.async_show_form(
            step_id="discovery",
            data_schema=vol.Schema(
                {vol.Required(CONF_IP_ADDRESS, default="auto"): str},
            ),
            errors={"base": error} if error else None,
        )

    async def _check_cloud_login(
        self,
        cloud_name: str | None = None,
        account: str | None = None,
        password: str | None = None,
        force_login: bool = False,
        country_code: str | None = None,
    ) -> bool:
        """Check cloud login.

        Returns
        -------
        True if cloud login succeeded

        """
        # set default args with perset account
        if cloud_name is None or account is None or password is None:
            cloud_name = self.preset_cloud_name
            account = self.preset_account
            password = self.preset_password

        if self.session is None:
            self.session = async_create_clientsession(self.hass)

        # init cloud object or force reinit with new one
        if self.cloud is None or force_login:
            self.cloud = get_midea_cloud(
                cloud_name,
                self.session,
                account,
                password,
                country_code=country_code,
            )
        # check cloud login after self.cloud exist
        if await self.cloud.login():
            _LOGGER.debug(
                "Using account %s login to %s cloud pass",
                _mask_account(account),
                cloud_name,
            )
            return True
        _LOGGER.debug(
            "ERROR: unable to use account %s login to %s cloud",
            _mask_account(account),
            cloud_name,
        )
        return False

    async def _check_key_from_cloud(
        self,
        appliance_id: int,
        default_key: bool = True,
    ) -> dict[str, Any]:
        """Use perset DEFAULT_CLOUD account to get v3 device token and key.

        Returns
        -------
        Dictionary of keys

        """
        device = self.devices[appliance_id]

        if self.cloud is None:
            return {"error": "cloud_none"}

        cloud = self.cloud
        udp_id = device.get("udp_id")

        async def candidates() -> AsyncIterator[tuple[int, dict[str, Any]]]:
            """Fetch the next credential only after a failed LAN probe.

            Yields
            ------
            Method and token/key pair, with the optional default last.

            """
            # Older library releases expose only the bulk lookup.
            stream = getattr(cloud, "iter_cloud_keys", None)
            if udp_id and callable(stream):
                async for candidate in stream(appliance_id, udp_id):
                    yield candidate
            else:
                for candidate in (
                    await cloud.get_cloud_keys(appliance_id, validate=True)
                ).items():
                    yield candidate
            if default_key:
                for candidate in (await MideaCloud.get_default_keys()).items():
                    yield candidate

        with capture_connection_errors() as attempts:
            async for k, value in candidates():
                dm = MideaDevice(
                    name="",
                    device_id=appliance_id,
                    device_type=device.get(CONF_TYPE),
                    ip_address=device.get(CONF_IP_ADDRESS),
                    port=device.get(CONF_PORT),
                    token=value["token"],
                    key=value["key"],
                    device_protocol=ProtocolVersion.V3,
                    model=device.get(CONF_MODEL),
                    subtype=0,
                    attributes={},
                )
                if await self._try_connect_device(dm):
                    return value
                record_connection_error(probe_failure(dm, k))
        if not attempts:
            return {"error": "token_unavailable"}
        failure = summarize_connection_errors(attempts)
        return {"error": failure.code, "failure": failure}

    async def _report_lan_failure(
        self,
        device_id: int,
        result: dict[str, Any],
    ) -> ConfigFlowResult:
        """Keep the original LAN outcome when the user retries via cloud.

        Returns
        -------
        The same device selection form with the specific error.

        """
        failure = result.get("failure")
        code = result.get("error")
        if not isinstance(failure, SetupFailure) and code not in CloudErrorCode:
            code = "lan_unknown_error"
        detail: dict[str, Any] = {"code": code, "time": datetime.now(UTC).isoformat()}
        if isinstance(failure, SetupFailure):
            detail.update(
                stage=failure.stage,
                method=failure.method,
                cloud_error_code=failure.cloud_error_code,
            )
        self._lan_failures[device_id] = detail
        _LOGGER.warning("LAN setup failed: %s", detail)
        return await self.async_step_auto(error=code)

    async def _get_cloud_device_info(
        self,
        device_id: int,
        *,
        account_binding_required: bool,
    ) -> dict[str, Any] | None:
        """Return cloud device metadata, with strict ownership lookup when needed.

        Returns
        -------
        Device metadata, or ``None`` when the device is absent.

        Raises
        ------
        CloudError
            If the account ownership lookup cannot be completed.

        """
        if self.cloud is None:
            return None
        if account_binding_required:
            # Newer midea-lan versions distinguish a failed ownership lookup
            # from a successful lookup that confirms the appliance is absent.
            # Keep compatibility with upstream releases until that API lands.
            get_account_device_info = getattr(
                self.cloud,
                "get_account_device_info",
                None,
            )
            if callable(get_account_device_info):
                return cast(
                    "dict[str, Any] | None",
                    await get_account_device_info(device_id),
                )
            list_home = getattr(self.cloud, "list_home", None)
            list_appliances = getattr(self.cloud, "list_appliances", None)
            if callable(list_home) and callable(list_appliances):
                homes = await list_home()
                if homes is None:
                    raise CloudError("Unable to verify appliance ownership")
                for home_id in homes:
                    appliances = await list_appliances(str(home_id))
                    if appliances is None:
                        raise CloudError("Unable to verify appliance ownership")
                    if device_info := appliances.get(int(device_id)):
                        return cast("dict[str, Any]", device_info)
                return None
        return await self.cloud.get_device_info(device_id)

    @staticmethod
    async def _try_connect_device(dm: MideaDevice) -> bool:
        """Connect to a device, closing the socket afterwards.

        connect() runs the socket I/O as coroutines on the event loop. V3
        authentication is handled inside midea-lan's connect().

        Returns
        -------
        True if the device connected successfully.

        """
        try:
            return bool(await dm.connect())
        finally:
            dm.close_socket()

    async def _async_add_tls_device(
        self,
        device_id: int,
        device: dict,
        cert_bundle: "CertBundle | None" = None,
    ) -> ConfigFlowResult:
        """Provision a certificate, test the connection, and add a TLS device.

        TLS (udp_version >= 4) devices are authenticated with a cloud-issued app
        certificate. Persist that certificate and its generated EC private key
        in the per-device storage record, matching the official app's CertDB.

        Returns
        -------
        Config flow result: the created entry on success, otherwise the auto
        step with an error.

        """
        if cert_bundle is None:
            if self.cloud is None:
                return await self.async_step_auto(error="cloud_login_failed")
            try:
                cert_bundle = await self.cloud.apply_cert()
            except ClientPayloadError:
                _LOGGER.warning("Certificate provisioning response was interrupted")
                return await self.async_step_auto(
                    error="tls_cert_failed",
                )
        if cert_bundle is None:
            return await self.async_step_auto(
                error="tls_cert_failed",
            )
        dm = MideaDevice(
            name="",
            device_id=device_id,
            device_type=cast("DeviceType", device[CONF_TYPE]),
            ip_address=cast("str", device[CONF_IP_ADDRESS]),
            port=cast("int", device[CONF_PORT]),
            token="",
            key="",
            device_protocol=ProtocolVersion.V3,
            model=cast("str", device[CONF_MODEL]),
            subtype=0,
            attributes={},
        )
        dm.apply_cert_bundle(cert_bundle)
        if not await self._try_connect_device(dm):
            return await self.async_step_auto(
                error=probe_failure(dm).code,
            )
        name = (
            self.manual_device_name
            or self.found_device.get(CONF_NAME)
            or self.supports.get(device.get(CONF_TYPE))
        )
        data = {
            CONF_NAME: name,
            CONF_DEVICE_ID: device_id,
            CONF_TYPE: device.get(CONF_TYPE),
            CONF_PROTOCOL: ProtocolVersion.V3,
            CONF_IP_ADDRESS: device.get(CONF_IP_ADDRESS),
            CONF_PORT: device.get(CONF_PORT),
            CONF_MODEL: self.manual_device_model or device.get(CONF_MODEL),
            CONF_SUBTYPE: (
                self.manual_device_subtype
                if self.manual_device_subtype is not None
                else self.found_device.get(CONF_SUBTYPE) or 0
            ),
            CONF_TOKEN: "",
            CONF_KEY: "",
            CONF_MAC: device.get(CONF_MAC),
            CONF_SN: device.get(CONF_SN),
            CONF_SN8: self.found_device.get(CONF_SN8),
            CONF_MANUFACTURER_CODE: self.found_device.get(CONF_MANUFACTURER_CODE),
            CONF_CLOUD_NAME: self.found_device.get(CONF_CLOUD_NAME)
            or self._added_with_cloud_name(),
            # Flag the entry so startup restores the certificate instead of
            # expecting a token/key.
            CONF_TLS: True,
        }
        stored_data = {**data, **cert_bundle_to_storage(cert_bundle)}
        await self.hass.async_add_executor_job(self._save_device_config, stored_data)
        return self.async_create_entry(title=f"{name}", data=data)

    async def async_step_auto(
        self,
        user_input: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """Discovery device detail info.

        Returns
        -------
        Config flow result

        """
        # input device exist
        if user_input is not None:
            device_id = user_input[CONF_DEVICE]
            device = self.devices[device_id]
            # set device args with protocol decode data
            # then get subtype from cloud, get v3 device token/key from cloud
            self.found_device = {
                CONF_DEVICE_ID: device_id,
                CONF_TYPE: device.get(CONF_TYPE),
                CONF_PROTOCOL: device.get(CONF_PROTOCOL),
                CONF_IP_ADDRESS: device.get(CONF_IP_ADDRESS),
                CONF_PORT: device.get(CONF_PORT),
                CONF_MODEL: device.get(CONF_MODEL),
                CONF_MANUFACTURER_CODE: normalize_manufacturer_code(
                    device.get(CONF_MANUFACTURER_CODE),
                ),
            }
            if user_input.get(CONF_CLOUD_CONTROL):
                if not self._classic_v3(device):
                    return await self.async_step_auto(error="config_incorrect")
                async with account_lock(self.hass):
                    return await self._async_provision_device(
                        device_id,
                        device,
                        cloud_only=True,
                    )
            storage_device = await self.hass.async_add_executor_job(
                self._load_device_config,
                device_id,
            )
            if device.get("sn_encrypted") and isinstance(storage_device, dict):
                # Preserve non-authentication metadata even when the cached
                # certificate is damaged and must be reprovisioned. Fresh
                # cloud device info below may still override these values.
                self.found_device.update(
                    {
                        CONF_NAME: storage_device.get(CONF_NAME),
                        CONF_SUBTYPE: storage_device.get(CONF_SUBTYPE),
                        CONF_SN8: storage_device.get(CONF_SN8),
                        CONF_MANUFACTURER_CODE: storage_device.get(
                            CONF_MANUFACTURER_CODE,
                        ),
                        CONF_CLOUD_NAME: storage_device.get(CONF_CLOUD_NAME),
                    },
                )
                cert_bundle = cert_bundle_from_storage(storage_device)
                if cert_bundle is not None:
                    return await self._async_add_tls_device(
                        device_id,
                        device,
                        cert_bundle,
                    )
            # device config already exist, load from local json without cloud
            if self._check_storage_device(device, storage_device):
                self.found_device = {
                    CONF_DEVICE_ID: device_id,
                    CONF_TYPE: device.get(CONF_TYPE),
                    CONF_PROTOCOL: device.get(CONF_PROTOCOL),
                    CONF_IP_ADDRESS: device.get(CONF_IP_ADDRESS),
                    CONF_PORT: device.get(CONF_PORT),
                    CONF_MODEL: device.get(CONF_MODEL),
                    CONF_NAME: storage_device.get(CONF_NAME),
                    CONF_SUBTYPE: storage_device.get(CONF_SUBTYPE),
                    CONF_TOKEN: storage_device.get(CONF_TOKEN),
                    CONF_KEY: storage_device.get(CONF_KEY),
                    # Re-adding from the local record (no cloud call): carry the
                    # cloud identity saved on the first add so it is not lost.
                    CONF_SN8: storage_device.get(CONF_SN8),
                    CONF_MANUFACTURER_CODE: (
                        normalize_manufacturer_code(
                            storage_device.get(CONF_MANUFACTURER_CODE),
                        )
                        or self.found_device.get(CONF_MANUFACTURER_CODE)
                    ),
                    CONF_CLOUD_NAME: storage_device.get(CONF_CLOUD_NAME),
                }
                _LOGGER.debug(
                    "Loaded configuration for device %s from storage",
                    device_id,
                )
                return await self.async_step_manually()
            # Finish provisioning before a concurrent account change commits.
            async with account_lock(self.hass):
                return await self._async_provision_device(device_id, device)
        # Keep the failed appliance selected, but always require explicit opt-in.
        selected = self.found_device.get(CONF_DEVICE_ID)
        if selected not in self.available_device:
            selected = next(iter(self.available_device))
        fields: dict[Any, Any] = {
            vol.Required(CONF_DEVICE, default=selected): vol.In(self.available_device),
        }
        login = self.hass.data.get(DOMAIN, {}).get("login_data", {})
        can_relay = _supports_transparent_send(login.get(CONF_SERVER, DEFAULT_CLOUD))
        if can_relay and any(
            self._classic_v3(self.devices.get(key, {})) for key in self.available_device
        ):
            fields[vol.Optional(CONF_CLOUD_CONTROL, default=False)] = bool
        # show available device list in UI
        return self.async_show_form(
            step_id="auto",
            data_schema=vol.Schema(fields),
            errors={"base": error} if error else None,
        )

    @staticmethod
    def _classic_v3(device: dict) -> bool:
        """Identify devices normally provisioned with LAN token/key.

        Returns
        -------
        Whether this is a classic V3 device.

        """
        return device.get(CONF_PROTOCOL) == ProtocolVersion.V3 and not device.get(
            "sn_encrypted",
        )

    async def _add_cloud_only(self, device: dict, login: dict) -> ConfigFlowResult:
        """Require one decoded status reply before persisting a cloud-only entry.

        Returns
        -------
        A validated entry or the discovery form with an error.

        """
        data = self.found_device.copy()
        device_id = data[CONF_DEVICE_ID]
        if device_id in self._lan_failures:
            data["last_lan_error"] = self._lan_failures[device_id]
        name = (
            data.get(CONF_NAME) or self.supports.get(data[CONF_TYPE]) or str(device_id)
        )
        data.update(
            {
                CONF_CLOUD_CONTROL: True,
                CONF_CLOUD_NAME: login[CONF_SERVER],
                CONF_TOKEN: "",
                CONF_KEY: "",
                CONF_NAME: name,
                CONF_MAC: device.get(CONF_MAC),
                CONF_SN: device.get(CONF_SN),
                CONF_SUBTYPE: data.get(CONF_SUBTYPE)
                or device.get("device_subtype")
                or device.get(CONF_SUBTYPE)
                or 0,
            },
        )
        sender = account_cloud_sender(self.hass, device_id, login)
        if sender is None:
            return await self.async_step_auto(error="cannot_connect")
        try:
            appliance = await self.hass.async_add_executor_job(
                device_selector,
                name,
                device_id,
                data[CONF_TYPE],
                data[CONF_IP_ADDRESS],
                data[CONF_PORT],
                "",
                "",
                ProtocolVersion.V3,
                data[CONF_MODEL],
                data[CONF_SUBTYPE],
                "",
                data[CONF_MAC],
                data[CONF_SN],
                data.get(CONF_SN8),
                data.get(CONF_MANUFACTURER_CODE),
                login[CONF_SERVER],
                None,
                sender,
                True,
            )
            if appliance is None:
                return await self.async_step_auto(error="config_incorrect")
            for query in appliance.build_query():
                reply = await sender(bytes(query.serialize()))
                if reply and _has_cloud_status(
                    data[CONF_TYPE],
                    appliance.process_message(reply),
                ):
                    return self.async_create_entry(title=name, data=data)
        except TimeoutError:
            return await self.async_step_auto(error="cloud_query_timeout")
        except (ValueError, IndexError, ClientPayloadError):
            return await self.async_step_auto(error="cloud_invalid_response")
        except (MideaLanError, ClientError, OSError):
            return await self.async_step_auto(error="cloud_query_failed")
        error = (
            sender.query_failure()
            if isinstance(sender, _CloudSender)
            else "cloud_query_failed"
        )
        return await self.async_step_auto(error=error)

    async def _async_provision_device(
        self,
        device_id: int,
        device: dict,
        *,
        cloud_only: bool = False,
    ) -> ConfigFlowResult:
        """Provision against one consistent discovery session.

        Returns
        -------
        The next device configuration step.

        """
        data = self.hass.data[DOMAIN]
        login = data.get("login_data")
        if not login or (cloud_only and data.get("login_mode") != "input"):
            self.cloud = None
            return await self.async_step_login()
        # A previous step may have used a different cached login.
        if self._login_data is not None and self._login_data is not login:
            self.cloud = None
        if self.cloud is None and not await self._check_cloud_login(
            cloud_name=login[CONF_SERVER],
            account=login[CONF_ACCOUNT],
            password=login[CONF_PASSWORD],
            country_code=account_country(
                login[CONF_SERVER],
                login.get(CONF_COUNTRY_CODE),
            ),
        ):
            _LOGGER.debug(
                "Login with cached %s account %s failed in %s server",
                data.get("login_mode"),
                _mask_account(login[CONF_ACCOUNT]),
                login[CONF_SERVER],
            )
            data.pop("login_data", None)
            data.pop("login_mode", None)
            return await self.async_step_login()
        self._login_data = login

        # Get device information and verify account ownership before asking
        # SmartHome/Meiju for credentials that are scoped to that account.
        cloud_name = self._added_with_cloud_name()
        account_binding_required = _is_account_bound_cloud(cloud_name) and (
            device.get(CONF_PROTOCOL) == ProtocolVersion.V3
            or bool(device.get("sn_encrypted"))
        )
        try:
            device_info = await self._get_cloud_device_info(
                device_id,
                account_binding_required=account_binding_required,
            )
        except CloudError:
            _LOGGER.exception(
                "Unable to verify whether the device is present in the "
                "authenticated %s account",
                cloud_name,
            )
            return await self.async_step_auto(error="cloud_api_error")
        if account_binding_required and device_info is None:
            _LOGGER.error(
                "Device is not present in the authenticated %s account; "
                "SmartHome and Meiju require the appliance to be added "
                "to that account before a control token can be retrieved",
                cloud_name,
            )
            return await self.async_step_auto(error="device_not_bound")
        if device_info:
            # Keep stored fallback values when the cloud response is partial.
            cloud_metadata = {
                CONF_NAME: device_info.get("name"),
                CONF_SUBTYPE: device_info.get("model_number"),
                CONF_SN8: device_info.get("sn8"),
                CONF_MANUFACTURER_CODE: normalize_manufacturer_code(
                    device_info.get("manufacturer_code"),
                ),
            }
            self.found_device.update(
                {
                    key: value
                    for key, value in cloud_metadata.items()
                    if value is not None
                },
            )

        if cloud_only:
            if (
                not device_info
                or device_info.get("type", device[CONF_TYPE]) != device[CONF_TYPE]
            ):
                return await self.async_step_auto(error="config_incorrect")
            return await self._add_cloud_only(device, login)

        # TLS (udp_version >= 4) devices use a cloud-issued app certificate
        # instead of a token/key. Provision and persist it during setup, so
        # these devices skip the V3 token/key path entirely.
        if device.get("sn_encrypted"):
            return await self._async_add_tls_device(device_id, device)

        # MUST get a auth passed token/key for v3 device, disable add before pass
        if device.get(CONF_PROTOCOL) == ProtocolVersion.V3:
            keys = await self._check_key_from_cloud(device_id)
            if not keys.get("token") or not keys.get("key"):
                # A preset login cannot retrieve account-bound credentials.
                if (
                    _is_account_bound_cloud(cloud_name)
                    or cloud_name == "Toshiba Iolife"
                    or data["login_mode"] == "preset"
                ):
                    return await self._report_lan_failure(device_id, keys)
                primary = keys
                if not await self._check_cloud_login(force_login=True):
                    self.cloud = None
                    return await self._report_lan_failure(device_id, primary)
                keys = await self._check_key_from_cloud(device_id, default_key=False)
                if not keys.get("token") or not keys.get("key"):
                    self.cloud = None
                    # A second account cannot explain the original account's failure.
                    return await self._report_lan_failure(device_id, primary)
            self._lan_failures.pop(device_id, None)
            # get key pass
            self.found_device[CONF_TOKEN] = keys["token"]
            self.found_device[CONF_KEY] = keys["key"]
            return await self.async_step_manually()
        # v1/v2 device add without token/key
        return await self.async_step_manually()

    async def async_step_manually(
        self,
        user_input: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ConfigFlowResult:
        """Add device with device detail info.

        Returns
        -------
        Config flow result

        """
        if user_input is not None:
            try:
                bytearray.fromhex(user_input[CONF_TOKEN])
                bytearray.fromhex(user_input[CONF_KEY])
            except ValueError:
                return await self.async_step_manually(error="invalid_token")

            device_id = user_input[CONF_DEVICE_ID]
            # check device, discover already done or only manual add
            if len(self.devices) < 1:
                ip = user_input[CONF_IP_ADDRESS]
                # discover device
                self.devices = await self.hass.async_add_executor_job(
                    lambda: discover(list(self.supports.keys()), ip_address=ip),
                )
                # discover result MUST exist
                if len(self.devices) != 1:
                    return await self.async_step_manually(error="invalid_device_ip")
                # check all the input, disable error add
                device_id = next(iter(self.devices.keys()))

                # check if device_id is correctly set for that IP
                if user_input[CONF_DEVICE_ID] != device_id:
                    return await self.async_step_manually(
                        error=f"For ip {ip} the device_id MUST be {device_id}",
                    )

            device = self.devices[device_id]
            if user_input[CONF_IP_ADDRESS] != device.get(CONF_IP_ADDRESS):
                return await self.async_step_manually(
                    error=f"ip_address MUST be {device.get(CONF_IP_ADDRESS)}",
                )
            if user_input[CONF_PROTOCOL] != device.get(CONF_PROTOCOL):
                return await self.async_step_manually(
                    error=f"protocol MUST be {device.get(CONF_PROTOCOL)}",
                )
            # TLS-only devices use cloud certificate provisioning rather than
            # classic V3 token/key authentication. Reuse the auto path so a
            # missing cloud login is requested before provisioning. Keep the
            # manually submitted name across the login and certificate steps.
            if device.get("sn_encrypted"):
                if user_input[CONF_TYPE] != device.get(CONF_TYPE):
                    return await self.async_step_manually(
                        error=f"type MUST be {device.get(CONF_TYPE)}",
                    )
                if user_input[CONF_PORT] != device.get(CONF_PORT):
                    return await self.async_step_manually(
                        error=f"port MUST be {device.get(CONF_PORT)}",
                    )
                self.manual_device_name = user_input[CONF_NAME]
                self.manual_device_model = user_input[CONF_MODEL]
                self.manual_device_subtype = user_input[CONF_SUBTYPE]
                self.available_device = {
                    device_id: f"{device_id} ({self.supports.get(device[CONF_TYPE])})",
                }
                return await self.async_step_auto({CONF_DEVICE: device_id})

            # try to get token/key with preset account
            if user_input[CONF_PROTOCOL] == ProtocolVersion.V3 and (
                len(user_input[CONF_TOKEN]) == 0 or len(user_input[CONF_KEY]) == 0
            ):
                # init cloud with preset account
                result = await self._check_cloud_login()
                if not result:
                    return await self.async_step_manually(
                        error="preset_account",
                    )
                # try to get a passed key
                keys = await self._check_key_from_cloud(int(user_input[CONF_DEVICE_ID]))

                # no available token/key, disable device add
                if not keys.get("token") or not keys.get("key"):
                    _LOGGER.debug(
                        "Can't get a valid token from Midea server for device %s",
                        user_input[CONF_DEVICE_ID],
                    )
                    return await self.async_step_manually(
                        error=keys.get("error", "token_unavailable"),
                    )

                # set token/key from preset account
                user_input[CONF_KEY] = keys["key"]
                user_input[CONF_TOKEN] = keys["token"]

            self.found_device = {
                CONF_DEVICE_ID: user_input[CONF_DEVICE_ID],
                CONF_TYPE: user_input[CONF_TYPE],
                CONF_PROTOCOL: user_input[CONF_PROTOCOL],
                CONF_IP_ADDRESS: user_input[CONF_IP_ADDRESS],
                CONF_PORT: user_input[CONF_PORT],
                CONF_MODEL: user_input[CONF_MODEL],
                CONF_TOKEN: user_input[CONF_TOKEN],
                CONF_KEY: user_input[CONF_KEY],
                # Preserve the cloud identity captured in async_step_auto; the
                # right-hand side reads the previous dict before reassignment, so
                # these survive the reset. The manual-entry path leaves them None.
                CONF_SN8: self.found_device.get(CONF_SN8),
                CONF_MANUFACTURER_CODE: self.found_device.get(CONF_MANUFACTURER_CODE),
                CONF_CLOUD_NAME: self.found_device.get(CONF_CLOUD_NAME),
            }

            # check device connection with all the input
            dm = MideaDevice(
                name="",
                device_id=user_input[CONF_DEVICE_ID],
                device_type=user_input[CONF_TYPE],
                ip_address=user_input[CONF_IP_ADDRESS],
                port=user_input[CONF_PORT],
                token=user_input[CONF_TOKEN],
                key=user_input[CONF_KEY],
                device_protocol=user_input[CONF_PROTOCOL],
                model=user_input[CONF_MODEL],
                subtype=0,
                attributes={},
                # The library checks for V1 legacy login when a serial is available.
                serial_number=device.get(CONF_SN),
            )
            if await self._try_connect_device(dm):
                data = {
                    CONF_NAME: user_input[CONF_NAME],
                    CONF_DEVICE_ID: user_input[CONF_DEVICE_ID],
                    CONF_TYPE: user_input[CONF_TYPE],
                    CONF_PROTOCOL: user_input[CONF_PROTOCOL],
                    CONF_IP_ADDRESS: user_input[CONF_IP_ADDRESS],
                    CONF_PORT: user_input[CONF_PORT],
                    CONF_MODEL: user_input[CONF_MODEL],
                    CONF_SUBTYPE: user_input[CONF_SUBTYPE],
                    CONF_TOKEN: user_input[CONF_TOKEN],
                    CONF_KEY: user_input[CONF_KEY],
                    CONF_MAC: device.get(CONF_MAC),
                    CONF_SN: device.get(CONF_SN),
                    # Cloud-derived identity: sn8/manufacturer_code come from the
                    # cloud device info (async_step_auto), cloud_name records which
                    # cloud account the device was added with.
                    CONF_SN8: self.found_device.get(CONF_SN8),
                    CONF_MANUFACTURER_CODE: self.found_device.get(
                        CONF_MANUFACTURER_CODE,
                    ),
                    CONF_CLOUD_NAME: (
                        self.found_device.get(CONF_CLOUD_NAME)
                        or self._added_with_cloud_name()
                    ),
                }
                # save device json config when adding new device
                await self.hass.async_add_executor_job(self._save_device_config, data)
                # finish add device entry
                return self.async_create_entry(
                    title=f"{user_input[CONF_NAME]}",
                    data=data,
                )
            return await self.async_step_manually(
                error=probe_failure(dm).code,
            )
        protocol = self.found_device.get(CONF_PROTOCOL)
        return self.async_show_form(
            step_id="manually",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME,
                        default=(
                            self.found_device.get(CONF_NAME)
                            if self.found_device.get(CONF_NAME)
                            else self.supports.get(self.found_device.get(CONF_TYPE))
                        ),
                    ): str,
                    vol.Required(
                        CONF_DEVICE_ID,
                        default=self.found_device.get(CONF_DEVICE_ID),
                    ): int,
                    vol.Required(
                        CONF_TYPE,
                        default=(
                            self.found_device.get(CONF_TYPE)
                            if self.found_device.get(CONF_TYPE)
                            else 0xAC
                        ),
                    ): vol.In(self.supports),
                    vol.Required(
                        CONF_IP_ADDRESS,
                        default=self.found_device.get(CONF_IP_ADDRESS),
                    ): str,
                    vol.Required(
                        CONF_PORT,
                        default=(
                            self.found_device.get(CONF_PORT)
                            if self.found_device.get(CONF_PORT)
                            else 6444
                        ),
                    ): int,
                    vol.Required(
                        CONF_PROTOCOL,
                        default=protocol or ProtocolVersion.V3,
                    ): vol.In(
                        [protocol] if protocol else ProtocolVersion,
                    ),
                    vol.Required(
                        CONF_MODEL,
                        default=(
                            self.found_device.get(CONF_MODEL)
                            if self.found_device.get(CONF_MODEL)
                            else "Unknown"
                        ),
                    ): str,
                    vol.Required(
                        CONF_SUBTYPE,
                        default=(
                            self.found_device.get(CONF_SUBTYPE)
                            if self.found_device.get(CONF_SUBTYPE)
                            else 0
                        ),
                    ): int,
                    vol.Optional(
                        CONF_TOKEN,
                        default=(
                            self.found_device.get(CONF_TOKEN)
                            if self.found_device.get(CONF_TOKEN)
                            else ""
                        ),
                    ): str,
                    vol.Optional(
                        CONF_KEY,
                        default=(
                            self.found_device.get(CONF_KEY)
                            if self.found_device.get(CONF_KEY)
                            else ""
                        ),
                    ): str,
                },
            ),
            errors={"base": error} if error else None,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Create the options flow with MideaLanOptionsFlowHandler.

        Returns
        -------
        Config flow options handler

        """
        return MideaLanOptionsFlowHandler(config_entry)


class MideaLanOptionsFlowHandler(OptionsFlow):
    """define an Options Flow Handler to update the options of a config entry."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry
        self._device_type = config_entry.data.get(CONF_TYPE)
        if self._device_type is None:
            self._device_type = 0xAC
        # Stale keys (attributes no longer in MIDEA_DEVICES) are filtered out
        # downstream in async_step_init, where the multi-select defaults are
        # computed as `set(sensors) & set(options)` / `set(switches) & ...` —
        # both `sensors` and `switches` are built only from valid entities. No
        # pruning is needed here; doing it in place mutated the list while
        # iterating (skipping elements) and mutated HA-owned entry state.

    async def _save_verified_account(
        self,
        credentials: dict[str, str],
        revision: object,
    ) -> str | None:
        """Commit verified options unless the stored account changed during login.

        Returns
        -------
        An options error key on failure, otherwise None.

        """
        async with account_lock(self.hass):
            if revision is not self.hass.data[DOMAIN].get("account_revision"):
                return "config_incorrect"
            try:
                await _commit_account(self.hass, credentials)
            except (OSError, HomeAssistantError):
                return "account_storage_error"
        await _reload_cloud_entries(self.hass)
        return None

    async def _save_and_strip_cloud_account(
        self,
        user_input: dict[str, Any],
    ) -> dict[str, Any] | str:
        """Persist entered cloud credentials and strip them from the options.

        Cloud credentials live only in the shared account.json, never in a
        device's entry options: one Midea account per install serves every
        cloud feature. Persisting them to the shared store and dropping the
        credential keys from the entry keeps a single source of truth (no duplicate,
        drifting per-device copies).

        Returns
        -------
        The stripped options or a localized error key.

        """
        account = (user_input.get(CONF_ACCOUNT) or "").strip()
        password = user_input.get(CONF_PASSWORD)
        if password:
            if not account:
                return "login_failed"
            async with account_lock(self.hass):
                revision = self.hass.data[DOMAIN].get("account_revision")
                stored = await self.hass.async_add_executor_job(
                    load_account_credentials,
                    self.hass,
                )
                sent = user_input.get(CONF_SERVER) or DEFAULT_CLOUD
                kept = stored.get(CONF_SERVER)
                same = account == stored.get(CONF_ACCOUNT)
                # Keep the stored report-only server only when THIS device's form
                # could not offer it: a non-E3 device lists just the alias= clouds,
                # so a report server an E1/E3 usage sensor uses is hidden and
                # prefills as DEFAULT_CLOUD. Re-submitting that fallback for the same
                # account must not overwrite it. When the form did offer the stored
                # server (an E3 device lists every cloud), a submitted value —
                # DEFAULT_CLOUD included — is the user's explicit pick, so honor it.
                hidden = bool(kept) and kept not in self._offered_cloud_servers()
                server = kept if same and hidden and sent == DEFAULT_CLOUD else sent
                credentials = {
                    CONF_ACCOUNT: account,
                    CONF_PASSWORD: password,
                    CONF_SERVER: server,
                }
                # A password update can retain the region only for the same login.
                country = (
                    account_country(server, stored.get(CONF_COUNTRY_CODE))
                    if same and server == kept
                    else None
                )
                if country:
                    credentials[CONF_COUNTRY_CODE] = country
            # Test a fresh client outside the lock. Never reuse a previous
            # authenticated session to validate the newly supplied password.
            try:
                client = get_midea_cloud(
                    server,
                    async_get_clientsession(self.hass),
                    account,
                    password,
                    country_code=country,
                )
                if not await client.login():
                    return "login_failed"
            except (ClientError, MideaLanError, TimeoutError):
                return "cannot_connect"
            error = await finish_account_write(
                self._save_verified_account(credentials, revision),
            )
            if error:
                return error
        return {
            key: value
            for key, value in user_input.items()
            if key not in {CONF_ACCOUNT, CONF_PASSWORD, CONF_SERVER, CONF_COUNTRY_CODE}
        }

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Manage the options.

        Returns
        -------
        Config flow result

        """
        if self._device_type == CONF_ACCOUNT:
            return self.async_abort(reason="account_option")
        if user_input is not None:
            options = await self._save_and_strip_cloud_account(user_input)
            if isinstance(options, dict):
                return self.async_create_entry(title="", data=options)
            return self.async_show_form(
                step_id="init",
                data_schema=self.add_suggested_values_to_schema(
                    await self._options_schema(),
                    {k: v for k, v in user_input.items() if k != CONF_PASSWORD},
                ),
                errors={"base": options},
            )
        return self.async_show_form(
            step_id="init",
            data_schema=await self._options_schema(),
        )

    async def _options_schema(self) -> vol.Schema:
        """Build the options form without exposing any saved password.

        Returns
        -------
        The device-specific options schema.

        """
        sensors = {}
        switches = {}
        device_id = self._config_entry.data.get(CONF_DEVICE_ID)
        device = (
            self.hass.data.get(DOMAIN, {}).get(DEVICES, {}).get(device_id)
            if device_id is not None
            else None
        )
        entity_configs = cast(
            "dict",
            MIDEA_DEVICES[cast("int", self._device_type)]["entities"],
        )
        selected_attributes = normalize_entity_options(
            set(self._config_entry.options.get(CONF_SENSORS, []))
            | set(self._config_entry.options.get(CONF_SWITCHES, [])),
            entity_configs,
        )
        for attribute, attribute_config in cast(
            "dict",
            MIDEA_DEVICES[cast("int", self._device_type)]["entities"],
        ).items():
            if not supports_device(
                self._config_entry.data.get(CONF_MODEL),
                self._config_entry.data.get(CONF_SUBTYPE, 0),
                attribute_config,
                self._config_entry.data.get(CONF_MANUFACTURER_CODE),
            ):
                continue
            attribute_name = (
                attribute if isinstance(attribute, str) else attribute.value
            )
            required_attribute = attribute_config.get("required_attribute")
            if (
                required_attribute is not None
                and attribute_name not in selected_attributes
            ):
                if device is None or required_attribute not in device.attributes:
                    continue
                if (
                    not attribute_config.get("offer_before_value")
                    and device.get_attribute(required_attribute) is None
                ):
                    continue
            if attribute_config.get("type") in EXTRA_SENSOR:
                sensors[attribute_name] = attribute_config.get("name")
            elif attribute_config.get(
                "type",
            ) in EXTRA_CONTROL and not attribute_config.get("default"):
                switches[attribute_name] = attribute_config.get("name")
        ip_address = self._config_entry.options.get(CONF_IP_ADDRESS, None)
        if ip_address is None:
            ip_address = self._config_entry.data.get(CONF_IP_ADDRESS, None)
        refresh_interval = self._config_entry.options.get(CONF_REFRESH_INTERVAL, 30)
        extra_sensors = list(
            set(sensors.keys()) & set(self._config_entry.options.get(CONF_SENSORS, [])),
        )
        extra_switches = list(
            set(switches.keys()) & selected_attributes,
        )
        customize = self._config_entry.options.get(CONF_CUSTOMIZE, "")
        data_schema = vol.Schema(
            {
                vol.Required(CONF_IP_ADDRESS, default=ip_address): str,
                vol.Required(CONF_REFRESH_INTERVAL, default=refresh_interval): int,
            },
        )
        if len(sensors) > 0:
            data_schema = data_schema.extend(
                {
                    vol.Required(
                        CONF_SENSORS,
                        default=extra_sensors,
                    ): cv.multi_select(sensors),
                },
            )
        if len(switches) > 0:
            data_schema = data_schema.extend(
                {
                    vol.Required(
                        CONF_SWITCHES,
                        default=extra_switches,
                    ): cv.multi_select(switches),
                },
            )
        data_schema = await self._extend_schema_with_cloud_options(
            data_schema,
            sensors,
        )
        return data_schema.extend(
            {
                vol.Optional(
                    CONF_CUSTOMIZE,
                    default=customize,
                ): str,
            },
        )

    def _offered_cloud_servers(self) -> list[str]:
        """Return the cloud servers this device's options form offers.

        E3 reports and cloud control support all registered services.
        Standalone filter queries still require the signed proxy.

        Returns
        -------
        list[str]
            The server names shown in the CONF_SERVER dropdown.

        """
        if self._device_type == DeviceType.E3:
            return list(SUPPORTED_CLOUDS)
        if self._config_entry.data.get(CONF_TLS) or self._config_entry.data.get(
            CONF_CLOUD_CONTROL,
        ):
            return [
                server
                for server in SUPPORTED_CLOUDS
                if _supports_transparent_send(server)
            ]
        return [
            name
            for name, config in SUPPORTED_CLOUDS.items()
            if "alias=" in str(config.get("api_url", ""))
        ]

    async def _extend_schema_with_cloud_options(
        self,
        data_schema: vol.Schema,
        sensors: dict,
    ) -> vol.Schema:
        """Add the opt-in cloud account and control fields when applicable.

        Optional cloud features use the user's own Midea account, not the local
        device token/key: the E1 filter report, the E3 usage report, and TLS
        cloud control.

        Returns
        -------
        vol.Schema
            The schema, extended with the TLS cloud-control toggle and the
            shared cloud credential fields when the device can use a cloud
            feature. Unchanged for a device with no cloud feature.

        """
        is_tls = bool(self._config_entry.data.get(CONF_TLS))
        # A udp_version >= 4 "TLS" device answers no LAN control frame, so offer
        # an opt-in toggle that drives it over the Midea cloud instead. It is
        # off by default: enabling it routes all of the device's traffic through
        # Midea's servers and needs the user's cloud account.
        if is_tls:
            data_schema = data_schema.extend(
                {
                    vol.Optional(
                        CONF_CLOUD_CONTROL,
                        default=self._config_entry.options.get(
                            CONF_CLOUD_CONTROL,
                            False,
                        ),
                    ): bool,
                },
            )
        # Cloud-only V3 entries use the shared account selected at setup.
        if (
            self._device_type == DeviceType.E3
            or "filter_wash_time" in sensors
            or is_tls
            or self._config_entry.data.get(CONF_CLOUD_CONTROL)
        ):
            cloud_servers = self._offered_cloud_servers()
            # The shared store is the single source of truth, so one account
            # entered for any device prefills here for every other device too.
            stored_creds = await self.hass.async_add_executor_job(
                load_account_credentials,
                self.hass,
            )
            default_account = stored_creds.get(CONF_ACCOUNT) or ""
            selected_cloud = stored_creds.get(CONF_SERVER) or DEFAULT_CLOUD
            if selected_cloud not in cloud_servers:
                selected_cloud = DEFAULT_CLOUD
            data_schema = data_schema.extend(
                {
                    vol.Optional(
                        CONF_ACCOUNT,
                        default=default_account,
                    ): str,
                    # Avoid sending the shared password to the frontend or
                    # restoring stale credentials from an open options form.
                    vol.Optional(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD),
                    ),
                    vol.Optional(
                        CONF_SERVER,
                        default=selected_cloud,
                    ): vol.In(cloud_servers),
                },
            )
        return data_schema
