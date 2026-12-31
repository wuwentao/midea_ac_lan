"""Tests for device configuration and options flows."""

# mypy: disable-error-code="method-assign"

import asyncio
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
import voluptuous as vol
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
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
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from midealan.cloud import COUNTRY_CODES, SUPPORTED_CLOUDS
from midealan.device import DeviceType, ProtocolVersion
from midealan.diagnostics import ConnectionErrorCode
from midealan.exceptions import CloudError
from midealan.message import MessageBase, MessageType, encode_toshiba_frame
from midealan.setup_diagnostics import (
    CloudErrorCode,
    SetupFailure,
    SetupStage,
)

from custom_components import midea_ac_lan
from custom_components.midea_ac_lan import cloud, config_flow
from custom_components.midea_ac_lan.config_flow import (
    MideaLanConfigFlow,
    MideaLanOptionsFlowHandler,
)
from custom_components.midea_ac_lan.const import (
    CLOUD_CLIENTS,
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
)

from .ha import MockConfigEntry

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable

DEVICE_ID = 123456


@pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "switch_platform",
)
async def test_flow_manager_creates_manual_entry(hass: HomeAssistant) -> None:
    """Create an entry through Home Assistant's config flow manager."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"action": "manually"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "manually"

    with (
        patch(
            "custom_components.midea_ac_lan.config_flow.discover",
            return_value={DEVICE_ID: discovered_device()},
        ),
        patch.object(
            MideaLanConfigFlow,
            "_try_connect_device",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch.object(MideaLanConfigFlow, "_save_device_config"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=manual_input(),
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Appliance"
    assert result["data"][CONF_DEVICE_ID] == DEVICE_ID
    assert result["data"][CONF_MAC] == "aabbccddeeff"


def make_flow() -> MideaLanConfigFlow:
    """Create a config flow with lightweight Home Assistant state."""
    flow = MideaLanConfigFlow()
    flow.hass = Mock()
    flow.hass.data = {}
    flow.hass.config_entries.async_entries.return_value = []
    flow.hass.async_add_executor_job = AsyncMock()
    return flow


def discovered_device(
    *,
    protocol: ProtocolVersion = ProtocolVersion.V2,
    device_type: int = 0xAC,
) -> dict[str, object]:
    """Return a representative discovery result."""
    return {
        CONF_TYPE: device_type,
        CONF_PROTOCOL: protocol,
        CONF_IP_ADDRESS: "192.0.2.10",
        CONF_PORT: 6444,
        CONF_MODEL: "MODEL",
        CONF_MAC: "aabbccddeeff",
        CONF_SN: "00000000000000000000000000000000",
    }


def manual_input(
    *,
    protocol: ProtocolVersion = ProtocolVersion.V2,
    token: str = "",
    key: str = "",
) -> dict[str, object]:
    """Return valid manual-step input."""
    return {
        CONF_NAME: "Appliance",
        CONF_DEVICE_ID: DEVICE_ID,
        CONF_TYPE: 0xAC,
        CONF_PROTOCOL: protocol,
        CONF_IP_ADDRESS: "192.0.2.10",
        CONF_PORT: 6444,
        CONF_MODEL: "MODEL",
        CONF_SUBTYPE: 1,
        CONF_TOKEN: token,
        CONF_KEY: key,
    }


def test_init_and_cloud_name() -> None:
    """Sort supported devices and resolve cached or preset cloud names."""
    flow = make_flow()
    assert flow.supports
    assert list(flow.supports.values()) == sorted(flow.supports.values())
    assert flow._added_with_cloud_name() == DEFAULT_CLOUD
    flow.hass.data = {DOMAIN: {"login_data": {CONF_SERVER: "custom"}}}
    assert flow._added_with_cloud_name() == "custom"
    flow.hass.data[DOMAIN]["login_data"][CONF_SERVER] = ""
    assert flow._added_with_cloud_name() == DEFAULT_CLOUD


def test_save_and_load_device_config(tmp_path: Path) -> None:
    """Create storage directories, save records, and load existing or missing data."""
    flow = make_flow()
    flow.hass.config.path.side_effect = lambda *parts: str(tmp_path.joinpath(*parts))
    data = {CONF_DEVICE_ID: DEVICE_ID, CONF_NAME: "Appliance"}
    with patch("custom_components.midea_ac_lan.config_flow.save_json") as save:
        flow._save_device_config(data)
    record = tmp_path / ".storage" / DOMAIN / f"{DEVICE_ID}.json"
    assert record.parent.is_dir()
    save.assert_called_once_with(str(record), data)

    record.write_text('{"name": "Appliance"}', encoding="utf-8")
    assert flow._load_device_config(DEVICE_ID) == {"name": "Appliance"}
    assert flow._load_device_config("missing") == {}


@pytest.mark.parametrize(
    ("device", "stored", "expected"),
    [
        ({CONF_PROTOCOL: ProtocolVersion.V2}, {}, False),
        ({CONF_PROTOCOL: ProtocolVersion.V2}, {CONF_SUBTYPE: 1}, True),
        (
            {CONF_PROTOCOL: ProtocolVersion.V3},
            {CONF_SUBTYPE: 1, CONF_TOKEN: None, CONF_KEY: "key"},
            False,
        ),
        (
            {CONF_PROTOCOL: ProtocolVersion.V3},
            {CONF_SUBTYPE: 1, CONF_TOKEN: "token", CONF_KEY: None},
            False,
        ),
        (
            {CONF_PROTOCOL: ProtocolVersion.V3},
            {CONF_SUBTYPE: 1, CONF_TOKEN: "token", CONF_KEY: "key"},
            True,
        ),
        (
            {CONF_PROTOCOL: ProtocolVersion.V3, "sn_encrypted": True},
            {CONF_SUBTYPE: 1, CONF_TOKEN: "stale", CONF_KEY: "stale"},
            False,
        ),
    ],
)
def test_check_storage_device(
    device: dict[str, object],
    stored: dict[str, object],
    expected: bool,
) -> None:
    """Require classic records to have a subtype and V3 credentials."""
    assert MideaLanConfigFlow._check_storage_device(device, stored) is expected


def test_already_configured() -> None:
    """Match current entries by normalized device ID or IP address."""
    flow = make_flow()
    flow._async_current_entries = Mock(
        return_value=[
            SimpleNamespace(
                data={CONF_DEVICE_ID: "one", CONF_IP_ADDRESS: "192.0.2.1"},
            ),
            SimpleNamespace(
                data={CONF_DEVICE_ID: DEVICE_ID, CONF_IP_ADDRESS: "192.0.2.2"},
            ),
        ],
    )
    assert flow._already_configured("one", "other")
    assert flow._already_configured("other", "192.0.2.1")
    assert flow._already_configured(str(DEVICE_ID), "other")
    assert not flow._already_configured("other", "other")


@pytest.mark.parametrize(
    ("action", "target"),
    [
        ("discovery", "async_step_discovery"),
        ("manually", "async_step_manually"),
        ("cache", "async_step_cache"),
        ("list", "async_step_list"),
    ],
)
async def test_user_routes_actions(action: str, target: str) -> None:
    """Route each user action to its next flow step."""
    flow = make_flow()
    if action == "manually":
        flow.found_device = {
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_CLOUD_NAME: "SmartHome",
        }
    step = AsyncMock(return_value=target)
    setattr(flow, target, step)
    assert await flow.async_step_user({"action": action}) == target
    step.assert_awaited_once_with()
    if action == "manually":
        assert flow.found_device == {}


async def test_user_and_cache_forms() -> None:
    """Show initial/cache forms and clear cached login state on confirmation."""
    flow = make_flow()
    form = await flow.async_step_user(error="problem")
    assert form["type"].value == "form"
    assert form["errors"] == {"base": "problem"}
    cache_form = await flow.async_step_cache(error="problem")
    assert cache_form["step_id"] == "cache"
    flow.hass.data = {
        DOMAIN: {
            "login_data": {CONF_SERVER: DEFAULT_CLOUD},
            "login_mode": "input",
        },
    }
    flow.async_step_user = AsyncMock(return_value="user")
    assert await flow.async_step_cache({"action": "remove"}) == "user"
    assert not {"login_data", "login_mode"} & flow.hass.data[DOMAIN].keys()
    flow.hass.data = {}
    assert await flow.async_step_cache({"action": "remove"}) == "user"


@pytest.mark.usefixtures("enable_integration")
async def test_manage_shared_account(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Edit and forget a shared login through HA without creating a device."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    path = Path(cloud.account_store_path(hass))
    await hass.async_add_executor_job(
        config_flow.save_account_credentials,
        hass,
        "old@example.invalid",
        "old",
        "SmartHome",
    )
    device = path.with_name("123456.json")
    await hass.async_add_executor_job(device.write_bytes, b"{}")
    original = await hass.async_add_executor_job(path.read_bytes)
    data = hass.data.setdefault(DOMAIN, {})
    cached = {"login_mode": "input", "login_data": {}, CLOUD_CLIENTS: {"old": Mock()}}
    data.update(cached)
    manager = hass.config_entries.flow
    start = await manager.async_init(DOMAIN, context={"source": SOURCE_USER})
    flow_id = start["flow_id"]
    form = await manager.async_configure(flow_id, {"action": "cloud_account"})
    assert form["step_id"] == "cloud_account"
    schema = form["data_schema"]
    with pytest.raises(vol.Invalid):
        schema({})
    with pytest.raises(vol.Invalid):
        schema({CONF_SERVER: "skip", CONF_PASSWORD: "unused"})
    assert schema({CONF_PASSWORD: "replacement"})[CONF_ACCOUNT] == "old@example.invalid"
    submitted = {
        CONF_ACCOUNT: "new@example.invalid",
        CONF_PASSWORD: "replacement",
        CONF_SERVER: "美的美居",
    }
    login = AsyncMock(side_effect=[False, TimeoutError, True])
    monkeypatch.setattr(MideaLanConfigFlow, "_check_cloud_login", login)
    for error in ("login_failed", "cannot_connect"):
        retry = await manager.async_configure(flow_id, submitted)
        assert retry["errors"] == {"base": error}
        assert await hass.async_add_executor_job(path.read_bytes) == original
        assert all(data[key] is value for key, value in cached.items())
        with pytest.raises(vol.Invalid):
            retry["data_schema"]({})
    result = await manager.async_configure(flow_id, submitted)
    assert result["reason"] == "account_saved"
    login.assert_awaited_with(
        "美的美居",
        "new@example.invalid",
        "replacement",
        force_login=True,
        country_code=None,
    )
    assert data[CLOUD_CREDENTIALS] == submitted
    assert not cached.keys() & data.keys()
    assert (
        await hass.async_add_executor_job(config_flow.load_account_credentials, hass)
        == submitted
    )

    start = await manager.async_init(DOMAIN, context={"source": SOURCE_USER})
    flow_id = start["flow_id"]
    confirm = await manager.async_configure(flow_id, {"action": "remove_account"})
    assert confirm["step_id"] == "remove_account"
    assert await hass.async_add_executor_job(path.exists)
    data.update(cached)
    result = await manager.async_configure(flow_id, {})
    assert result["reason"] == "account_removed"
    assert await hass.async_add_executor_job(cloud.load_account_credentials, hass) == {
        "removed": True,
    }
    assert await hass.async_add_executor_job(device.read_bytes) == b"{}"
    assert not data[CLOUD_CREDENTIALS]
    assert not cached.keys() & data.keys()
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_shared_account_blank_and_storage_errors() -> None:
    """Reject empty credentials and leave the cache intact when storage fails."""
    flow = make_flow()
    flow._check_cloud_login = AsyncMock(return_value=True)
    flow.hass.async_add_executor_job.return_value = {CONF_SERVER: "unsupported"}
    form = await flow.async_step_cloud_account()
    assert form["data_schema"]({CONF_PASSWORD: "unused"})[CONF_SERVER] == DEFAULT_CLOUD
    submitted = {
        CONF_ACCOUNT: "  ",
        CONF_PASSWORD: "example",
        CONF_SERVER: DEFAULT_CLOUD,
    }
    result = await flow.async_step_cloud_account(submitted)
    assert result["errors"] == {"base": "login_failed"}
    flow._check_cloud_login.assert_not_awaited()
    flow.hass.data[DOMAIN] = {"login_mode": "input"}
    lock = config_flow.account_lock(flow.hass)
    original = flow.hass.data[DOMAIN].copy()
    flow.hass.config.path.return_value = "unused"
    flow.hass.async_add_executor_job.side_effect = [HomeAssistantError, PermissionError]
    result = await flow.async_step_cloud_account({**submitted, CONF_ACCOUNT: "tester"})
    assert result["step_id"] == "region"
    result = await flow.async_step_region({CONF_COUNTRY_CODE: "auto"})
    assert result["reason"] == "account_storage_error"
    removed = await flow.async_step_remove_account({})
    assert removed["reason"] == "account_storage_error"
    assert flow.hass.data[DOMAIN] == original
    assert not lock.locked()


async def test_cancelled_removal_reloads_after_unlock() -> None:
    """Cancellation during the write must not leave the old sender active."""
    flow = make_flow()
    started = asyncio.Event()
    resume = asyncio.Event()

    async def delayed_write(*_args: object) -> None:
        started.set()
        await resume.wait()

    async def reload_entries(hass: HomeAssistant) -> bool:
        assert not cloud.account_lock(hass).locked()
        return True

    flow.hass.async_add_executor_job.side_effect = delayed_write
    with patch.object(
        config_flow,
        "_reload_cloud_entries",
        side_effect=reload_entries,
    ) as reload_mock:
        removal = asyncio.create_task(flow.async_step_remove_account({}))
        await asyncio.wait_for(started.wait(), timeout=5)
        removal.cancel()
        resume.set()
        with pytest.raises(asyncio.CancelledError):
            await removal
        reload_mock.assert_awaited_once_with(flow.hass)


async def test_account_validation_superseded_by_removal() -> None:
    """A pending login must not restore an account removed by another flow."""
    flow = make_flow()
    flow.hass.async_add_executor_job.return_value = {}

    async def delayed_login(*_args: object, **_kwargs: object) -> bool:
        await flow.async_step_remove_account({})
        return True

    flow._check_cloud_login = AsyncMock(side_effect=delayed_login)
    form = await flow.async_step_cloud_account(
        {
            CONF_ACCOUNT: "old@example.invalid",
            CONF_PASSWORD: "example",
            CONF_SERVER: DEFAULT_CLOUD,
        },
    )
    assert form["step_id"] == "region"
    form = await flow.async_step_region({CONF_COUNTRY_CODE: "auto"})
    assert form["step_id"] == "cloud_account"
    assert flow.cloud is None
    assert not flow.hass.data[DOMAIN][CLOUD_CREDENTIALS]
    assert flow.hass.async_add_executor_job.await_args_list == [
        call(cloud.remove_account_credentials, flow.hass),
        call(cloud.load_account_credentials, flow.hass),
    ]


async def test_cancelled_migration_cannot_restore_removed_account(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Hold the migration worker just before writing, then cancel its caller."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    started = asyncio.Event()
    resume = Event()
    save = cloud.save_account_credentials

    def delayed_save(
        instance: HomeAssistant,
        account: str,
        password: str,
        server: str,
        country: str | None,
    ) -> None:
        hass.loop.call_soon_threadsafe(started.set)
        assert resume.wait(timeout=10)
        save(instance, account, password, server, country)

    monkeypatch.setattr(cloud, "save_account_credentials", delayed_save)
    entry = Mock(
        options={CONF_ACCOUNT: "old@example.invalid", CONF_PASSWORD: "example"},
    )
    flow = MideaLanConfigFlow()
    flow.hass = hass
    migration = hass.async_create_task(
        midea_ac_lan._migrate_cloud_credentials(hass, entry, advance_version=True),
    )
    await asyncio.wait_for(started.wait(), timeout=5)
    migration.cancel()
    removal = hass.async_create_task(flow.async_step_remove_account({}))
    try:
        await asyncio.sleep(0)
        assert cloud.account_lock(hass).locked()
        assert not migration.done()
    finally:
        resume.set()
    with pytest.raises(asyncio.CancelledError):
        await migration
    assert (await removal)["reason"] == "account_removed"
    assert await hass.async_add_executor_job(cloud.load_account_credentials, hass) == {
        "removed": True,
    }


@pytest.fixture
def options_login(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Verify options with an isolated, offline login client."""
    login = AsyncMock(return_value=True)
    monkeypatch.setattr(config_flow, "async_get_clientsession", Mock())
    monkeypatch.setattr(
        config_flow,
        "get_midea_cloud",
        Mock(return_value=Mock(login=login)),
    )
    return login


