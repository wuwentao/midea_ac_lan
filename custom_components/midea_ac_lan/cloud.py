"""Coordinators for optional Midea cloud sensors."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from dataclasses import fields
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.json import save_json
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util.json import load_json
from midealan.cloud import (
    AUTH_ERROR_CODES,
    SUPPORTED_CLOUDS,
    MideaAirCloud,
    MideaCloud,
    get_midea_cloud,
    normalize_country_code,
)
from midealan.devices.e1.cloud import E1CloudClient
from midealan.devices.e3.cloud import E3CloudClient, E3DayReport
from midealan.exceptions import CloudError, ElementMissing
from midealan.setup_diagnostics import CloudErrorCode, SetupStage

from .const import (
    ACCOUNT_STORE_FILE,
    CLOUD_ACCOUNT_LOCK,
    CLOUD_CLIENTS,
    CLOUD_CONSUMERS,
    CLOUD_CREDENTIALS,
    CONF_ACCOUNT,
    CONF_CLOUD_CONTROL,
    CONF_CLOUD_NAME,
    CONF_COUNTRY_CODE,
    CONF_SERVER,
    CONF_TLS,
    DEFAULT_CLOUD,
    DOMAIN,
    REGIONAL_CLOUDS,
    STORAGE_PATH,
)

_LOGGER = logging.getLogger(__name__)

# The cloud writes the usage report once a day; polling a few times a day
# picks a new one up shortly after it is published without stressing the
# gateway.
CLOUD_UPDATE_INTERVAL = timedelta(hours=6)
FILTER_UPDATE_INTERVAL = timedelta(hours=1)

# Coroutine factory bound to one appliance: given a serialized device frame it
# returns the decoded cloud reply, or None when the cloud answered nothing.
CloudSendFactory = Callable[[bytes], Coroutine[Any, Any, bytes | None]]


def account_lock(hass: HomeAssistant) -> asyncio.Lock:
    """Get the lock shared by setup and account changes.

    Returns
    -------
    The account lock for this Home Assistant instance.

    """
    data = hass.data.setdefault(DOMAIN, {})
    if CLOUD_ACCOUNT_LOCK not in data:
        data[CLOUD_ACCOUNT_LOCK] = asyncio.Lock()
    return cast("asyncio.Lock", data[CLOUD_ACCOUNT_LOCK])


async def finish_account_write[T](write: Awaitable[T]) -> T:
    """Finish the account transaction, including any reload, before cancelling.

    Executor writes cannot be stopped by cancelling their waiter. Defer even
    repeated cancellations until the write completes, then propagate them.

    Returns
    -------
    The result of the completed operation.

    Raises
    ------
    asyncio.CancelledError
        If the caller was cancelled during the write.

    """
    task = asyncio.ensure_future(write)
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True
    result = task.result()
    if cancelled:
        raise asyncio.CancelledError
    return result


def account_store_path(hass: HomeAssistant) -> str:
    """Return the path of the shared cloud credential file.

    Returns
    -------
    Absolute path to ``.storage/<domain>/account.json``.

    """
    return str(hass.config.path(STORAGE_PATH, ACCOUNT_STORE_FILE))


def remove_account_credentials(hass: HomeAssistant) -> None:
    """Replace credentials with a durable opt-out from legacy migration."""
    path = Path(account_store_path(hass))
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(str(path), {"removed": True}, private=True)


def account_country(server: str | None, value: object) -> str | None:
    """Validate the region for this cloud.

    Returns
    -------
    The app country code or None for Auto, unsupported clouds and stale values.

    """
    if (
        not isinstance(server, str)
        or server not in REGIONAL_CLOUDS
        or not isinstance(value, str)
    ):
        return None
    try:
        return normalize_country_code(value)
    except ValueError:
        return None


def load_account_credentials(hass: HomeAssistant) -> dict[str, Any]:
    """Load the shared cloud credentials. Blocking; call in an executor.

    Returns
    -------
    A mapping with the ``account``/``password``/``server`` keys (values may be
    None or missing), a removal marker, or an empty dict for missing or bad files.

    """
    record_file = Path(account_store_path(hass))
    if not record_file.exists():
        return {}
    try:
        stored = load_json(str(record_file), default={})
    except HomeAssistantError:
        # A hand edit, truncated restore or disk damage can leave the file
        # present but unparsable. HA's load_json wraps both OSError and JSON
        # decode errors as HomeAssistantError, so this one catch covers both;
        # treat the file as absent so cloud setup degrades gracefully instead
        # of raising out of the executor.
        _LOGGER.warning("Ignoring unreadable cloud credential file %s", record_file)
        return {}
    if not isinstance(stored, Mapping):
        return {}
    if stored.get("removed") is True:
        return {"removed": True}
    credentials = {
        CONF_ACCOUNT: stored.get(CONF_ACCOUNT),
        CONF_PASSWORD: stored.get(CONF_PASSWORD),
        CONF_SERVER: stored.get(CONF_SERVER),
    }
    if country := account_country(
        stored.get(CONF_SERVER),
        stored.get(CONF_COUNTRY_CODE),
    ):
        credentials[CONF_COUNTRY_CODE] = country
    return credentials


def save_account_credentials(
    hass: HomeAssistant,
    account: str,
    password: str,
    server: str,
    country_code: str | None = None,
) -> None:
    """Write the shared cloud credentials. Blocking; call in an executor."""
    storage_dir = Path(hass.config.path(STORAGE_PATH))
    storage_dir.mkdir(parents=True, exist_ok=True)
    # The file holds the account password in plaintext, so restrict it to the
    # owner (0o600) instead of save_json's default world-readable 0o644.
    credentials = {CONF_ACCOUNT: account, CONF_PASSWORD: password, CONF_SERVER: server}
    if country := account_country(server, country_code):
        credentials[CONF_COUNTRY_CODE] = country
    save_json(account_store_path(hass), credentials, private=True)


def lift_account_credentials(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> dict[str, Any]:
    """Return the shared credentials, seeding them from legacy entry options.

    Pre-shared-store entries keep their cloud account in ``config_entry.options``
    (written by the E1/E3 options flow). The first setup that finds the shared
    file empty seeds it from such an entry so existing E1/E3 users keep working
    with no reconfiguration; later setups find it populated and leave it alone
    (first non-empty wins, so this is idempotent and collision-safe across the
    concurrent per-entry setups at startup). Blocking; call in an executor.

    Returns
    -------
    The shared credentials mapping (possibly empty when nothing is stored).

    """
    stored = load_account_credentials(hass)
    if stored.get("removed"):
        return {}
    if stored.get(CONF_ACCOUNT) and stored.get(CONF_PASSWORD):
        return stored
    account = config_entry.options.get(CONF_ACCOUNT)
    password = config_entry.options.get(CONF_PASSWORD)
    if account and password:
        server = config_entry.options.get(CONF_SERVER) or DEFAULT_CLOUD
        country = account_country(server, config_entry.options.get(CONF_COUNTRY_CODE))
        save_account_credentials(hass, account, password, server, country)
        credentials = {
            CONF_ACCOUNT: account,
            CONF_PASSWORD: password,
            CONF_SERVER: server,
        }
        if country:
            credentials[CONF_COUNTRY_CODE] = country
        return credentials
    return stored


def resolve_cloud_credentials(
    hass: HomeAssistant,
) -> tuple[str | None, str | None, str]:
    """Resolve the shared cloud credentials without blocking the loop.

    Reads the shared store cached in ``hass.data`` at entry setup (loaded from
    ``account.json``, the single source of truth). The server defaults to the
    report-capable ``DEFAULT_CLOUD`` when nothing is stored.

    Returns
    -------
    ``(account, password, server)``; account/password are None when unset.

    """
    stored: Mapping[str, Any] = {}
    domain_data = hass.data.get(DOMAIN)
    if isinstance(domain_data, Mapping):
        cached = domain_data.get(CLOUD_CREDENTIALS)
        if isinstance(cached, Mapping):
            stored = cached
    account = stored.get(CONF_ACCOUNT)
    password = stored.get(CONF_PASSWORD)
    server = stored.get(CONF_SERVER) or DEFAULT_CLOUD
    return account, password, server


if TYPE_CHECKING:
    from typing import Protocol

    class CloudReportClient[ReportT](Protocol):
        """Read an appliance-specific report using a cloud account."""

        async def async_get_report(self, appliance_id: int) -> ReportT | None:
            """Return the report or None if the server has no data."""
            raise NotImplementedError


class MideaCloudCoordinator[ReportT](DataUpdateCoordinator[ReportT | None]):
    """Fetch an appliance report independently of its LAN connection."""

    # E1's optional cloud login must not delay LAN entity setup, so its first
    # refresh runs as a background task instead of during platform setup.
    prime_in_background: bool = False

    def __init__(  # ruff: ignore[too-many-arguments]
        self,
        hass: HomeAssistant,
        client: "CloudReportClient[ReportT]",
        config_entry: ConfigEntry,
        appliance_id: int,
        device_name: str,
        *,
        update_interval: timedelta = CLOUD_UPDATE_INTERVAL,
    ) -> None:
        """Initialize the cloud usage coordinator."""
        coordinator_args = {
            "name": f"{device_name} cloud usage report",
            "update_interval": update_interval,
            "always_update": False,
        }
        if (MAJOR_VERSION, MINOR_VERSION) >= (2024, 12):
            super().__init__(
                hass,
                _LOGGER,
                config_entry=config_entry,  # type: ignore[call-arg]
                **coordinator_args,
            )
        else:
            super().__init__(hass, _LOGGER, **coordinator_args)
        self._client = client
        self.appliance_id = appliance_id

    async def _async_update_data(self) -> ReportT | None:
        """Fetch and parse the usage report of the appliance.

        Returns
        -------
        ReportT | None
            The parsed report, or None when the cloud holds no report for the
            appliance yet.

        Raises
        ------
        UpdateFailed
            If the cloud could not be reached or answered with an error.

        """
        try:
            return await self._client.async_get_report(self.appliance_id)
        except CloudError as ex:
            raise UpdateFailed(str(ex)) from ex


def create_cloud_coordinator(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_id: str | int,
    device_name: str,
) -> MideaCloudCoordinator[E3DayReport] | None:
    """Create the cloud coordinator from the entry options.

    Returns
    -------
    MideaCloudCoordinator | None
        The coordinator, or None when no Midea cloud account is stored in the
        options.

    """
    # Read the shared store cached in hass.data at setup. DEFAULT_CLOUD is
    # report-capable; an unknown stored server makes E3CloudClient raise
    # CloudError below (logged, sensors skipped), a known but report-incapable
    # one fails later in the coordinator fetch and leaves the sensors
    # unavailable.
    account, password, server = resolve_cloud_credentials(hass)
    if not account or not password:
        return None
    try:
        client = E3CloudClient(
            server,
            async_get_clientsession(hass),
            account=str(account),
            password=str(password),
        )
    except CloudError as ex:
        _LOGGER.warning(
            "Unsupported Midea cloud server %s for the usage report: %s",
            server,
            ex,
        )
        return None
    return MideaCloudCoordinator(
        hass,
        client,
        config_entry,
        int(device_id),
        device_name,
    )


def create_filter_wash_time_coordinator(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_id: str | int,
    device_name: str,
) -> MideaCloudCoordinator[int] | None:
    """Create the opt-in filter coordinator when a personal account is set.

    Returns
    -------
    MideaCloudCoordinator[int] | None
        The coordinator, or None if the user has not entered both credentials
        or the configured cloud cannot provide signed proxy requests.

    """
    account, password, server = resolve_cloud_credentials(hass)
    if not account or not password:
        return None
    try:
        client = E1CloudClient(
            server,
            async_get_clientsession(hass),
            str(account),
            str(password),
        )
    except CloudError as ex:
        _LOGGER.warning(
            "Unsupported Midea cloud server %s for filter wash time: %s",
            server,
            ex,
        )
        return None
    coordinator = MideaCloudCoordinator(
        hass,
        client,
        config_entry,
        int(device_id),
        device_name,
        update_interval=FILTER_UPDATE_INTERVAL,
    )
    coordinator.prime_in_background = True
    return coordinator


# E1 report names that need their own client and startup policy.
_E1_REPORT_FIELDS = frozenset({"filter_wash_time"})

# E3 report names are the value fields of the parsed report: any scalar
# Home Assistant can render as a sensor state, optionally None. Metadata
# such as report_date stays out; reuse the dataclass instead of repeating
# the strings here.
_E3_REPORT_FIELDS = frozenset(
    field.name
    for field in fields(E3DayReport)
    if field.type in {float, int, str, float | None, int | None, str | None}
)

_REPORT_FACTORIES = {
    **dict.fromkeys(_E1_REPORT_FIELDS, create_filter_wash_time_coordinator),
    **dict.fromkeys(_E3_REPORT_FIELDS, create_cloud_coordinator),
}


def track_cloud_consumer(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remember a captured sender or report client until its entry unloads."""
    consumers = hass.data[DOMAIN].setdefault(CLOUD_CONSUMERS, set())
    consumers.add(entry.entry_id)
    entry.async_on_unload(lambda: consumers.discard(entry.entry_id))


