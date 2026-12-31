"""Tests for the Midea cloud usage coordinator."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from homeassistant.const import CONF_PASSWORD
from homeassistant.helpers.update_coordinator import UpdateFailed
from midealan.exceptions import CloudError, ElementMissing

from custom_components.midea_ac_lan import cloud as cloud_module
from custom_components.midea_ac_lan.cloud import (
    MideaCloudCoordinator,
    account_store_path,
    build_cloud_sender,
    create_cloud_coordinator,
    create_cloud_report_coordinator,
    lift_account_credentials,
    load_account_credentials,
    remove_account_credentials,
    resolve_cloud_credentials,
    save_account_credentials,
)
from custom_components.midea_ac_lan.const import (
    ACCOUNT_STORE_FILE,
    CLOUD_CLIENTS,
    CLOUD_CREDENTIALS,
    CONF_ACCOUNT,
    CONF_CLOUD_CONTROL,
    CONF_COUNTRY_CODE,
    CONF_SERVER,
    CONF_TLS,
    DEFAULT_CLOUD,
    DOMAIN,
    STORAGE_PATH,
)
from custom_components.midea_ac_lan.midea_devices import MIDEA_DEVICES


def _cache_credentials(
    hass: Mock,
    *,
    account: str | None = "user",
    password: str | None = "secret",  # ruff: ignore[hardcoded-password-default]
    server: str | None = None,
) -> None:
    """Seed hass.data with the shared credentials cached at entry setup."""
    hass.data = {
        DOMAIN: {
            CLOUD_CREDENTIALS: {
                CONF_ACCOUNT: account,
                CONF_PASSWORD: password,
                CONF_SERVER: server,
            },
        },
    }


async def test_coordinator_update_success_and_error() -> None:
    """Return reports and translate library cloud failures for Home Assistant."""
    hass = Mock()
    client = Mock()
    report = object()
    client.async_get_report = AsyncMock(return_value=report)
    coordinator = MideaCloudCoordinator(
        hass,
        client,
        Mock(),
        123,
        "Water heater",
    )

    assert coordinator.appliance_id == 123
    assert await coordinator._async_update_data() is report
    client.async_get_report.assert_awaited_once_with(123)

    client.async_get_report.side_effect = CloudError("offline")
    with pytest.raises(UpdateFailed, match="offline"):
        await coordinator._async_update_data()


@pytest.mark.parametrize(
    ("version", "expects_config_entry"),
    [((2024, 4), False), ((2024, 12), True)],
)
def test_coordinator_version_specific_config_entry(
    version: tuple[int, int],
    expects_config_entry: bool,
) -> None:
    """Pass config_entry only to Home Assistant versions that support it."""
    entry = Mock()
    with (
        patch("custom_components.midea_ac_lan.cloud.MAJOR_VERSION", version[0]),
        patch("custom_components.midea_ac_lan.cloud.MINOR_VERSION", version[1]),
        patch(
            "custom_components.midea_ac_lan.cloud.DataUpdateCoordinator.__init__",
            return_value=None,
        ) as coordinator_init,
    ):
        coordinator = MideaCloudCoordinator(Mock(), Mock(), entry, 123, "Device")

    assert coordinator.appliance_id == 123
    if expects_config_entry:
        assert coordinator_init.call_args.kwargs["config_entry"] is entry
    else:
        assert "config_entry" not in coordinator_init.call_args.kwargs


@pytest.mark.parametrize(
    "options",
    [
        {},
        {CONF_ACCOUNT: "user"},
        {CONF_PASSWORD: "secret"},
        {CONF_ACCOUNT: "", CONF_PASSWORD: "secret"},
    ],
)
def test_create_coordinator_requires_credentials(options: dict[str, str]) -> None:
    """Skip cloud features unless both credentials are stored."""
    entry = Mock(options=options)
    assert create_cloud_coordinator(Mock(), entry, 1, "Device") is None


@pytest.mark.parametrize(
    ("stored_server", "expected_server"),
    [(None, DEFAULT_CLOUD), ("", DEFAULT_CLOUD), ("custom", "custom")],
)
def test_create_coordinator(
    stored_server: str | None,
    expected_server: str,
) -> None:
    """Create a coordinator with the selected server and converted device ID."""
    hass = Mock()
    _cache_credentials(hass, server=stored_server)
    entry = Mock()
    session = object()
    client = Mock()
    with (
        patch(
            "custom_components.midea_ac_lan.cloud.async_get_clientsession",
            return_value=session,
        ),
        patch(
            "custom_components.midea_ac_lan.cloud.E3CloudClient",
            return_value=client,
        ) as client_class,
    ):
        coordinator = create_cloud_coordinator(hass, entry, "42", "Device")

    client_class.assert_called_once_with(
        expected_server,
        session,
        account="user",
        password="secret",  # ruff: ignore[hardcoded-password-func-arg] - test value
    )
    assert coordinator is not None
    assert coordinator.appliance_id == 42


def test_create_coordinator_rejects_unsupported_server() -> None:
    """Skip usage sensors when the library rejects the stored server."""
    hass = Mock()
    _cache_credentials(hass, server="unsupported")
    with (
        patch("custom_components.midea_ac_lan.cloud.async_get_clientsession"),
        patch(
            "custom_components.midea_ac_lan.cloud.E3CloudClient",
            side_effect=CloudError("unsupported"),
        ),
    ):
        assert create_cloud_coordinator(hass, Mock(), 1, "Device") is None


def test_create_cloud_report_coordinator_rejects_unknown_kind() -> None:
    """Fail fast on a malformed device-registry report value."""
    entry = SimpleNamespace(
        options={CONF_ACCOUNT: "user", CONF_PASSWORD: "secret"},
    )
    with pytest.raises(ValueError, match="typo"):
        create_cloud_report_coordinator(Mock(), entry, 1, "Device", "typo")


def test_every_device_cloud_report_has_a_factory() -> None:
    """Keep the factory map in sync with the device registry values."""
    reports = {
        str(config["cloud_report"])
        for device in MIDEA_DEVICES.values()
        for config in cast(
            "dict[str, dict[str, object]]",
            device["entities"],
        ).values()
        if config.get("cloud_report") is not None
    }
    assert reports
    assert "report_date" not in cloud_module._REPORT_FACTORIES
    assert reports <= set(cloud_module._REPORT_FACTORIES)


# --- Shared cloud credential store -----------------------------------------


def _storage_hass(tmp_path: Path) -> Mock:
    """Build a hass mock whose config.path maps under a temporary directory."""
    hass = Mock()
    hass.config.path = lambda *parts: str(Path(tmp_path, *parts))
    hass.data = {}
    return hass


def test_account_store_path(tmp_path: Path) -> None:
    """Resolve the shared credential file under the integration storage dir."""
    hass = _storage_hass(tmp_path)
    assert account_store_path(hass) == str(
        Path(tmp_path, STORAGE_PATH, ACCOUNT_STORE_FILE),
    )


def test_load_account_credentials_absent(tmp_path: Path) -> None:
    """Return an empty mapping when the credential file does not exist."""
    assert load_account_credentials(_storage_hass(tmp_path)) == {}


def test_save_and_load_account_credentials_round_trip(tmp_path: Path) -> None:
    """Persist credentials and read them back verbatim."""
    hass = _storage_hass(tmp_path)
    save_account_credentials(hass, "user@example.com", "secret", "SmartHome")
    assert load_account_credentials(hass) == {
        CONF_ACCOUNT: "user@example.com",
        CONF_PASSWORD: "secret",
        CONF_SERVER: "SmartHome",
    }


def test_country_storage_and_migration(tmp_path: Path) -> None:
    """Restore a legacy country, discard stale values and allow resetting to Auto."""
    hass = _storage_hass(tmp_path)
    entry = Mock(
        options={
            CONF_ACCOUNT: "test",
            CONF_PASSWORD: "example",
            CONF_SERVER: "TSmartLife",
            CONF_COUNTRY_CODE: "tr",
        },
    )
    assert lift_account_credentials(hass, entry)[CONF_COUNTRY_CODE] == "TR"
    assert load_account_credentials(hass)[CONF_COUNTRY_CODE] == "TR"
    save_account_credentials(hass, "test", "example", "TSmartLife", "auto")
    assert CONF_COUNTRY_CODE not in load_account_credentials(hass)
    assert cloud_module.account_country("SmartHome", "invalid") is None
    assert cloud_module.account_country("Midea Air", "TR") is None


def test_save_account_credentials_is_owner_only(tmp_path: Path) -> None:
    """Keep the plaintext-password file off-limits to group and other users."""
    hass = _storage_hass(tmp_path)
    save_account_credentials(hass, "user@example.com", "secret", "SmartHome")
    mode = Path(account_store_path(hass)).stat().st_mode
    # private=True must drop the default 0o644 group/other read bits.
    assert mode & 0o077 == 0


def test_load_account_credentials_malformed(tmp_path: Path) -> None:
    """Ignore a credential file that is valid JSON but not a mapping."""
    hass = _storage_hass(tmp_path)
    record = Path(account_store_path(hass))
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("[1, 2, 3]", encoding="utf-8")
    assert load_account_credentials(hass) == {}


def test_load_account_credentials_unparsable(tmp_path: Path) -> None:
    """Treat an unparsable credential file as absent instead of raising."""
    hass = _storage_hass(tmp_path)
    record = Path(account_store_path(hass))
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("{ not valid json", encoding="utf-8")
    assert load_account_credentials(hass) == {}


def test_removal_prevents_late_migration(tmp_path: Path) -> None:
    """Even after restart, legacy options cannot seed a removed account."""
    remove_account_credentials(_storage_hass(tmp_path))
    hass = _storage_hass(tmp_path)
    entry = Mock(
        options={CONF_ACCOUNT: "old@example.invalid", CONF_PASSWORD: "example"},
    )
    assert lift_account_credentials(hass, entry) == {}
    assert load_account_credentials(hass) == {"removed": True}


def test_lift_account_credentials_prefers_existing_store(tmp_path: Path) -> None:
    """Keep already-stored shared credentials instead of legacy entry options."""
    hass = _storage_hass(tmp_path)
    save_account_credentials(hass, "stored@example.com", "stored-pass", "SmartHome")
    entry = Mock(
        options={CONF_ACCOUNT: "opt@example.com", CONF_PASSWORD: "opt-pass"},
    )
    result = lift_account_credentials(hass, entry)
    assert result[CONF_ACCOUNT] == "stored@example.com"


def test_lift_account_credentials_seeds_from_options(tmp_path: Path) -> None:
    """Seed and persist the shared store from a legacy entry's options."""
    hass = _storage_hass(tmp_path)
    entry = Mock(
        options={
            CONF_ACCOUNT: "opt@example.com",
            CONF_PASSWORD: "opt-pass",
            CONF_SERVER: "美的美居",
        },
    )
    assert lift_account_credentials(hass, entry) == {
        CONF_ACCOUNT: "opt@example.com",
        CONF_PASSWORD: "opt-pass",
        CONF_SERVER: "美的美居",
    }
    # The lifted credentials are persisted for later setups.
    assert load_account_credentials(hass)[CONF_ACCOUNT] == "opt@example.com"