@pytest.mark.usefixtures("options_login")
@pytest.mark.parametrize("operation", ["save", "setup", "options"])
async def test_shared_account_remove_during_io(operation: str) -> None:
    """A delayed save or setup read must not republish a removed account."""
    flow = make_flow()
    flow.hass.config.path.return_value = "unused"
    flow._check_cloud_login = AsyncMock(return_value=True)
    removal = MideaLanConfigFlow()
    removal.hass = flow.hass
    credentials = {
        CONF_ACCOUNT: "old@example.invalid",
        CONF_PASSWORD: "example",
        CONF_SERVER: DEFAULT_CLOUD,
    }
    stored = credentials.copy() if operation == "setup" else {}

    async def execute(job: object, *_args: object) -> dict[str, str] | None:
        """Yield after the first disk operation but before returning its result."""
        if job is config_flow.save_account_credentials:
            stored.update(credentials)
        elif job is not config_flow.load_account_credentials:
            stored.clear()
            return None
        snapshot = stored.copy()
        await asyncio.sleep(0)
        return snapshot

    flow.hass.async_add_executor_job.side_effect = execute
    first: Awaitable[object]
    if operation == "options":
        handler = MideaLanOptionsFlowHandler(Mock(data={CONF_TYPE: DeviceType.AC}))
        handler.hass = flow.hass
        first = handler._save_and_strip_cloud_account(credentials)
    elif operation == "save":
        await flow.async_step_cloud_account(credentials)
        first = flow.async_step_region({CONF_COUNTRY_CODE: "auto"})
    else:
        first = midea_ac_lan._prepare_cloud_control(flow.hass, Mock(data={}), DEVICE_ID)
    _, result = await asyncio.gather(first, removal.async_step_remove_account({}))
    assert result["reason"] == "account_removed"
    assert not stored
    assert flow.hass.data[DOMAIN][CLOUD_CREDENTIALS] == stored