def create_cloud_report_coordinator(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_id: str | int,
    device_name: str,
    report: str,
) -> MideaCloudCoordinator[E3DayReport] | MideaCloudCoordinator[int] | None:
    """Create the coordinator for a cloud report kind.

    Device-specific report clients and their startup policy stay in this
    module, so generic platform files only ask for a report by name.

    Returns
    -------
    MideaCloudCoordinator | None
        The coordinator, or None when the report needs an account and none is
        stored in the options.

    Raises
    ------
    ValueError
        If ``report`` is not an E1 or E3 cloud report field.

    """
    factory = _REPORT_FACTORIES.get(report)
    if factory is None:
        msg = f"Unknown Midea cloud report: {report}"
        raise ValueError(msg)
    coordinator = factory(hass, config_entry, device_id, device_name)
    if coordinator is not None:
        track_cloud_consumer(hass, config_entry)
    return coordinator


class _CloudSender:
    """Send one appliance's frames over the Midea cloud transparent channel.

    ``MideaDevice.build_send`` calls this with a serialized frame whenever a
    cloud-only device needs to query or control the appliance; the returned
    coroutine resolves to the decoded cloud reply (or None when the cloud
    answered nothing). ``send_transparent`` needs a logged-in session, so the
    login happens lazily on the device event loop the first time a frame is
    routed here: the cloud-only supervisor's protocol probe retries with
    backoff, so driving the login from the first send keeps config-entry setup
    from blocking on a cloud round-trip and lets a transient login failure
    recover on its own.
    """

    def __init__(self, cloud: MideaCloud, appliance_id: int) -> None:
        """Bind the sender to one cloud session and appliance id."""
        self._cloud = cloud
        self._appliance_id = appliance_id

    def query_failure(self) -> str:
        """Recover the request failure after a silent status probe.

        Returns
        -------
        A translated error key, including a fallback for asynchronous replies.

        """
        return self._cloud.request_failure(
            SetupStage.CLOUD_QUERY,
            CloudErrorCode.CLOUD_QUERY_FAILED,
        ).code

    async def __call__(self, frame: bytes) -> bytes | None:
        """Log in if needed, then transparently send the frame to the cloud.

        Returns
        -------
        The decoded cloud reply, or None when the login failed or the cloud
        returned no synchronous answer. A None return is handled by the
        supervisor exactly like a LAN timeout (the probe retries).

        """
        cloud = cast("Any", self._cloud)
        login_with_backoff = cloud.login_with_backoff
        if not await login_with_backoff():
            return None
        session_generation = getattr(self._cloud, "session_generation", None)
        reply = await self._cloud.send_transparent(self._appliance_id, frame)
        if reply is None and cloud.last_api_code in AUTH_ERROR_CODES:
            # A None reply can mean the cloud rejected the session after login
            # (send_transparent returns None on an auth error), not just an
            # async set with no synchronous answer (business code 1306). Drop
            # the cached login only for an actual auth rejection so the next
            # frame re-authenticates; a healthy session is kept for 1306.
            if session_generation is None:
                cloud.invalidate_login()
            else:
                # ``expected_generation`` is available in the follow-up library
                # fix; keep compatibility with the merged no-argument API.
                cloud.invalidate_login(session_generation)
        return reply