def test_lift_account_credentials_defaults_server(tmp_path: Path) -> None:
    """Default the server to DEFAULT_CLOUD when the legacy options omit it."""
    hass = _storage_hass(tmp_path)
    entry = Mock(
        options={CONF_ACCOUNT: "opt@example.com", CONF_PASSWORD: "opt-pass"},
    )
    assert lift_account_credentials(hass, entry)[CONF_SERVER] == DEFAULT_CLOUD


def test_lift_account_credentials_without_any_source(tmp_path: Path) -> None:
    """Return empty and write nothing when neither store nor options have creds."""
    hass = _storage_hass(tmp_path)
    assert lift_account_credentials(hass, Mock(options={})) == {}
    assert not Path(account_store_path(hass)).exists()


def test_resolve_cloud_credentials_prefers_cached_store() -> None:
    """Read the shared credentials cached in hass.data at setup."""
    hass = Mock()
    hass.data = {
        DOMAIN: {
            CLOUD_CREDENTIALS: {
                CONF_ACCOUNT: "cached",
                CONF_PASSWORD: "cached-pass",
                CONF_SERVER: "美的美居",
            },
        },
    }
    assert resolve_cloud_credentials(hass) == (
        "cached",
        "cached-pass",
        "美的美居",
    )


def test_resolve_cloud_credentials_ignores_non_mapping_cache() -> None:
    """Return the empty defaults when the cached value is not a mapping."""
    hass = Mock()
    hass.data = {DOMAIN: {CLOUD_CREDENTIALS: "garbage"}}
    assert resolve_cloud_credentials(hass) == (
        None,
        None,
        DEFAULT_CLOUD,
    )