@pytest.mark.usefixtures("enable_integration", "switch_platform")
@pytest.mark.parametrize("keep_control", [True, False])
async def test_shared_account_changes_during_setup(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device_selector: Mock,
    mock_device: Mock,
    keep_control: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retire an already captured TLS sender once setup finishes."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_TLS: True},
        options={CONF_CLOUD_CONTROL: True},
    )
    await hass.async_add_executor_job(
        config_flow.save_account_credentials,
        hass,
        "old@example.invalid",
        "example",
        DEFAULT_CLOUD,
    )
    flow = MideaLanConfigFlow()
    flow.hass = hass

    async def remove_during_open() -> None:
        """Change the account between sender creation and platform forwarding."""
        if mock_device.open.await_count == 1:
            assert config_entry.state is ConfigEntryState.SETUP_IN_PROGRESS
            hass.config_entries.async_update_entry(
                config_entry,
                options={CONF_CLOUD_CONTROL: keep_control},
            )
            # Both changes affect the same pending sender. Rebuild it only once.
            saved = await flow._async_apply_account(
                {
                    CONF_ACCOUNT: "new@example.invalid",
                    CONF_PASSWORD: "replacement",
                    CONF_SERVER: DEFAULT_CLOUD,
                },
            )
            assert saved["reason"] == "account_saved"
            result = await flow.async_step_remove_account({})
            assert result["reason"] == "account_removed"
            hass.config_entries.async_update_entry(config_entry, title="Updated")

    mock_device.open.side_effect = remove_during_open
    with (
        patch.object(midea_ac_lan, "_load_tls_cert"),
        patch("custom_components.midea_ac_lan.cloud.async_get_clientsession"),
        patch("custom_components.midea_ac_lan.cloud.get_midea_cloud"),
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    cloud_modes = [item.args[-1] for item in mock_device_selector.call_args_list]
    assert cloud_modes == [True, False]
    assert not hass.data[DOMAIN][config_flow.CLOUD_CONSUMERS]


@pytest.mark.parametrize("active", [True, False])
async def test_deferred_reload_outcome(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    active: bool,
) -> None:
    """Skip unloaded entries and surface delayed reload failures to operators."""
    ready = asyncio.Event()
    ready.set()
    hass.data[DOMAIN] = {config_flow.SETUP_COMPLETE: ready}
    entry = Mock(
        entry_id="example",
        disabled_by=None,
        state=ConfigEntryState.LOADED if active else ConfigEntryState.NOT_LOADED,
    )
    with (
        patch.object(config_flow, "async_dispatcher_connect") as connect,
        patch.object(
            hass.config_entries,
            "async_reload",
            return_value=False,
        ) as reload_entry,
    ):
        config_flow._reload_after_setup(hass, entry)
        connect.call_args.args[-1](None, entry)
        await hass.async_block_till_done()
    assert reload_entry.await_count == int(active)
    assert ("could not reload" in caplog.text) is active


async def test_shared_account_reloads_only_cloud_users() -> None:
    """Refresh cloud consumers, including after an earlier entry failed to reload."""
    flow = make_flow()
    flow.hass.config.path.return_value = "unused"
    entries = [
        SimpleNamespace(
            entry_id=name,
            state=state,
            disabled_by="user" if name == "disabled" else None,
            data={CONF_TYPE: kind, CONF_TLS: tls},
            options={CONF_CLOUD_CONTROL: tls, CONF_SENSORS: sensors},
        )
        for name, state, kind, tls, sensors in [
            ("local", ConfigEntryState.LOADED, DeviceType.DB, False, ["detergent"]),
            (
                "starting_local",
                ConfigEntryState.SETUP_IN_PROGRESS,
                DeviceType.DB,
                False,
                [],
            ),
            ("disabled", ConfigEntryState.SETUP_RETRY, DeviceType.AC, True, []),
            ("inactive", ConfigEntryState.NOT_LOADED, DeviceType.AC, True, []),
            ("control", ConfigEntryState.LOADED, DeviceType.AC, True, []),
            (
                "filter",
                ConfigEntryState.LOADED,
                DeviceType.E1,
                False,
                ["filter_wash_time"],
            ),
            (
                "usage",
                ConfigEntryState.SETUP_RETRY,
                DeviceType.E3,
                False,
                ["water_usage_daily"],
            ),
        ]
    ]
    flow.hass.config_entries.async_entries.return_value = entries
    reload_entry = AsyncMock(side_effect=[False, HomeAssistantError, True])
    flow.hass.config_entries.async_reload = reload_entry
    result = await flow.async_step_remove_account({})
    assert result["reason"] == "account_reload_failed"
    assert reload_entry.await_args_list == [
        call("control"),
        call("filter"),
        call("usage"),
    ]


@pytest.mark.parametrize("server", list(SUPPORTED_CLOUDS))
async def test_region_step_is_limited_to_personal_app_logins(server: str) -> None:
    """Keep automatic routing for other servers and default the app selector to Auto."""
    flow = make_flow()
    flow._check_cloud_login = AsyncMock(return_value=True)
    flow.async_step_auto = AsyncMock(return_value="auto")
    server_id = list(SUPPORTED_CLOUDS).index(server) + 1
    credentials = {
        CONF_SERVER: server_id,
        CONF_ACCOUNT: "tester",
        CONF_PASSWORD: "example",
    }
    result = await flow.async_step_login(credentials)
    country = None
    if server in {"SmartHome", "TSmartLife"}:
        assert result["step_id"] == "region"
        flow._check_cloud_login.assert_not_awaited()
        schema = result["data_schema"]
        assert schema({}) == {CONF_COUNTRY_CODE: "auto"}
        assert [
            {"value": "auto", "label": "Auto"},
            *[
                {"value": code, "label": f"{label} ({code})"}
                for code, label in COUNTRY_CODES
            ],
        ] == COUNTRY_CODE_OPTIONS
        with pytest.raises(vol.Invalid):
            schema({CONF_COUNTRY_CODE: "ZZ"})
        country = "TR" if server == "SmartHome" else None
        result = await flow.async_step_region(
            schema({CONF_COUNTRY_CODE: country or "auto"}),
        )
    assert result == "auto"
    flow._check_cloud_login.assert_awaited_once_with(
        cloud_name=server,
        account="tester",
        password=credentials[CONF_PASSWORD],
        force_login=True,
        country_code=country,
    )
    assert flow.hass.data[DOMAIN]["login_data"].get(CONF_COUNTRY_CODE) == country
    assert flow.hass.data[DOMAIN][CLOUD_CREDENTIALS].get(CONF_COUNTRY_CODE) == country


async def test_region_cannot_restore_a_removed_account() -> None:
    """Discard credentials if the shared account changed while selecting a region."""
    flow = make_flow()
    flow.hass.async_add_executor_job.return_value = {}
    flow._check_cloud_login = AsyncMock()
    await flow.async_step_cloud_account(
        {CONF_ACCOUNT: "tester", CONF_PASSWORD: "example", CONF_SERVER: "SmartHome"},
    )
    await flow.async_step_remove_account({})
    result = await flow.async_step_region({CONF_COUNTRY_CODE: "TR"})
    assert result["step_id"] == "cloud_account"
    flow._check_cloud_login.assert_not_awaited()


@pytest.mark.usefixtures("enable_integration")
async def test_shared_account_region_round_trip(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The actual HA form saves a manual region and clears it on Auto."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    login = AsyncMock(return_value=True)
    monkeypatch.setattr(MideaLanConfigFlow, "_check_cloud_login", login)
    manager = hass.config_entries.flow
    for code in ("TR", None):
        start = await manager.async_init(DOMAIN, context={"source": SOURCE_USER})
        flow_id = start["flow_id"]
        await manager.async_configure(flow_id, {"action": "cloud_account"})
        form = await manager.async_configure(
            flow_id,
            {
                CONF_SERVER: "TSmartLife",
                CONF_ACCOUNT: "tester",
                CONF_PASSWORD: "example",
            },
        )
        assert form["step_id"] == "region"
        result = await manager.async_configure(
            flow_id,
            {CONF_COUNTRY_CODE: code} if code else {},
        )
        assert result["reason"] == "account_saved"
        login.assert_awaited_with(
            "TSmartLife",
            "tester",
            "example",
            force_login=True,
            country_code=code,
        )
        saved = await hass.async_add_executor_job(cloud.load_account_credentials, hass)
        assert saved.get(CONF_COUNTRY_CODE) == code


@pytest.mark.usefixtures("options_login")
@pytest.mark.parametrize(
    ("account", "server", "expected"),
    [
        ("tester", "SmartHome", "TR"),
        ("other", "SmartHome", None),
        ("tester", "TSmartLife", None),
    ],
)
async def test_options_region_belongs_to_one_login(
    account: str,
    server: str,
    expected: str | None,
) -> None:
    """Only keep a saved country when updating the same login's password."""
    handler = MideaLanOptionsFlowHandler(Mock(data={CONF_TYPE: DeviceType.E3}))
    handler.hass = make_flow().hass
    handler.hass.async_add_executor_job.return_value = {
        CONF_ACCOUNT: "tester",
        CONF_SERVER: "SmartHome",
        CONF_COUNTRY_CODE: "TR",
    }
    handler.hass.config_entries.async_entries.return_value = []
    result = await handler.async_step_init(
        {
            CONF_ACCOUNT: account,
            CONF_SERVER: server,
            CONF_PASSWORD: "example",
            CONF_REFRESH_INTERVAL: 30,
        },
    )
    assert result["data"] == {CONF_REFRESH_INTERVAL: 30}
    assert (
        handler.hass.data[DOMAIN][CLOUD_CREDENTIALS].get(CONF_COUNTRY_CODE) == expected
    )
    assert handler.hass.async_add_executor_job.await_args.args[-1] == expected


async def test_login_form_and_input_paths() -> None:
    """Show login form, support skip-login, input-login, success, and failure."""
    flow = make_flow()
    servers = {1: DEFAULT_CLOUD, 2: "OtherCloud"}
    default_keys: dict[int, dict[str, str]] = {99: {}}
    with (
        patch.object(
            config_flow.MideaCloud,
            "get_cloud_servers",
            new_callable=AsyncMock,
            return_value=servers.copy(),
        ),
        patch.object(
            config_flow.MideaCloud,
            "get_default_keys",
            new_callable=AsyncMock,
            return_value=default_keys,
        ),
    ):
        form = await flow.async_step_login(error="bad")
        assert form["errors"] == {"base": "bad"}

        flow._check_cloud_login = AsyncMock(return_value=True)
        flow.async_step_auto = AsyncMock(return_value="auto")
        result = await flow.async_step_login(
            {CONF_SERVER: 99, CONF_ACCOUNT: "ignored", CONF_PASSWORD: "ignored"},
        )
        assert result == "auto"
        flow._check_cloud_login.assert_awaited_once_with(
            cloud_name=DEFAULT_CLOUD,
            account=flow.preset_account,
            password=flow.preset_password,
            force_login=True,
            country_code=None,
        )
        assert flow.hass.data[DOMAIN]["login_mode"] == "preset"
        assert flow.hass.data[DOMAIN]["login_data"][CONF_SERVER] == DEFAULT_CLOUD

        flow.hass.data = {}
        flow._check_cloud_login.reset_mock()
        result = await flow.async_step_login(
            {CONF_SERVER: 2, CONF_ACCOUNT: "user", CONF_PASSWORD: "password"},
        )
        assert result == "auto"
        flow._check_cloud_login.assert_awaited_once_with(
            cloud_name="OtherCloud",
            account="user",
            password="password",  # ruff: ignore[hardcoded-password-func-arg]
            force_login=True,
            country_code=None,
        )
        assert flow.hass.data[DOMAIN]["login_mode"] == "input"

        flow._check_cloud_login.return_value = False
        result = await flow.async_step_login(
            {CONF_SERVER: 2, CONF_ACCOUNT: "user", CONF_PASSWORD: "password"},
        )
        assert result["step_id"] == "login"
        assert result["errors"] == {"base": "cloud_login_failed"}
        flow.cloud = Mock(spec=config_flow.MideaCloud)
        flow.cloud.request_failure.return_value = SetupFailure(
            SetupStage.CLOUD_LOGIN,
            CloudErrorCode.CLOUD_TIMEOUT,
        )
        result = await flow.async_step_login(
            {CONF_SERVER: 2, CONF_ACCOUNT: "user", CONF_PASSWORD: "password"},
        )
        assert result["errors"] == {"base": "cloud_timeout"}


async def test_discovery_login_superseded_by_removal() -> None:
    """An old login response cannot undo removal or restore the discovery cache."""
    flow = make_flow()

    async def delayed_login(**_kwargs: object) -> bool:
        await flow.async_step_remove_account({})
        return True

    flow._check_cloud_login = AsyncMock(side_effect=delayed_login)
    with (
        patch.object(
            config_flow.MideaCloud,
            "get_cloud_servers",
            AsyncMock(return_value={1: DEFAULT_CLOUD}),
        ),
        patch.object(
            config_flow.MideaCloud,
            "get_default_keys",
            AsyncMock(return_value={99: {}}),
        ),
    ):
        result = await flow.async_step_login(
            {CONF_SERVER: 1, CONF_ACCOUNT: "example", CONF_PASSWORD: "example"},
        )
        assert result["step_id"] == "region"
        result = await flow.async_step_region({CONF_COUNTRY_CODE: "auto"})
    assert result["step_id"] == "login"
    assert flow.cloud is None
    assert "login_data" not in flow.hass.data[DOMAIN]
    assert not flow.hass.data[DOMAIN][CLOUD_CREDENTIALS]
    flow.hass.async_add_executor_job.assert_awaited_once_with(
        cloud.remove_account_credentials,
        flow.hass,
    )


async def test_list_devices() -> None:
    """Render supported, unsupported, encrypted, reason fallbacks, and empty results."""
    flow = make_flow()
    supported_type = next(iter(flow.supports))
    flow.hass.async_add_executor_job.return_value = {
        1: {
            CONF_TYPE: supported_type,
            CONF_IP_ADDRESS: "192.0.2.1",
            CONF_SN: "serial",
        },
        2: {
            CONF_TYPE: 0xFFFF,
            CONF_IP_ADDRESS: "192.0.2.2",
            CONF_SN: "",
            "sn_encrypted": True,
            "support_reason": "type 0xffff uses the udp_version>=4 TLS transport",
        },
        3: {
            CONF_TYPE: 0xFFFF,
            CONF_IP_ADDRESS: "192.0.2.3",
            CONF_SN: "",
        },
        # Unsupported device whose midea-lan reason field is present but empty.
        # This exercises the `or "not yet supported"` fallback specifically
        # (an empty string is falsy), which a `.get("support_reason", default)`
        # would not catch. It guards against that regression.
        4: {
            CONF_TYPE: 0xFFFF,
            CONF_IP_ADDRESS: "192.0.2.4",
            CONF_SN: "",
            "support_reason": "",
        },
    }
    result = await flow.async_step_list(error="warning")
    table = result["description_placeholders"]["table"]
    assert "serial" in table
    assert "encrypted (from cloud)" in table
    assert "YES" in table
    assert "NO" in table
    # The Reason column must be a real sixth column: verify the header, the
    # separator, and every data row are all six fields wide, otherwise the
    # per-row reason checks below could pass while HA dropped the cells.
    lines = table.splitlines()
    assert lines[0] == "Appliance code|Type|IP address|SN|Supported|Reason"
    assert lines[1] == ":--:|:--:|:--:|:--:|:--:|:--:"
    assert all(len(line.split("|")) == 6 for line in lines[2:])
    # Assert the reason per device row (keyed by appliance code in column 0,
    # reason in the last column) so a reason cannot silently land on the wrong
    # row or stay blank.
    reasons = {row.split("|")[0]: row.split("|")[-1] for row in lines[2:]}
    # Supported device -> no reason.
    assert reasons["1"] == ""
    # Unsupported device -> midea-lan reason verbatim.
    assert reasons["2"] == "type 0xffff uses the udp_version>=4 TLS transport"
    # Unsupported device, reason field absent (older midea-lan) -> fallback.
    assert reasons["3"] == "not yet supported"
    # Unsupported device, reason field present but empty -> same fallback.
    assert reasons["4"] == "not yet supported"
    assert result["errors"] == {"base": "warning"}
    flow.hass.async_add_executor_job.return_value = {}
    result = await flow.async_step_list()
    assert result["description_placeholders"] == {"table": "Not found"}


async def test_discovery_paths() -> None:
    """Discover by auto/IP, filter configured devices, and show forms."""
    flow = make_flow()
    supported_type = next(iter(flow.supports))
    flow.hass.async_add_executor_job.return_value = {
        1: {
            **discovered_device(device_type=supported_type),
            "sn_encrypted": True,
        },
        2: discovered_device(device_type=supported_type),
    }
    flow._already_configured = Mock(side_effect=[False, True])
    flow.async_step_auto = AsyncMock(return_value="auto")
    assert await flow.async_step_discovery({CONF_IP_ADDRESS: "AUTO"}) == "auto"
    assert flow.available_device == {1: f"1 ({flow.supports[supported_type]})"}

    flow._already_configured = Mock(return_value=True)
    result = await flow.async_step_discovery({CONF_IP_ADDRESS: "192.0.2.1"})
    assert result["step_id"] == "discovery"
    assert result["errors"] == {"base": "no_devices"}
    result = await flow.async_step_discovery(error="problem")
    assert result["errors"] == {"base": "problem"}


async def test_discovery_executes_executor_callable() -> None:
    """Run library discovery through Home Assistant's executor callable."""
    flow = make_flow()
    supported_type = next(iter(flow.supports))
    flow.hass.async_add_executor_job = AsyncMock(side_effect=lambda target: target())
    flow._already_configured = Mock(return_value=False)
    flow.async_step_auto = AsyncMock(return_value="auto")
    with patch.object(
        config_flow,
        "discover",
        return_value={1: discovered_device(device_type=supported_type)},
    ) as discover_mock:
        assert await flow.async_step_discovery({CONF_IP_ADDRESS: "AUTO"}) == "auto"

    discover_mock.assert_called_once_with(list(flow.supports), ip_address=None)


def test_mask_account() -> None:
    """Partially mask accounts in login logs, keeping them recognizable."""
    # Email: keep the local-part prefix and the whole domain, hide the rest.
    masked = config_flow._mask_account("semihal.devs@gmail.com")
    assert masked == "sem*********@gmail.com"
    assert "semihal.devs" not in masked
    # Plain username (no "@"): keep the prefix, mask the tail.
    assert config_flow._mask_account("myplainusername") == "myp************"
    # Short values still mask at least the last char of the local part, so no
    # nonempty account is ever logged in full.
    assert config_flow._mask_account("joe@x.com") == "jo*@x.com"
    assert config_flow._mask_account("abcde") == "abc**"
    assert config_flow._mask_account("a@y.com") == "*@y.com"
    assert config_flow._mask_account("a") == "*"
    # No local part (starts with "@"): mask the whole value, never log in full.
    assert config_flow._mask_account("@example.com") == "*" * len("@example.com")
    # A literal "*" in the local part would make the masked tail equal the
    # input; fall back to masking the whole value so nothing leaks.
    assert config_flow._mask_account("a*@example.com") == "*" * len("a*@example.com")
    # A quoted local part containing "@" is split on the last "@", so the
    # embedded address stays in the masked local part and does not leak.
    assert config_flow._mask_account('"a@b"@example.com') == '"a@**@example.com'
    assert "a@b" not in config_flow._mask_account('"a@b"@example.com')
    # Every nonempty account that carries real (non-"*") characters keeps at
    # least one of them hidden; the input never survives verbatim.
    for account in (
        "semihal.devs@gmail.com",
        "joe@x.com",
        "abcde",
        "a",
        "@example.com",
        "a*@example.com",
        '"a@b"@example.com',
    ):
        assert account not in config_flow._mask_account(account)
    # Falsy input is rendered without raising.
    assert config_flow._mask_account("") == ""
    assert config_flow._mask_account(None) == "None"


async def test_cloud_login_helper() -> None:
    """Initialize/reuse cloud clients and return their login result."""
    flow = make_flow()
    session = object()
    cloud = Mock()
    cloud.login = AsyncMock(side_effect=[True, False, True])
    with (
        patch(
            "custom_components.midea_ac_lan.config_flow.async_create_clientsession",
            return_value=session,
        ),
        patch(
            "custom_components.midea_ac_lan.config_flow.get_midea_cloud",
            return_value=cloud,
        ) as factory,
    ):
        assert await flow._check_cloud_login()
        assert not await flow._check_cloud_login(
            cloud_name="custom",
            account="user",
            password="password",  # ruff: ignore[hardcoded-password-func-arg]
        )
        assert await flow._check_cloud_login(
            cloud_name="SmartHome",
            country_code="TR",
            account="user",
            password="password",  # ruff: ignore[hardcoded-password-func-arg]
            force_login=True,
        )
    assert factory.call_args.kwargs["country_code"] == "TR"
    assert factory.call_count == 2
    assert flow.session is session


async def test_cloud_key_helper() -> None:
    """Handle absent cloud, key filtering, connection failures, and success."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    assert await flow._check_key_from_cloud(DEVICE_ID) == {"error": "cloud_none"}

    cloud = Mock()
    cloud.get_cloud_keys = AsyncMock(
        return_value={
            1: {"token": "00", "key": "11"},
            2: {"token": "22", "key": "33"},
        },
    )
    flow.cloud = cloud
    # connect() is now awaited directly via _try_connect_device instead of being
    # offloaded to the executor, so drive the per-key connect result here.
    flow._try_connect_device = AsyncMock(side_effect=[False, True])
    with patch.object(
        config_flow.MideaCloud,
        "get_default_keys",
        new_callable=AsyncMock,
        return_value={99: {"token": "44", "key": "55"}},
    ):
        assert await flow._check_key_from_cloud(DEVICE_ID) == {
            "token": "22",
            "key": "33",
        }

        # The built-in fallback is tried after every cloud candidate.
        flow._try_connect_device = AsyncMock(side_effect=[False, False, True])
        assert await flow._check_key_from_cloud(DEVICE_ID) == {
            "token": "44",
            "key": "55",
        }
        assert flow._try_connect_device.await_count == 3

        flow._try_connect_device = AsyncMock(side_effect=[False, True])
        assert await flow._check_key_from_cloud(
            DEVICE_ID,
            default_key=False,
        ) == {"token": "22", "key": "33"}

        flow._try_connect_device = AsyncMock(side_effect=[False, False])
        result = await flow._check_key_from_cloud(DEVICE_ID, default_key=False)
        assert result["error"] == "lan_unknown_error"


async def test_discovered_udp_key_order() -> None:
    """Stop cloud requests on success and preserve compatibility and defaults."""
    flow = make_flow()
    udp_id = "ab" * 16
    flow.devices = {
        DEVICE_ID: {**discovered_device(protocol=ProtocolVersion.V3), "udp_id": udp_id},
    }
    cloud = Mock()
    flow.cloud = cloud
    first = {"token": "00", "key": "11"}
    second = {"token": "22", "key": "33"}
    fallback = {"token": "44", "key": "55"}
    requested: list[int] = []

    async def stream(
        device_id: int,
        advertised: str,
    ) -> "AsyncIterator[tuple[int, dict[str, str]]]":
        assert (device_id, advertised) == (DEVICE_ID, udp_id)
        requested.append(2)
        yield 2, first
        requested.append(1)
        yield 1, second

    cloud.iter_cloud_keys = stream
    cloud.get_cloud_keys = AsyncMock(return_value={1: second})
    with patch.object(
        config_flow.MideaCloud,
        "get_default_keys",
        return_value={99: fallback},
    ) as defaults:
        flow._try_connect_device = AsyncMock(return_value=True)
        assert await flow._check_key_from_cloud(DEVICE_ID) == first
        assert requested == [2]
        defaults.assert_not_awaited()
        cloud.get_cloud_keys.assert_not_awaited()
        flow._try_connect_device = AsyncMock(side_effect=[False, True])
        assert await flow._check_key_from_cloud(DEVICE_ID) == second
        assert requested == [2, 2, 1]
        flow._try_connect_device = AsyncMock(side_effect=[False, False, True])
        assert await flow._check_key_from_cloud(DEVICE_ID) == fallback
        defaults.assert_awaited_once()
        flow._try_connect_device = AsyncMock(return_value=False)
        assert (await flow._check_key_from_cloud(DEVICE_ID))[
            "error"
        ] == "lan_unknown_error"
        del cloud.iter_cloud_keys
        flow._try_connect_device = AsyncMock(return_value=True)
        assert await flow._check_key_from_cloud(DEVICE_ID) == second
        cloud.get_cloud_keys.assert_awaited_once_with(DEVICE_ID, validate=True)


async def test_try_connect_device() -> None:
    """Always close the socket after successful and failed connection attempts."""
    device = Mock()
    # connect() is a coroutine after the asyncio transport migration; close_socket
    # stays synchronous and must run in the finally block for both outcomes.
    device.connect = AsyncMock(return_value=True)
    assert await MideaLanConfigFlow._try_connect_device(device)
    device.close_socket.assert_called_once_with()
    device.reset_mock()
    device.connect = AsyncMock(side_effect=OSError("offline"))
    with pytest.raises(OSError, match="offline"):
        await MideaLanConfigFlow._try_connect_device(device)
    device.close_socket.assert_called_once_with()


async def test_auto_form_and_cached_record() -> None:
    """Show selection form and load complete cached device identity."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    form = await flow.async_step_auto(error="problem")
    assert form["errors"] == {"base": "problem"}
    discovered = discovered_device(protocol=ProtocolVersion.V3)
    discovered[CONF_MANUFACTURER_CODE] = 8
    flow.devices = {DEVICE_ID: discovered}
    flow.hass.async_add_executor_job.return_value = {
        CONF_NAME: "Cached",
        CONF_SUBTYPE: 2,
        CONF_TOKEN: "00",
        CONF_KEY: "11",
        CONF_SN8: "12345678",
        CONF_MANUFACTURER_CODE: "",
        CONF_CLOUD_NAME: "SmartHome",
    }
    flow.async_step_manually = AsyncMock(return_value="manual")
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow.found_device[CONF_NAME] == "Cached"
    assert flow.found_device[CONF_SN8] == "12345678"
    assert flow.found_device[CONF_MANUFACTURER_CODE] == "0008"


async def test_auto_login_and_v2_paths() -> None:
    """Handle missing/failed cache and continue V2 with cloud info."""
    flow = make_flow()
    discovered = discovered_device()
    discovered[CONF_MANUFACTURER_CODE] = 8
    flow.devices = {DEVICE_ID: discovered}
    flow.hass.async_add_executor_job.return_value = {}
    flow.async_step_login = AsyncMock(return_value="login")
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "login"

    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: DEFAULT_CLOUD,
                CONF_COUNTRY_CODE: "TR",
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow._check_cloud_login = AsyncMock(return_value=False)
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "login"
    assert flow._check_cloud_login.await_args_list[-1].kwargs["country_code"] == "TR"
    assert not {"login_data", "login_mode"} & flow.hass.data[DOMAIN].keys()

    cloud = Mock()
    cloud.get_device_info = AsyncMock(
        return_value={
            "name": "Cloud name",
            "model_number": 3,
            "sn8": "12345678",
            "manufacturer_code": None,
        },
    )
    flow.cloud = cloud
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: DEFAULT_CLOUD,
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.async_step_manually = AsyncMock(return_value="manual")
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow.found_device[CONF_NAME] == "Cloud name"
    assert flow.found_device[CONF_MANUFACTURER_CODE] == "0008"

    cloud.get_device_info.return_value["manufacturer_code"] = "8"
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow.found_device[CONF_MANUFACTURER_CODE] == "0008"
    cloud.get_device_info.return_value = None
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    flow.hass.data[DOMAIN]["login_data"] = flow.hass.data[DOMAIN]["login_data"].copy()
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "login"
    assert flow.cloud is None


@pytest.mark.parametrize(
    ("mode", "login_result", "phase_two_keys", "expected_error"),
    [
        ("preset", True, None, "token_unavailable"),
        ("input", False, None, "token_unavailable"),
        (
            "input",
            True,
            {},
            "token_unavailable",
        ),
    ],
)
@patch.object(cloud.MideaAirCloud, "enable_cloud_control", new=Mock(), create=True)
async def test_auto_v3_failure_paths(
    mode: str,
    login_result: bool,
    phase_two_keys: dict[str, str] | None,
    expected_error: str,
) -> None:
    """Report preset, fallback-login, and fallback-key failures."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: "Midea Air",
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": mode,
        },
    }
    flow.cloud = Mock()
    flow.cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    keys = [{"error": "token_unavailable"}]
    if phase_two_keys is not None:
        keys.append(phase_two_keys)
    flow._check_key_from_cloud = AsyncMock(side_effect=keys)
    flow._check_cloud_login = AsyncMock(return_value=login_result)
    result = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})
    assert result["step_id"] == "auto"
    assert result["errors"] == {"base": expected_error}
    if mode == "input" and not login_result:
        assert flow.cloud is None


async def test_auto_v3_key_success_paths() -> None:
    """Continue after first-phase and fallback-phase Token/Key success."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: "Midea Air",
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow.cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    flow.async_step_manually = AsyncMock(return_value="manual")
    flow._check_key_from_cloud = AsyncMock(return_value={"token": "00", "key": "11"})
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow.found_device[CONF_TOKEN] == "00"

    flow._check_key_from_cloud = AsyncMock(
        side_effect=[{"error": "token_unavailable"}, {"token": "22", "key": "33"}],
    )
    flow._check_cloud_login = AsyncMock(return_value=True)
    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow.found_device[CONF_KEY] == "33"
    flow._check_cloud_login.assert_awaited_once_with(force_login=True)
    assert flow._check_key_from_cloud.await_args_list == [
        call(DEVICE_ID),
        call(DEVICE_ID, default_key=False),
    ]


@patch.object(cloud.MideaAirCloud, "enable_cloud_control", new=Mock(), create=True)
async def test_auto_v3_retry_restores_user_cloud_after_preset_fallback() -> None:
    """Retry cloud lookups with the submitted account after preset fallback."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: "Midea Air",
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    user_cloud = Mock()
    user_cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    preset_cloud = Mock()
    preset_cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    flow.cloud = user_cloud

    async def login(**kwargs: object) -> bool:
        flow.cloud = preset_cloud if kwargs.get("force_login") else user_cloud
        return True

    flow._check_cloud_login = AsyncMock(side_effect=login)
    flow._check_key_from_cloud = AsyncMock(
        side_effect=[
            {"error": "token_unavailable"},
            {"error": "token_unavailable"},
            {"token": "00", "key": "11"},
        ],
    )
    flow.async_step_manually = AsyncMock(return_value="manual")

    first_attempt = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})
    assert first_attempt["errors"] == {
        "base": "token_unavailable",
    }
    assert flow.cloud is None

    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    assert flow._check_key_from_cloud.await_args_list == [
        call(DEVICE_ID),
        call(DEVICE_ID, default_key=False),
        call(DEVICE_ID),
    ]
    flow._check_cloud_login.assert_awaited_with(
        cloud_name="Midea Air",
        country_code=None,
        account="user",
        password="password",  # ruff: ignore[hardcoded-password-func-arg]
    )
    assert flow.cloud is user_cloud


@patch.object(cloud.MideaAirCloud, "enable_cloud_control", new=Mock(), create=True)
async def test_auto_v3_retry_restores_user_cloud_after_preset_login_failure() -> None:
    """Retry user-account lookups after preset-account login itself fails."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: "Midea Air",
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    user_cloud = Mock()
    user_cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    preset_cloud = Mock()
    preset_cloud.get_device_info = AsyncMock(return_value={"name": "Device"})
    flow.cloud = user_cloud

    async def login(**kwargs: object) -> bool:
        is_preset = kwargs.get("force_login")
        flow.cloud = preset_cloud if is_preset else user_cloud
        return not is_preset

    flow._check_cloud_login = AsyncMock(side_effect=login)
    flow._check_key_from_cloud = AsyncMock(
        side_effect=[
            {"error": "token_unavailable"},
            {"token": "00", "key": "11"},
        ],
    )
    flow.async_step_manually = AsyncMock(return_value="manual")

    first_attempt = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})
    assert first_attempt["errors"] == {"base": "token_unavailable"}
    assert flow.cloud is None

    assert await flow.async_step_auto({CONF_DEVICE: DEVICE_ID}) == "manual"
    flow._check_cloud_login.assert_awaited_with(
        cloud_name="Midea Air",
        country_code=None,
        account="user",
        password="password",  # ruff: ignore[hardcoded-password-func-arg]
    )
    assert flow._check_key_from_cloud.await_args_list == [
        call(DEVICE_ID),
        call(DEVICE_ID),
    ]
    assert flow.cloud is user_cloud