def _supports_transparent_send(server: str) -> bool:
    """Check for a proxy or a direct relay implementation.

    Returns
    -------
    Whether this library supports the selected server.

    """
    config = SUPPORTED_CLOUDS.get(server, {})
    return "alias=" in str(config.get("api_url", "")) or (
        config.get("class_name") in {"MideaAirCloud", "ToshibaIOLife"}
        and hasattr(MideaAirCloud, "enable_cloud_control")
    )


def build_cloud_sender(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_id: int,
) -> CloudSendFactory | None:
    """Bind explicit cloud-only entries or opted-in TLS devices.

    Returns
    -------
    A bound cloud sender when enabled and configured.

    """
    cloud_only = config_entry.data.get(CONF_CLOUD_CONTROL)
    if not cloud_only and not (
        config_entry.data.get(CONF_TLS) and config_entry.options.get(CONF_CLOUD_CONTROL)
    ):
        return None
    account, password, server = resolve_cloud_credentials(hass)
    if not account or not password:
        _LOGGER.error(
            "Cloud control is enabled for device %s but no Midea cloud account "
            "is stored; re-add the device while logged in, or enter the Midea "
            "cloud account in any device's options to populate the shared store",
            device_id,
        )
        return None
    if cloud_only and config_entry.data.get(CONF_CLOUD_NAME) != server:
        _LOGGER.error("Restore the original cloud service for cloud-only control")
        return None
    return account_cloud_sender(hass, device_id, hass.data[DOMAIN][CLOUD_CREDENTIALS])