def test_resolve_cloud_credentials_defaults_everything() -> None:
    """Return no account and the default server when nothing is stored."""
    hass = Mock()
    hass.data = {}
    assert resolve_cloud_credentials(hass) == (
        None,
        None,
        DEFAULT_CLOUD,
    )


# --- Cloud transparent sender ----------------------------------------------


async def test_cloud_sender_logs_in_once_then_sends() -> None:
    """Log in lazily on the first frame and reuse the session afterwards."""
    cloud = Mock()
    cloud.login_with_backoff = AsyncMock(return_value=True)
    cloud.send_transparent = AsyncMock(return_value=b"reply")
    sender = cloud_module._CloudSender(cloud, 7)
    assert await sender(b"frame-1") == b"reply"
    assert await sender(b"frame-2") == b"reply"
    assert cloud.login_with_backoff.await_count == 2
    assert cloud.send_transparent.await_args_list == [
        call(7, b"frame-1"),
        call(7, b"frame-2"),
    ]


async def test_cloud_sender_returns_none_when_login_fails() -> None:
    """Send nothing when the library login backoff suppresses a retry."""
    cloud = Mock()
    cloud.login_with_backoff = AsyncMock(return_value=False)
    cloud.send_transparent = AsyncMock()
    sender = cloud_module._CloudSender(cloud, 7)
    assert await sender(b"frame") is None
    assert await sender(b"frame") is None
    cloud.send_transparent.assert_not_awaited()
    assert cloud.login_with_backoff.await_count == 2