@pytest.mark.parametrize("cloud_name", ["SmartHome", "美的美居"])
async def test_auto_v3_requires_device_bound_to_account(cloud_name: str) -> None:
    """Stop before token lookup when the account does not own the device."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: cloud_name,
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock(spec=["list_home", "list_appliances"])
    flow.cloud.get_account_device_info = AsyncMock(return_value=None)
    flow._check_key_from_cloud = AsyncMock()
    flow._check_cloud_login = AsyncMock()

    result = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})

    assert result["errors"] == {
        "base": "device_not_bound",
    }
    flow._check_key_from_cloud.assert_not_awaited()
    flow._check_cloud_login.assert_not_awaited()


@pytest.mark.parametrize("cloud_name", ["SmartHome", "美的美居"])
async def test_auto_v3_reports_account_lookup_failure(cloud_name: str) -> None:
    """Do not report a temporary cloud lookup failure as missing binding."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: cloud_name,
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow.cloud.get_account_device_info = AsyncMock(
        side_effect=CloudError("lookup failed"),
    )
    flow._check_key_from_cloud = AsyncMock()

    result = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})

    assert result["errors"] == {
        "base": "cloud_api_error",
    }
    flow._check_key_from_cloud.assert_not_awaited()


async def test_cloud_device_info_without_cloud_returns_none() -> None:
    """Skip optional device metadata lookup when no cloud is available."""
    flow = make_flow()

    assert (
        await flow._get_cloud_device_info(
            DEVICE_ID,
            account_binding_required=False,
        )
        is None
    )