def account_cloud_sender(
    hass: HomeAssistant,
    device_id: int,
    credentials: Mapping[str, str],
) -> CloudSendFactory | None:
    """Share one relay session across setup probes and runtime queries.

    Returns
    -------
    The bound sender or None if initialization failed.

    """
    server = credentials.get(CONF_SERVER) or DEFAULT_CLOUD
    if not _supports_transparent_send(server):
        return None
    account = credentials[CONF_ACCOUNT]
    password = credentials[CONF_PASSWORD]
    client_store = hass.data.setdefault(DOMAIN, {}).setdefault(CLOUD_CLIENTS, {})
    country = account_country(server, credentials.get(CONF_COUNTRY_CODE))
    client_key = (server, str(account), str(password), country)
    cloud = client_store.get(client_key)
    if cloud is None:
        try:
            cloud = get_midea_cloud(
                server,
                async_get_clientsession(hass),
                str(account),
                str(password),
                country_code=country,
            )
        except (CloudError, ElementMissing):
            _LOGGER.exception(
                "Can't initialize Midea cloud %s for device %s",
                server,
                device_id,
            )
            return None
        if isinstance(cloud, MideaAirCloud):
            # The capability check above also supports older library releases.
            cast("Any", cloud).enable_cloud_control()
        client_store[client_key] = cloud
    return _CloudSender(cloud, device_id)