@pytest.mark.parametrize("auth_code", [40001, 40002, 44001])
async def test_cloud_sender_reauthenticates_after_auth_error(
    auth_code: int,
) -> None:
    """Drop a stale session only when the cloud reports an auth rejection."""
    cloud = Mock()
    cloud.login_with_backoff = AsyncMock(return_value=True)
    cloud.send_transparent = AsyncMock(side_effect=[b"reply", None, b"reply-2"])
    cloud.invalidate_login = Mock()
    cloud.last_api_code = auth_code
    cloud.session_generation = 0
    sender = cloud_module._CloudSender(cloud, 7)
    assert await sender(b"frame-1") == b"reply"
    # A None reply clears the cached login so the next frame re-authenticates.
    assert await sender(b"frame-2") is None
    assert await sender(b"frame-3") == b"reply-2"
    assert cloud.login_with_backoff.await_count == 3
    cloud.invalidate_login.assert_called_once_with(0)
    cloud.send_transparent.assert_has_awaits(
        [call(7, b"frame-1"), call(7, b"frame-2"), call(7, b"frame-3")],
    )
    assert cloud.send_transparent.await_count == 3


async def test_cloud_sender_keeps_session_for_async_send() -> None:
    """Business code 1306 means async delivery, not an expired session."""
    cloud = Mock()
    cloud.login_with_backoff = AsyncMock(return_value=True)
    cloud.send_transparent = AsyncMock(side_effect=[None, b"reply"])
    cloud.invalidate_login = Mock()
    cloud.last_api_code = 1306
    cloud.session_generation = 0
    sender = cloud_module._CloudSender(cloud, 7)
    assert await sender(b"frame-1") is None
    assert await sender(b"frame-2") == b"reply"
    cloud.invalidate_login.assert_not_called()
    cloud.send_transparent.assert_has_awaits(
        [call(7, b"frame-1"), call(7, b"frame-2")],
    )
    assert cloud.login_with_backoff.await_count == 2