async def test_cloud_device_info_fallback_lists_owned_devices() -> None:
    """Use the upstream cloud list API when strict lookup is unavailable."""
    flow = make_flow()
    flow.cloud = Mock(spec=["list_home", "list_appliances"])
    flow.cloud.list_home = AsyncMock(return_value={1: "Home"})
    flow.cloud.list_appliances = AsyncMock(
        return_value={DEVICE_ID: {"name": "Device"}},
    )

    assert await flow._get_cloud_device_info(
        DEVICE_ID,
        account_binding_required=True,
    ) == {"name": "Device"}
    flow.cloud.list_appliances.assert_awaited_once_with("1")


async def test_cloud_device_info_fallback_returns_none_for_missing_device() -> None:
    """Return no device only after a successful account list."""
    flow = make_flow()
    flow.cloud = Mock(spec=["list_home", "list_appliances"])
    flow.cloud.list_home = AsyncMock(return_value={1: "Home"})
    flow.cloud.list_appliances = AsyncMock(return_value={})

    assert (
        await flow._get_cloud_device_info(
            DEVICE_ID,
            account_binding_required=True,
        )
        is None
    )


@pytest.mark.parametrize("homes", [None, {1: "Home"}])
async def test_cloud_device_info_fallback_raises_on_list_failure(
    homes: dict[int, str] | None,
) -> None:
    """Raise when the account ownership list cannot be retrieved."""
    flow = make_flow()
    flow.cloud = Mock(spec=["list_home", "list_appliances"])
    flow.cloud.list_home = AsyncMock(return_value=homes)
    flow.cloud.list_appliances = AsyncMock(return_value=None)

    with pytest.raises(CloudError, match="Unable to verify appliance ownership"):
        await flow._get_cloud_device_info(
            DEVICE_ID,
            account_binding_required=True,
        )


async def test_cloud_device_info_uses_generic_lookup_without_list_api() -> None:
    """Use the legacy generic lookup for minimal cloud implementations."""
    flow = make_flow()
    flow.cloud = Mock(spec=["get_device_info"])
    flow.cloud.get_device_info = AsyncMock(return_value={"name": "Device"})

    assert await flow._get_cloud_device_info(
        DEVICE_ID,
        account_binding_required=True,
    ) == {"name": "Device"}
    flow.cloud.get_device_info.assert_awaited_once_with(DEVICE_ID)


@pytest.mark.parametrize("cloud_name", ["SmartHome", "美的美居"])
async def test_auto_v3_bound_account_failure_skips_preset_fallback(
    cloud_name: str,
) -> None:
    """Do not retry account-bound cloud token failures with the preset user."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.async_add_executor_job.return_value = {}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: cloud_name,
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow.cloud.get_account_device_info = AsyncMock(return_value={"name": "Device"})
    flow._check_key_from_cloud = AsyncMock(return_value={"error": "token_unavailable"})
    flow._check_cloud_login = AsyncMock()

    result = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})

    assert result["errors"] == {
        "base": "token_unavailable",
    }
    flow._check_key_from_cloud.assert_awaited_once_with(DEVICE_ID)
    flow._check_cloud_login.assert_not_awaited()


async def test_manual_form_and_validation_errors() -> None:
    """Show defaults and report Token, discovery, ID, IP, and protocol errors."""
    flow = make_flow()
    flow.found_device = {}
    form = await flow.async_step_manually(error="problem")
    assert form["errors"] == {"base": "problem"}
    flow.found_device = manual_input()
    assert (await flow.async_step_manually())["step_id"] == "manually"

    invalid = manual_input(
        token="invalid",  # ruff: ignore[hardcoded-password-func-arg]
        key="invalid",
    )
    assert (await flow.async_step_manually(invalid))["errors"] == {
        "base": "invalid_token",
    }

    valid = manual_input()
    flow.devices = {}
    flow.hass.async_add_executor_job.return_value = {}
    assert (await flow.async_step_manually(valid.copy()))["errors"] == {
        "base": "invalid_device_ip",
    }
    flow.hass.async_add_executor_job.return_value = {
        999: discovered_device(),
    }
    assert (
        "device_id MUST be 999"
        in (await flow.async_step_manually(valid.copy()))["errors"]["base"]
    )

    flow.devices = {}
    flow.hass.async_add_executor_job.side_effect = [
        {DEVICE_ID: discovered_device()},
    ]
    # connect() is awaited directly now (not via the executor), so the failed
    # auth result must come from _try_connect_device. Without this stub the real
    # coroutine would open a socket, which HA's test harness blocks.
    flow._try_connect_device = AsyncMock(return_value=False)
    assert (await flow.async_step_manually(valid.copy()))["errors"] == {
        "base": "lan_unknown_error",
    }
    flow.hass.async_add_executor_job.side_effect = None

    flow.devices = {DEVICE_ID: discovered_device()}
    wrong_ip = valid.copy()
    wrong_ip[CONF_IP_ADDRESS] = "192.0.2.99"
    assert (
        "ip_address MUST be"
        in (await flow.async_step_manually(wrong_ip))["errors"]["base"]
    )
    wrong_protocol = valid.copy()
    wrong_protocol[CONF_PROTOCOL] = ProtocolVersion.V1
    assert (
        "protocol MUST be"
        in (await flow.async_step_manually(wrong_protocol))["errors"]["base"]
    )


@pytest.mark.parametrize(
    ("login", "keys", "expected_error"),
    [
        (False, {}, "preset_account"),
        (True, {}, "token_unavailable"),
    ],
)
async def test_manual_v3_credential_failures(
    login: bool,
    keys: dict[str, str],
    expected_error: str,
) -> None:
    """Report preset login and missing cloud Token/Key failures."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow._check_cloud_login = AsyncMock(return_value=login)
    flow._check_key_from_cloud = AsyncMock(return_value=keys)
    result = await flow.async_step_manually(
        manual_input(protocol=ProtocolVersion.V3),
    )
    assert result["errors"] == {"base": expected_error}