async def test_cloud_sender_supports_legacy_invalidation_api() -> None:
    """Use the no-argument invalidation API from the merged library fix."""
    cloud = Mock()
    cloud.login_with_backoff = AsyncMock(return_value=True)
    cloud.send_transparent = AsyncMock(return_value=None)
    cloud.invalidate_login = Mock()
    cloud.last_api_code = 40001
    del cloud.session_generation
    sender = cloud_module._CloudSender(cloud, 7)
    assert await sender(b"frame") is None
    cloud.invalidate_login.assert_called_once_with()
    cloud.send_transparent.assert_awaited_once_with(7, b"frame")


async def test_cloud_sender_delegates_concurrent_login_backoff() -> None:
    """Delegate concurrent authentication serialization to the library cloud."""
    cloud = Mock()
    logins = 0

    async def login() -> bool:
        nonlocal logins
        logins += 1
        await asyncio.sleep(0)  # yield so the second caller blocks on the lock
        return True

    cloud.login_with_backoff = login
    cloud.send_transparent = AsyncMock(return_value=b"reply")
    sender = cloud_module._CloudSender(cloud, 7)

    results = await asyncio.gather(sender(b"a"), sender(b"b"))

    # gather is typed as a tuple but returns a list at runtime; coerce so the
    # strict-mypy comparison-overlap check sees list == list.
    assert list(results) == [b"reply", b"reply"]
    assert logins == 2


@pytest.mark.parametrize(
    ("server", "expected"),
    [
        (DEFAULT_CLOUD, True),
        ("美的美居", True),
        ("NetHome Plus", True),
        ("unknown-cloud", False),
    ],
)
@patch.object(
    cloud_module.MideaAirCloud,
    "enable_cloud_control",
    new=Mock(),
    create=True,
)
def test_supports_transparent_send(server: str, expected: bool) -> None:
    """Report transparent-control support for proxy and direct clouds."""
    assert cloud_module._supports_transparent_send(server) is expected


# --- build_cloud_sender ----------------------------------------------------


def test_build_cloud_sender_skips_non_tls_device() -> None:
    """Leave a non-TLS device on its LAN path."""
    entry = Mock(data={}, options={CONF_CLOUD_CONTROL: True})
    assert build_cloud_sender(Mock(), entry, 1) is None


def test_build_cloud_sender_skips_when_cloud_control_disabled() -> None:
    """Do not route a TLS device over the cloud unless the option is enabled."""
    entry = Mock(data={CONF_TLS: True}, options={})
    assert build_cloud_sender(Mock(), entry, 1) is None


def test_build_cloud_sender_requires_credentials() -> None:
    """Refuse to build a sender when no cloud account is stored."""
    hass = Mock()
    hass.data = {}
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    assert build_cloud_sender(hass, entry, 1) is None


def test_build_cloud_sender_builds_sender_for_alias_cloud() -> None:
    """Build a bound sender for a TLS device with alias-cloud credentials."""
    hass = Mock()
    _cache_credentials(hass, server=DEFAULT_CLOUD)
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    cloud = Mock()
    with (
        patch(
            "custom_components.midea_ac_lan.cloud.async_get_clientsession",
            return_value=object(),
        ),
        patch(
            "custom_components.midea_ac_lan.cloud.get_midea_cloud",
            return_value=cloud,
        ) as get_cloud,
    ):
        sender = build_cloud_sender(hass, entry, 7)
    assert isinstance(sender, cloud_module._CloudSender)
    assert sender._cloud is cloud
    assert sender._appliance_id == 7
    assert get_cloud.call_args.args[0] == DEFAULT_CLOUD