async def test_manual_connection_success_and_failure() -> None:
    """Fill cloud keys, preserve identity, verify connection, save, and create entry."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.found_device = {
        CONF_SN8: "12345678",
        CONF_MANUFACTURER_CODE: "0000",
        CONF_CLOUD_NAME: "SmartHome",
    }
    flow._check_cloud_login = AsyncMock(return_value=True)
    flow._check_key_from_cloud = AsyncMock(return_value={"token": "00", "key": "11"})
    # connect() is awaited via _try_connect_device now; only the config save still
    # runs through the executor.
    flow._try_connect_device = AsyncMock(return_value=True)
    result = await flow.async_step_manually(
        manual_input(protocol=ProtocolVersion.V3),
    )
    assert result["type"].value == "create_entry"
    assert result["data"][CONF_TOKEN] == "00"
    assert result["data"][CONF_CLOUD_NAME] == "SmartHome"
    assert result["data"][CONF_SN8] == "12345678"
    flow._try_connect_device.assert_awaited_once()
    tested_device = flow._try_connect_device.await_args_list[0].args[0]
    assert tested_device.serial_number == result["data"][CONF_SN]
    flow.hass.async_add_executor_job.assert_any_await(
        flow._save_device_config,
        result["data"],
    )

    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device()}
    flow._try_connect_device = AsyncMock(return_value=False)
    result = await flow.async_step_manually(manual_input())
    assert result["errors"] == {"base": "lan_unknown_error"}


@pytest.mark.parametrize(
    ("protocol", "serial_number"),
    [
        (ProtocolVersion.V1, "K00DLFF2BV01500000000000"),
        (ProtocolVersion.V1, None),
        (ProtocolVersion.V2, "00000000000000000000000000000000"),
    ],
)
async def test_manual_connection_optional_serial(
    protocol: ProtocolVersion,
    serial_number: str | None,
) -> None:
    """Use the same optional serial for the connection test and the saved entry."""
    flow = make_flow()
    device = discovered_device(protocol=protocol)
    if serial_number is None:
        del device[CONF_SN]
    else:
        device[CONF_SN] = serial_number
    flow.devices = {DEVICE_ID: device}
    flow._try_connect_device = AsyncMock(return_value=True)
    result = await flow.async_step_manually(manual_input(protocol=protocol))
    assert result["type"].value == "create_entry"
    flow._try_connect_device.assert_awaited_once()
    tested_device = flow._try_connect_device.await_args_list[0].args[0]
    assert tested_device.serial_number == serial_number
    assert result["data"][CONF_SN] == serial_number


async def test_manual_cloud_name_fallback() -> None:
    """Persist the active cloud when no identity was carried from auto discovery."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device()}
    flow.hass.data = {DOMAIN: {"login_data": {CONF_SERVER: "custom"}}}
    # Connect succeeds via the awaited coroutine; the save still uses the executor.
    flow._try_connect_device = AsyncMock(return_value=True)
    result = await flow.async_step_manually(manual_input())
    assert result["data"][CONF_CLOUD_NAME] == "custom"


def test_options_flow_factory_and_defaults() -> None:
    """Create an options handler and default missing device types to AC."""
    entry = SimpleNamespace(data={CONF_TYPE: None}, options={})
    handler = MideaLanConfigFlow.async_get_options_flow(entry)
    assert isinstance(handler, MideaLanOptionsFlowHandler)
    assert handler._device_type == 0xAC


async def test_options_flow_abort_and_save() -> None:
    """Abort account entries and save submitted device options."""
    account = MideaLanOptionsFlowHandler(
        SimpleNamespace(data={CONF_TYPE: CONF_ACCOUNT}, options={}),
    )
    result = await account.async_step_init()
    assert result["reason"] == "account_option"
    handler = MideaLanOptionsFlowHandler(
        SimpleNamespace(data={CONF_TYPE: 0xAC}, options={}),
    )
    result = await handler.async_step_init({CONF_REFRESH_INTERVAL: 30})
    assert result["data"] == {CONF_REFRESH_INTERVAL: 30}


async def test_options_flow_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    """Add filtered entity, cloud, and customize option fields."""
    entities = {
        "sensor": {"type": Platform.SENSOR, "name": "Sensor"},
        "binary": {"type": Platform.BINARY_SENSOR, "name": "Binary"},
        "switch": {"type": Platform.SWITCH, "name": "Switch"},
        "default_control": {
            "type": Platform.SWITCH,
            "name": "Default",
            "default": True,
        },
        "unsupported": {
            "type": Platform.SENSOR,
            "name": "Unsupported",
            "models": ["OTHER"],
        },
        "required_missing": {
            "type": Platform.SENSOR,
            "name": "Missing",
            "required_attribute": "missing",
        },
        "required_selected": {
            "type": Platform.SENSOR,
            "name": "Selected",
            "required_attribute": "missing",
        },
        "required_present": {
            "type": Platform.SWITCH,
            "name": "Present",
            "required_attribute": "capability",
        },
    }
    monkeypatch.setitem(
        config_flow.MIDEA_DEVICES,
        DeviceType.E3,
        {"name": "E3", "entities": entities},
    )
    entry = SimpleNamespace(
        data={
            CONF_TYPE: DeviceType.E3,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "MODEL",
            CONF_SUBTYPE: 1,
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={
            CONF_IP_ADDRESS: "192.0.2.9",
            CONF_SENSORS: ["sensor", "required_selected", "stale"],
            CONF_SWITCHES: ["switch", "stale"],
            CONF_REFRESH_INTERVAL: 15,
            CONF_CUSTOMIZE: "{}",
        },
    )
    device = Mock()
    device.attributes = {"capability": True}
    device.get_attribute.side_effect = device.attributes.get
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(
        data={DOMAIN: {DEVICES: {DEVICE_ID: device}}},
        async_add_executor_job=AsyncMock(return_value={}),
    )
    result = await handler.async_step_init()
    schema = result["data_schema"]
    validated = schema(
        {
            CONF_IP_ADDRESS: "192.0.2.2",
            CONF_REFRESH_INTERVAL: 20,
            CONF_SENSORS: ["sensor", "required_selected"],
            CONF_SWITCHES: ["switch", "required_present"],
            CONF_ACCOUNT: "user",
            CONF_PASSWORD: "password",
            CONF_SERVER: DEFAULT_CLOUD,
            CONF_CUSTOMIZE: "{}",
        },
    )
    assert validated[CONF_REFRESH_INTERVAL] == 20


async def test_e1_options_only_offer_signed_proxy_clouds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Offer E1 filter reports only on clouds with signed-proxy support."""
    monkeypatch.setitem(
        config_flow.MIDEA_DEVICES,
        DeviceType.E1,
        {
            "name": "E1",
            "entities": {
                "filter_wash_time": {
                    "type": Platform.SENSOR,
                    "name": "Filter Wash Time",
                    "cloud_report": "filter_wash_time",
                },
            },
        },
    )
    entry = SimpleNamespace(
        data={
            CONF_TYPE: DeviceType.E1,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "MODEL",
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={CONF_SERVER: "Midea Air"},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(
        data={},
        async_add_executor_job=AsyncMock(return_value={}),
    )

    result = await handler.async_step_init()
    schema = result["data_schema"]
    form_data = {
        CONF_IP_ADDRESS: "192.0.2.1",
        CONF_REFRESH_INTERVAL: 30,
        CONF_SENSORS: ["filter_wash_time"],
    }
    supported = {
        name
        for name, config in config_flow.SUPPORTED_CLOUDS.items()
        if "alias=" in str(config.get("api_url", ""))
    }
    unsupported = set(config_flow.SUPPORTED_CLOUDS) - supported

    assert {"美的美居", "SmartHome", "TSmartLife"} <= supported
    assert {
        "Midea Air",
        "NetHome Plus",
        "Ariston Clima",
        "Toshiba Iolife",
    } <= unsupported
    assert schema(form_data)[CONF_SERVER] == DEFAULT_CLOUD
    for server in supported:
        assert schema({**form_data, CONF_SERVER: server})[CONF_SERVER] == server
    for server in unsupported:
        with pytest.raises(vol.Invalid):
            schema({**form_data, CONF_SERVER: server})


async def test_options_flow_without_optional_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Build a minimal schema when no extra entities or loaded device exist."""
    monkeypatch.setitem(
        config_flow.MIDEA_DEVICES,
        1,
        {
            "name": "Device",
            "entities": {
                "required": {
                    "type": Platform.SENSOR,
                    "required_attribute": "missing",
                },
            },
        },
    )
    entry = SimpleNamespace(
        data={CONF_TYPE: 1, CONF_DEVICE_ID: None, CONF_MODEL: "MODEL"},
        options={},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(data={})
    result = await handler.async_step_init()
    assert result["step_id"] == "init"


@pytest.mark.parametrize(
    ("scenario", "error"),
    [
        ("empty", "login_failed"),
        ("wrong", "login_failed"),
        ("offline", "cannot_connect"),
        ("storage", "account_storage_error"),
        ("superseded", "config_incorrect"),
    ],
)
async def test_options_reject_failed_account_change(
    options_login: AsyncMock,
    scenario: str,
    error: str,
) -> None:
    """Keep live clients intact on rejected, failed or superseded logins."""
    handler = MideaLanOptionsFlowHandler(
        SimpleNamespace(
            data={CONF_TYPE: DeviceType.E3, CONF_IP_ADDRESS: "192.0.2.1"},
            options={},
        ),
    )
    handler.hass = make_flow().hass
    data = {
        CLOUD_CREDENTIALS: {CONF_ACCOUNT: "original"},
        CLOUD_CLIENTS: {"active": Mock()},
    }
    handler.hass.data[DOMAIN] = data
    handler.hass.async_add_executor_job.return_value = {}
    if scenario == "offline":
        options_login.side_effect = TimeoutError
    elif scenario == "wrong":
        options_login.return_value = False
    elif scenario == "storage":
        handler.hass.async_add_executor_job.side_effect = [{}, PermissionError, {}]
    elif scenario == "superseded":
        options_login.side_effect = lambda: (
            data.update(account_revision=object()) or True
        )
    result = await handler.async_step_init(
        {
            CONF_ACCOUNT: " " if scenario == "empty" else "new@example.invalid",
            CONF_PASSWORD: "example",
            CONF_SERVER: DEFAULT_CLOUD,
            CONF_REFRESH_INTERVAL: 45,
        },
    )
    assert result["errors"] == {"base": error}
    assert data[CLOUD_CREDENTIALS] == {CONF_ACCOUNT: "original"}
    assert "active" in handler.hass.data[DOMAIN][CLOUD_CLIENTS]
    assert CONF_PASSWORD not in result["data_schema"]({})
    handler.hass.config_entries.async_entries.assert_not_called()


def test_captured_report_survives_sensor_deselection() -> None:
    """A report-only entry remains a cloud consumer until it unloads."""
    hass = make_flow().hass
    hass.data[DOMAIN] = {}
    entry = Mock(
        entry_id="report",
        disabled_by=None,
        state=ConfigEntryState.SETUP_IN_PROGRESS,
        data={CONF_TYPE: DeviceType.E3},
        options={CONF_SENSORS: ["water_usage_daily"]},
    )
    with patch.dict(
        cloud._REPORT_FACTORIES,
        {"water_usage_daily": Mock(return_value=Mock())},
    ):
        cloud.create_cloud_report_coordinator(
            hass,
            entry,
            DEVICE_ID,
            "Device",
            "water_usage_daily",
        )
    entry.options = {}
    assert config_flow._uses_cloud_account(hass, entry)
    entry.async_on_unload.call_args.args[0]()
    assert not config_flow._uses_cloud_account(hass, entry)


@pytest.mark.usefixtures("options_login")
async def test_options_flow_submit_saves_account() -> None:
    """Persist a cloud account entered in the device options to the store."""
    handler = MideaLanOptionsFlowHandler(
        SimpleNamespace(data={CONF_TYPE: 0xAC}, options={}),
    )
    handler.hass = SimpleNamespace(
        data={},
        config_entries=Mock(async_entries=Mock(return_value=[])),
        async_add_executor_job=AsyncMock(return_value={}),
    )
    result = await handler.async_step_init(
        {
            CONF_REFRESH_INTERVAL: 30,
            CONF_ACCOUNT: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERVER: "美的美居",
        },
    )
    # The account lives only in the shared store; it is stripped from the entry
    # options so there is a single source of truth. Unrelated options stay.
    assert result["data"] == {CONF_REFRESH_INTERVAL: 30}
    # The save reads the shared store first (to preserve a hidden report-only
    # server), then writes the entered account; with an empty store the entered
    # server is saved as-is.
    assert handler.hass.async_add_executor_job.await_args_list == [
        call(config_flow.load_account_credentials, handler.hass),
        call(
            config_flow.save_account_credentials,
            handler.hass,
            "user@example.com",
            "secret",
            "美的美居",
            None,
        ),
    ]


@pytest.mark.usefixtures("options_login")
async def test_options_flow_keeps_stored_report_server_on_default_resubmit() -> None:
    """Keep a stored report-only server when the prefilled default is re-submitted."""
    handler = MideaLanOptionsFlowHandler(
        SimpleNamespace(data={CONF_TYPE: 0xAC}, options={}),
    )
    handler.hass = SimpleNamespace(
        data={},
        config_entries=Mock(async_entries=Mock(return_value=[])),
        async_add_executor_job=AsyncMock(
            return_value={
                CONF_ACCOUNT: "user@example.com",
                CONF_PASSWORD: "stored-pass",
                CONF_SERVER: "NetHome Plus",
            },
        ),
    )
    result = await handler.async_step_init(
        {
            CONF_REFRESH_INTERVAL: 30,
            CONF_ACCOUNT: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERVER: DEFAULT_CLOUD,
        },
    )
    assert result["data"] == {CONF_REFRESH_INTERVAL: 30}
    # The account is unchanged and the form only resubmitted the prefilled
    # DEFAULT_CLOUD, so the hidden report-only server is preserved rather than
    # overwritten with the fallback.
    assert handler.hass.async_add_executor_job.await_args_list == [
        call(config_flow.load_account_credentials, handler.hass),
        call(
            config_flow.save_account_credentials,
            handler.hass,
            "user@example.com",
            "secret",
            "NetHome Plus",
            None,
        ),
    ]


@pytest.mark.usefixtures("options_login")
async def test_options_flow_honors_explicit_e3_server_change() -> None:
    """Save an E3 user's explicit DEFAULT_CLOUD pick over a stored report server."""
    handler = MideaLanOptionsFlowHandler(
        SimpleNamespace(data={CONF_TYPE: DeviceType.E3}, options={}),
    )
    handler.hass = SimpleNamespace(
        data={},
        config_entries=Mock(async_entries=Mock(return_value=[])),
        async_add_executor_job=AsyncMock(
            return_value={
                CONF_ACCOUNT: "user@example.com",
                CONF_PASSWORD: "stored-pass",
                CONF_SERVER: "NetHome Plus",
            },
        ),
    )
    result = await handler.async_step_init(
        {
            CONF_REFRESH_INTERVAL: 30,
            CONF_ACCOUNT: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERVER: DEFAULT_CLOUD,
        },
    )
    assert result["data"] == {CONF_REFRESH_INTERVAL: 30}
    # An E3 form lists every registered cloud, so submitting DEFAULT_CLOUD is a
    # deliberate change that must replace the stored report-only server rather
    # than be mistaken for the untouched prefill.
    assert handler.hass.async_add_executor_job.await_args_list == [
        call(config_flow.load_account_credentials, handler.hass),
        call(
            config_flow.save_account_credentials,
            handler.hass,
            "user@example.com",
            "secret",
            DEFAULT_CLOUD,
            None,
        ),
    ]


async def test_options_flow_tls_offers_cloud_control(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Offer the cloud-control toggle and prefill shared creds for a TLS device."""
    monkeypatch.setitem(
        config_flow.MIDEA_DEVICES,
        0xAC,
        {"name": "AC", "entities": {}},
    )
    entry = SimpleNamespace(
        data={
            CONF_TYPE: 0xAC,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "MODEL",
            CONF_SUBTYPE: 1,
            CONF_IP_ADDRESS: "192.0.2.1",
            CONF_TLS: True,
        },
        options={},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(
        data={},
        async_add_executor_job=AsyncMock(
            return_value={
                CONF_ACCOUNT: "stored@example.com",
                CONF_PASSWORD: "stored-pass",
                CONF_SERVER: DEFAULT_CLOUD,
            },
        ),
    )
    result = await handler.async_step_init()
    schema = result["data_schema"]
    # The toggle defaults off and the shared account prefills the cloud fields.
    defaults = schema({CONF_IP_ADDRESS: "192.0.2.1", CONF_REFRESH_INTERVAL: 30})
    assert defaults[CONF_CLOUD_CONTROL] is False
    assert defaults[CONF_ACCOUNT] == "stored@example.com"
    assert CONF_PASSWORD not in defaults
    assert defaults[CONF_SERVER] == DEFAULT_CLOUD
    # And the user can switch it on.
    enabled = schema(
        {
            CONF_IP_ADDRESS: "192.0.2.1",
            CONF_REFRESH_INTERVAL: 30,
            CONF_CLOUD_CONTROL: True,
        },
    )
    assert enabled[CONF_CLOUD_CONTROL] is True


@pytest.mark.parametrize(
    ("server", "expected"),
    [("NetHome Plus", "NetHome Plus"), ("removed", DEFAULT_CLOUD)],
)
@patch.object(cloud.MideaAirCloud, "enable_cloud_control", new=Mock(), create=True)
async def test_options_flow_tls_prefill(
    monkeypatch: pytest.MonkeyPatch,
    server: str,
    expected: str,
) -> None:
    """Preserve direct relay choices and ignore removed services."""
    monkeypatch.setitem(
        config_flow.MIDEA_DEVICES,
        0xAC,
        {"name": "AC", "entities": {}},
    )
    entry = SimpleNamespace(
        data={
            CONF_TYPE: 0xAC,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "MODEL",
            CONF_SUBTYPE: 1,
            CONF_IP_ADDRESS: "192.0.2.1",
            CONF_TLS: True,
        },
        options={},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(
        data={},
        async_add_executor_job=AsyncMock(
            return_value={
                CONF_ACCOUNT: "stored@example.com",
                CONF_PASSWORD: "stored-pass",
                CONF_SERVER: server,
            },
        ),
    )
    result = await handler.async_step_init()
    defaults = result["data_schema"](
        {CONF_IP_ADDRESS: "192.0.2.1", CONF_REFRESH_INTERVAL: 30},
    )
    assert defaults[CONF_SERVER] == expected


def test_ca_options_flow_migrates_legacy_mode_switch_selections() -> None:
    """Keep the three old opt-ins selected under their canonical entity keys."""
    entry = SimpleNamespace(
        data={
            CONF_TYPE: DeviceType.CA,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "310Z999Z",
            CONF_SUBTYPE: 56,
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={
            CONF_IP_ADDRESS: "192.0.2.9",
            CONF_REFRESH_INTERVAL: 15,
            CONF_SENSORS: ["refrigerator_actual_temp"],
            CONF_SWITCHES: [
                "refrigeracao_rapida",
                "congelamento_rapido",
                "modo_ferias",
            ],
            CONF_CUSTOMIZE: "{}",
        },
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(data={})

    result = asyncio.run(handler.async_step_init())
    schema = result["data_schema"].schema
    switch_field = next(field for field in schema if field.schema == CONF_SWITCHES)
    sensor_field = next(field for field in schema if field.schema == CONF_SENSORS)

    assert set(switch_field.default()) == {
        "storage_mode",
        "freezing_mode",
        "holiday_mode",
    }
    assert sensor_field.default() == ["refrigerator_actual_temp"]


def test_ca_options_flow_excludes_toshiba_modes() -> None:
    """Do not offer standard Midea mode controls for Toshiba CA entries."""
    entry = SimpleNamespace(
        data={
            CONF_TYPE: DeviceType.CA,
            CONF_DEVICE_ID: DEVICE_ID,
            CONF_MODEL: "TOSHIBA",
            CONF_SUBTYPE: 1,
            CONF_MANUFACTURER_CODE: "0008",
            CONF_IP_ADDRESS: "192.0.2.1",
        },
        options={},
    )
    handler = MideaLanOptionsFlowHandler(entry)
    handler.hass = SimpleNamespace(data={})

    result = asyncio.run(handler.async_step_init())
    schema = result["data_schema"].schema
    assert all(field.schema != CONF_SWITCHES for field in schema)


@pytest.mark.parametrize("server", ["SmartHome", "Toshiba Iolife"])
@patch.object(cloud.MideaAirCloud, "enable_cloud_control", new=Mock(), create=True)
async def test_explicit_v3_cloud_only(server: str) -> None:
    """Bypass cached LAN keys and save only after a decoded cloud reply."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: server,
                CONF_ACCOUNT: "user",
                CONF_PASSWORD: "password",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow._get_cloud_device_info = AsyncMock(
        return_value={"name": "Device", "type": 0xAC},
    )
    flow._check_key_from_cloud = AsyncMock()
    appliance = Mock()
    appliance.build_query.return_value = [Mock()]
    appliance.build_query.return_value[0].serialize.return_value = b"query"
    appliance.process_message.return_value = {"power": False}
    flow.hass.async_add_executor_job.return_value = appliance
    sender = AsyncMock(side_effect=[None, b"reply"])
    selection = {CONF_DEVICE: DEVICE_ID, CONF_CLOUD_CONTROL: True}
    with patch.object(
        config_flow,
        "account_cloud_sender",
        return_value=sender,
    ) as factory:
        result = await flow.async_step_auto(selection)
        assert result["errors"] == {"base": "cloud_query_failed"}
        assert (
            result["data_schema"]({CONF_DEVICE: DEVICE_ID})[CONF_CLOUD_CONTROL] is False
        )
        result = await flow.async_step_auto(selection)
    expected = call(
        flow.hass,
        DEVICE_ID,
        {CONF_ACCOUNT: "user", CONF_PASSWORD: "password", CONF_SERVER: server},
    )
    assert factory.call_args_list == [expected, expected]
    assert result["data"][CONF_CLOUD_CONTROL] is True
    assert result["data"][CONF_CLOUD_NAME] == server
    assert result["data"][CONF_TOKEN] == result["data"][CONF_KEY] == ""
    assert CONF_PASSWORD not in result["data"]
    flow._check_key_from_cloud.assert_not_awaited()
    appliance.process_message.assert_called_once_with(b"reply")


async def test_cloud_only_setup_rejections() -> None:
    """Reject unsupported devices and unverified cloud responses."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device()}
    selection = {CONF_DEVICE: DEVICE_ID, CONF_CLOUD_CONTROL: True}
    result = await flow.async_step_auto(selection)
    assert result["errors"]["base"] == "config_incorrect"
    flow.devices[DEVICE_ID][CONF_PROTOCOL] = ProtocolVersion.V3
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                CONF_SERVER: "Toshiba Iolife",
                CONF_ACCOUNT: "u",
                CONF_PASSWORD: "p",
            },
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow._get_cloud_device_info = AsyncMock(return_value=None)
    result = await flow.async_step_auto(selection)
    assert result["errors"]["base"] == "config_incorrect"
    flow._get_cloud_device_info.return_value = {"type": 0xAC}
    with patch.object(
        config_flow,
        "account_cloud_sender",
        return_value=None,
    ) as factory:
        result = await flow.async_step_auto(selection)
        assert result["errors"]["base"] == "cannot_connect"
        factory.return_value = AsyncMock()
        flow.hass.async_add_executor_job.return_value = None
        result = await flow.async_step_auto(selection)
        assert result["errors"]["base"] == "config_incorrect"
        flow.hass.async_add_executor_job.side_effect = ValueError
        result = await flow.async_step_auto(selection)
        assert result["errors"]["base"] == "cloud_invalid_response"


@pytest.mark.parametrize(
    ("server", "kind", "model", "subtype"),
    [("SmartHome", 0xC1, "2760002B", 0), ("Toshiba Iolife", 0xDB, "0000000C", 9216)],
)
async def test_cloud_only_real_device_probe(
    server: str,
    kind: int,
    model: str,
    subtype: int,
) -> None:
    """Exercise the actual query and response decoders before saving the entry."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    device = discovered_device(protocol=ProtocolVersion.V3, device_type=kind)
    device[CONF_MODEL] = model
    device["device_subtype"] = subtype
    flow.devices = {DEVICE_ID: device}
    flow.hass.data = {
        DOMAIN: {
            "login_data": {CONF_SERVER: server, CONF_ACCOUNT: "u", CONF_PASSWORD: "p"},
            "login_mode": "input",
        },
    }
    flow.cloud = Mock()
    flow._get_cloud_device_info = AsyncMock(
        return_value={
            "name": "Device",
            "type": kind,
            "manufacturer_code": "0008" if kind == 0xDB else "0000",
        },
    )
    flow.hass.async_add_executor_job.side_effect = lambda fn, *args: fn(*args)
    if kind == 0xDB:
        body = bytearray(47)
        body[19], body[22] = 18, 0x50
        reply = bytes(encode_toshiba_frame(kind, 3, body))
    else:
        frame = bytearray(
            [0xAA, 40, kind, 0, 0, 0, 0, 0, 3, MessageType.query, 1, 0, 5],
        ) + bytes(27)
        reply = bytes(frame) + bytes([MessageBase.checksum(frame)])
    sender = AsyncMock(return_value=reply)
    with patch.object(
        config_flow,
        "account_cloud_sender",
        return_value=sender,
    ) as factory:
        result = await flow.async_step_auto(
            {CONF_DEVICE: DEVICE_ID, CONF_CLOUD_CONTROL: True},
        )
    assert result["data"][CONF_CLOUD_CONTROL] is True
    factory.assert_called_once_with(
        flow.hass,
        DEVICE_ID,
        {CONF_ACCOUNT: "u", CONF_PASSWORD: "p", CONF_SERVER: server},
    )
    assert result["data"][CONF_SUBTYPE] == subtype
    sender.assert_awaited_once()
    assert sender.await_args is not None
    assert sender.await_args.args[0].startswith(
        b"\x55\xaa" if kind == 0xDB else b"\xaa",
    )


async def test_cloud_only_rejects_short_c1_reply() -> None:
    """A C1 decoder can derive an off status without decoding a single field."""
    flow = make_flow()
    device = discovered_device(protocol=ProtocolVersion.V3, device_type=DeviceType.C1)
    flow.found_device = {**device, CONF_DEVICE_ID: DEVICE_ID, CONF_MODEL: "2760002B"}
    flow.available_device = {DEVICE_ID: "Device"}
    flow.hass.async_add_executor_job.side_effect = lambda fn, *args: fn(*args)
    login = {CONF_ACCOUNT: "u", CONF_PASSWORD: "p", CONF_SERVER: "SmartHome"}
    frame = bytes(
        [0xAA, 13, DeviceType.C1, 0, 0, 0, 0, 0, 3, MessageType.query, 1, 0, 5],
    )
    sender = AsyncMock(return_value=frame + bytes([MessageBase.checksum(frame)]))
    with patch.object(config_flow, "account_cloud_sender", return_value=sender):
        result = await flow._add_cloud_only(device, login)
    assert result["errors"] == {"base": "cloud_query_failed"}


async def test_unavailable_cloud_transport_does_not_offer_opt_in() -> None:
    """Older library versions cannot relay direct cloud services."""
    flow = make_flow()
    flow.available_device = {DEVICE_ID: "Device"}
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    with patch.object(config_flow, "_supports_transparent_send", return_value=False):
        result = await flow.async_step_auto(error="token_unavailable")
    assert result["errors"] == {"base": "token_unavailable"}
    assert CONF_CLOUD_CONTROL not in result["data_schema"].schema


async def test_preserve_lan_probe_failure() -> None:
    """An explicit rejection survives a later fallback and a cloud retry."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.available_device = {DEVICE_ID: "Device"}
    flow.hass.data = {
        DOMAIN: {
            "login_mode": "input",
            "login_data": {
                CONF_SERVER: "SmartHome",
                CONF_ACCOUNT: "u",
                CONF_PASSWORD: "p",
            },
        },
    }
    flow.cloud = Mock()
    flow.cloud.get_cloud_keys = AsyncMock(
        return_value={1: {"token": "00", "key": "11"}},
    )
    flow._get_cloud_device_info = AsyncMock(return_value={"type": 0xAC})
    flow.hass.async_add_executor_job.return_value = {}
    flow._try_connect_device = AsyncMock(return_value=False)
    with patch.object(config_flow, "MideaDevice") as device:
        device.return_value.last_connection_error = SetupFailure(
            "token_auth",
            "token_auth_failed",
        )
        result = await flow.async_step_auto({CONF_DEVICE: DEVICE_ID})
    assert result["errors"] == {"base": "token_auth_failed"}
    appliance = Mock()
    appliance.build_query.return_value = [Mock()]
    appliance.build_query.return_value[0].serialize.return_value = b"query"
    appliance.process_message.return_value = {"power": False}
    flow.hass.async_add_executor_job.return_value = appliance
    selection = {CONF_DEVICE: DEVICE_ID, CONF_CLOUD_CONTROL: True}
    with patch.object(
        config_flow,
        "account_cloud_sender",
        return_value=AsyncMock(side_effect=[TimeoutError, CloudError, b"reply"]),
    ):
        assert (await flow.async_step_auto(selection))["errors"] == {
            "base": "cloud_query_timeout",
        }
        assert (await flow.async_step_auto(selection))["errors"] == {
            "base": "cloud_query_failed",
        }
        detail = (await flow.async_step_auto(selection))["data"]["last_lan_error"]
    assert detail["code"] == "token_auth_failed"
    assert detail["method"] == 1
    assert "token" not in detail
    assert "key" not in detail


async def test_empty_lookup_with_no_default() -> None:
    """A missing credential and an unexpected local failure have distinct errors."""
    flow = make_flow()
    flow.devices = {DEVICE_ID: discovered_device(protocol=ProtocolVersion.V3)}
    flow.available_device = {DEVICE_ID: "Device"}
    flow.cloud = Mock()
    flow.cloud.get_cloud_keys = AsyncMock(return_value={})
    result = await flow._check_key_from_cloud(DEVICE_ID, default_key=False)
    assert result == {"error": "token_unavailable"}
    form = await flow._report_lan_failure(DEVICE_ID, {"error": "unexpected"})
    assert form["errors"] == {"base": "lan_unknown_error"}


async def test_cloud_probe_transport_errors() -> None:
    """Surface swallowed timeouts and interrupted HTTP payloads in the form."""
    flow = make_flow()
    flow.found_device = {
        CONF_DEVICE_ID: DEVICE_ID,
        CONF_TYPE: 0xAC,
        CONF_IP_ADDRESS: "192.0.2.1",
        CONF_PORT: 6444,
        CONF_MODEL: "AC",
    }
    flow.available_device = {DEVICE_ID: "Device"}
    appliance = Mock()
    appliance.build_query.return_value = [Mock()]
    appliance.build_query.return_value[0].serialize.return_value = b"query"
    flow.hass.async_add_executor_job.return_value = appliance
    login = {CONF_ACCOUNT: "u", CONF_PASSWORD: "p", CONF_SERVER: "SmartHome"}
    session = Mock()
    session.request = AsyncMock(side_effect=TimeoutError)
    client = cloud.get_midea_cloud("SmartHome", session, "u", "p")
    assert client is not None
    sender = cloud._CloudSender(client, DEVICE_ID)

    async def send(_device: int, _frame: bytes) -> None:
        await client._api_request("/v1/appliance/transparent/send", {})

    with (
        patch.object(config_flow, "account_cloud_sender", return_value=sender),
        patch.object(client, "login_with_backoff", return_value=True),
        patch.object(client, "send_transparent", side_effect=send),
    ):
        for failure, expected in (
            (TimeoutError, "cloud_query_timeout"),
            (config_flow.ClientPayloadError, "cloud_invalid_response"),
        ):
            session.request.side_effect = failure
            form = await flow._add_cloud_only({}, login)
            assert form["errors"] == {"base": expected}


def test_setup_diagnostics_show_codes_in_every_language() -> None:
    """Keep translated setup explanations traceable to library diagnostics."""
    codes = {
        *ConnectionErrorCode,
        CloudErrorCode.CLOUD_LOGIN_FAILED,
        CloudErrorCode.CLOUD_UNAVAILABLE,
        CloudErrorCode.CLOUD_TIMEOUT,
        CloudErrorCode.CLOUD_API_ERROR,
        CloudErrorCode.DEVICE_NOT_BOUND,
        CloudErrorCode.TOKEN_UNAVAILABLE,
        CloudErrorCode.TOKEN_INVALID,
        CloudErrorCode.TLS_CERT_FAILED,
        CloudErrorCode.CLOUD_QUERY_FAILED,
        CloudErrorCode.CLOUD_QUERY_TIMEOUT,
        CloudErrorCode.CLOUD_INVALID_RESPONSE,
    }
    directory = Path(config_flow.__file__).parent / "translations"
    files = sorted(directory.glob("*.json"))
    assert files
    for path in files:
        errors = json.loads(path.read_text(encoding="utf-8"))["config"]["error"]
        for code in codes:
            assert errors[code].endswith(f" [{code}]"), (path.name, code)