def test_cloud_sender_separates_account_regions() -> None:
    """A changed region must not reuse the previous relay session."""
    hass = Mock()
    _cache_credentials(hass, server="SmartHome")
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    with (
        patch.object(cloud_module, "async_get_clientsession"),
        patch.object(cloud_module, "get_midea_cloud") as factory,
    ):
        for code in ("TR", "DE", "auto"):
            hass.data[DOMAIN][CLOUD_CREDENTIALS][CONF_COUNTRY_CODE] = code
            assert build_cloud_sender(hass, entry, 7)
    assert [item.kwargs["country_code"] for item in factory.call_args_list] == [
        "TR",
        "DE",
        None,
    ]


def test_build_cloud_sender_reuses_shared_cloud_client() -> None:
    """Share one login/backoff state across appliances using one account."""
    hass = Mock()
    _cache_credentials(hass, server=DEFAULT_CLOUD)
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    cloud = Mock()
    with (
        patch(
            "custom_components.midea_ac_lan.cloud.async_get_clientsession",
            return_value=object(),
        ),
        patch(
            "custom_components.midea_ac_lan.cloud.get_midea_cloud",
            return_value=cloud,
        ) as get_cloud,
    ):
        first = build_cloud_sender(hass, entry, 7)
        second = build_cloud_sender(hass, entry, 8)
    assert isinstance(first, cloud_module._CloudSender)
    assert isinstance(second, cloud_module._CloudSender)
    assert first._cloud is second._cloud is cloud
    get_cloud.assert_called_once()
    assert len(hass.data[DOMAIN][CLOUD_CLIENTS]) == 1


@patch.object(
    cloud_module.MideaAirCloud,
    "enable_cloud_control",
    new=Mock(),
    create=True,
)
def test_build_cloud_sender_keeps_direct_cloud() -> None:
    """Never send an account to a different cloud service."""
    hass = Mock()
    _cache_credentials(hass, server="NetHome Plus")
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    with (
        patch(
            "custom_components.midea_ac_lan.cloud.async_get_clientsession",
            return_value=object(),
        ),
        patch(
            "custom_components.midea_ac_lan.cloud.get_midea_cloud",
            return_value=Mock(),
        ) as get_cloud,
    ):
        sender = build_cloud_sender(hass, entry, 7)
    assert sender is not None
    assert get_cloud.call_args.args[0] == "NetHome Plus"


@pytest.mark.parametrize("error", [CloudError("bad"), ElementMissing("missing")])
def test_build_cloud_sender_handles_cloud_init_failure(error: Exception) -> None:
    """Return None when the library cannot initialize the cloud session."""
    hass = Mock()
    _cache_credentials(hass, server=DEFAULT_CLOUD)
    entry = Mock(data={CONF_TLS: True}, options={CONF_CLOUD_CONTROL: True})
    with (
        patch(
            "custom_components.midea_ac_lan.cloud.async_get_clientsession",
            return_value=object(),
        ),
        patch(
            "custom_components.midea_ac_lan.cloud.get_midea_cloud",
            side_effect=error,
        ),
    ):
        assert build_cloud_sender(hass, entry, 7) is None


@patch.object(
    cloud_module.MideaAirCloud,
    "enable_cloud_control",
    new=Mock(),
    create=True,
)
def test_direct_sender_never_switches_services() -> None:
    """Fail closed for unavailable or mismatched services."""
    hass = Mock()
    _cache_credentials(hass, server="Toshiba Iolife")
    data = {CONF_CLOUD_CONTROL: True, cloud_module.CONF_CLOUD_NAME: "SmartHome"}
    entry = Mock(data=data, options={})
    assert build_cloud_sender(hass, entry, 1) is None
    data[cloud_module.CONF_CLOUD_NAME] = "Toshiba Iolife"
    with patch.object(cloud_module, "async_get_clientsession", return_value=Mock()):
        assert build_cloud_sender(hass, entry, 1) is not None
    assert cloud_module.account_cloud_sender(hass, 1, {CONF_SERVER: "unknown"}) is None
