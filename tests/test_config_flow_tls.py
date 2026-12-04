"""Tests for the TLS (udp_version >= 4) device path in the config flow.

These cover the certificate-provisioning branch added for udp_version >= 4
devices, which authenticate with an app certificate instead of a token/key.
Kept in a dedicated module so it does not collide with the broader
``test_config_flow.py`` coverage suite.
"""

from typing import Any
from unittest.mock import AsyncMock, Mock, patch

from aiohttp import ClientPayloadError
from homeassistant.const import (
    CONF_DEVICE,
    CONF_DEVICE_ID,
    CONF_IP_ADDRESS,
    CONF_NAME,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_TOKEN,
    CONF_TYPE,
)
from midealan.device import ProtocolVersion
from midealan.tls import CertBundle, generate_ec_keypair

from custom_components.midea_ac_lan.config_flow import MideaLanConfigFlow
from custom_components.midea_ac_lan.const import (
    CONF_CLOUD_NAME,
    CONF_KEY,
    CONF_MANUFACTURER_CODE,
    CONF_MODEL,
    CONF_SN8,
    CONF_SUBTYPE,
    CONF_TLS,
    DOMAIN,
)

_DEVICE_ID = 42


def _make_bundle() -> CertBundle:
    """Build small certificate material for config-flow tests."""
    return CertBundle(
        cert_private_key=generate_ec_keypair(),
        app_cert=b"app-cert",
        center_cert=b"center-cert",
        root_cert=b"root-cert",
        ap_private_key="ap-key",
        key_id="key-id",
    )


def _tls_device() -> dict[str, Any]:
    """Return a discovered TLS device dict (empty SN, sn_encrypted flagged)."""
    return {
        CONF_TYPE: 0xE3,
        CONF_PROTOCOL: ProtocolVersion.V3,
        CONF_IP_ADDRESS: "192.0.2.10",
        CONF_PORT: 6444,
        CONF_MODEL: "JSLQ27M10SPlus",
        "mac": "aabbccddeeff",
        "sn": "",
        "sn_encrypted": True,
    }


def _flow() -> MideaLanConfigFlow:
    """Build a config flow with cloud login state prepared for a TLS add."""
    flow = MideaLanConfigFlow()
    flow.hass = Mock()
    flow.hass.data = {
        DOMAIN: {
            "login_data": {
                "server": "SmartHome",
            },
        },
    }
    # Run executor jobs inline so _save_device_config runs.
    flow.hass.async_add_executor_job = AsyncMock(
        side_effect=lambda func, *args: func(*args),
    )
    flow.devices = {_DEVICE_ID: _tls_device()}
    flow.found_device = {CONF_SUBTYPE: 3}
    flow.supports = {0xE3: "E3 Device"}
    return flow


async def test_tls_device_no_cloud_returns_to_auto() -> None:
    """Fall back to the auto step when cloud login is missing."""
    flow = _flow()
    flow.cloud = None
    with patch.object(
        flow,
        "async_step_auto",
        new_callable=AsyncMock,
        return_value="auto",
    ) as auto:
        assert await flow._async_add_tls_device(_DEVICE_ID, _tls_device()) == "auto"
    assert auto.await_args is not None
    assert "Cloud login is required" in auto.await_args.kwargs["error"]


async def test_tls_device_uses_supplied_stored_certificate() -> None:
    """A restored bundle does not require another cloud certificate request."""
    flow = _flow()
    flow.cloud = None
    bundle = _make_bundle()
    with (
        patch.object(MideaLanConfigFlow, "_try_connect_device", return_value=True),
        patch.object(flow, "_save_device_config"),
        patch(
            "custom_components.midea_ac_lan.config_flow.cert_bundle_to_storage",
            return_value={},
        ),
        patch.object(
            flow,
            "async_create_entry",
            side_effect=lambda **kwargs: kwargs,
        ),
    ):
        result = await flow._async_add_tls_device(
            _DEVICE_ID,
            _tls_device(),
            bundle,
        )
    assert result["data"][CONF_TLS] is True


async def test_tls_device_apply_cert_none_returns_to_auto() -> None:
    """Fall back to the auto step when the cloud cannot provision a cert."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.apply_cert = AsyncMock(return_value=None)
    with patch.object(
        flow,
        "async_step_auto",
        new_callable=AsyncMock,
        return_value="auto",
    ) as auto:
        assert await flow._async_add_tls_device(_DEVICE_ID, _tls_device()) == "auto"
    assert auto.await_args is not None
    assert "personal Midea account" in auto.await_args.kwargs["error"]


async def test_tls_device_interrupted_cert_response_returns_to_auto() -> None:
    """Keep an interrupted cloud response inside the retryable config flow."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.apply_cert = AsyncMock(side_effect=ClientPayloadError)
    with patch.object(
        flow,
        "async_step_auto",
        new_callable=AsyncMock,
        return_value="auto",
    ) as auto:
        assert await flow._async_add_tls_device(_DEVICE_ID, _tls_device()) == "auto"
    auto.assert_awaited_once_with(
        error="Certificate provisioning failed; please retry",
    )


async def test_tls_device_connect_failure_returns_to_auto() -> None:
    """Fall back to the auto step when the connection test fails."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.apply_cert = AsyncMock(return_value=_make_bundle())
    with (
        patch.object(MideaLanConfigFlow, "_try_connect_device", return_value=False),
        patch.object(
            flow,
            "async_step_auto",
            new_callable=AsyncMock,
            return_value="auto",
        ) as auto,
    ):
        assert await flow._async_add_tls_device(_DEVICE_ID, _tls_device()) == "auto"
    assert auto.await_args is not None
    error = auto.await_args.kwargs["error"]
    assert f"Can't connect to TLS device {_DEVICE_ID}" in error


async def test_try_connect_device_awaits_and_closes() -> None:
    """Run the async connection test and always release its stream."""
    device = Mock()
    device.connect = AsyncMock(return_value=True)

    assert await MideaLanConfigFlow._try_connect_device(device)

    device.connect.assert_awaited_once_with()
    device.close_socket.assert_called_once_with()


async def test_tls_device_success_creates_entry() -> None:
    """Create a TLS entry and persist its certificate material."""
    flow = _flow()
    flow.cloud = Mock()
    bundle = _make_bundle()
    flow.cloud.apply_cert = AsyncMock(return_value=bundle)

    with (
        patch.object(MideaLanConfigFlow, "_try_connect_device", return_value=True),
        patch.object(flow, "_save_device_config") as save,
        patch(
            "custom_components.midea_ac_lan.config_flow.cert_bundle_to_storage",
            return_value={"tls": "value"},
        ) as serialize,
        patch.object(
            flow,
            "async_create_entry",
            side_effect=lambda **kwargs: kwargs,
        ) as create_entry,
    ):
        result = await flow._async_add_tls_device(_DEVICE_ID, _tls_device())

    created = create_entry.call_args.kwargs
    assert result == created
    data = created["data"]
    assert data[CONF_TLS] is True
    assert data[CONF_TOKEN] == ""
    assert data[CONF_KEY] == ""
    assert data[CONF_DEVICE_ID] == _DEVICE_ID
    assert data[CONF_CLOUD_NAME] == "SmartHome"
    assert "options" not in created
    save.assert_called_once()
    serialize.assert_called_once_with(bundle)
    assert save.call_args.args[0]["tls"] == "value"


async def test_tls_device_success_default_name() -> None:
    """Use the supported-device label when the cloud returns no name."""
    flow = _flow()
    flow.found_device = {}
    flow.cloud = Mock()
    flow.cloud.apply_cert = AsyncMock(return_value=_make_bundle())
    with (
        patch.object(MideaLanConfigFlow, "_try_connect_device", return_value=True),
        patch.object(flow, "_save_device_config"),
        patch(
            "custom_components.midea_ac_lan.config_flow.cert_bundle_to_storage",
            return_value={},
        ),
        patch.object(
            flow,
            "async_create_entry",
            side_effect=lambda **kwargs: kwargs,
        ),
    ):
        result = await flow._async_add_tls_device(_DEVICE_ID, _tls_device())
    assert result["title"] == "E3 Device"
    assert result["data"][CONF_NAME] == "E3 Device"
    assert result["data"][CONF_SUBTYPE] == 0


async def test_tls_device_success_preserves_manual_name() -> None:
    """Use the name entered before manual TLS setup delegated to auto flow."""
    flow = _flow()
    flow.manual_device_name = "Kitchen heater"
    flow.manual_device_model = "JSLQ27M10SPlus"
    flow.manual_device_subtype = 0
    flow.cloud = Mock()
    flow.cloud.apply_cert = AsyncMock(return_value=_make_bundle())
    with (
        patch.object(MideaLanConfigFlow, "_try_connect_device", return_value=True),
        patch.object(flow, "_save_device_config"),
        patch(
            "custom_components.midea_ac_lan.config_flow.cert_bundle_to_storage",
            return_value={},
        ),
        patch.object(
            flow,
            "async_create_entry",
            side_effect=lambda **kwargs: kwargs,
        ),
    ):
        result = await flow._async_add_tls_device(_DEVICE_ID, _tls_device())

    assert result["title"] == "Kitchen heater"
    assert result["data"][CONF_NAME] == "Kitchen heater"
    assert result["data"][CONF_MODEL] == "JSLQ27M10SPlus"
    assert result["data"][CONF_SUBTYPE] == 0


async def test_auto_step_routes_tls_device() -> None:
    """async_step_auto dispatches a discovered TLS device to the TLS add path."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.get_account_device_info = AsyncMock(return_value={"model_number": 3})
    flow._check_cloud_login = AsyncMock(return_value=True)  # type: ignore[method-assign]
    with (
        patch.object(
            flow,
            "_load_device_config",
            return_value={},
        ),
        patch.object(
            flow,
            "_async_add_tls_device",
            new_callable=AsyncMock,
            return_value="tls",
        ) as tls_add,
    ):
        result = await flow.async_step_auto({CONF_DEVICE: _DEVICE_ID})
    assert result == "tls"
    tls_add.assert_awaited_once()
    assert tls_add.await_args is not None
    assert tls_add.await_args.args[0] == _DEVICE_ID


async def test_manual_step_routes_tls_device_to_certificate_flow() -> None:
    """Manual IP setup dispatches a TLS-only device to certificate setup."""
    flow = _flow()
    flow.devices = {}
    flow.hass.async_add_executor_job = AsyncMock(
        return_value={_DEVICE_ID: _tls_device()},
    )
    flow.async_step_auto = AsyncMock(return_value="tls")  # type: ignore[method-assign]
    flow._check_key_from_cloud = AsyncMock()  # type: ignore[method-assign]
    flow._try_connect_device = AsyncMock()  # type: ignore[method-assign]
    user_input = {
        CONF_NAME: "TLS device",
        CONF_DEVICE_ID: _DEVICE_ID,
        CONF_TYPE: 0xE3,
        CONF_PROTOCOL: ProtocolVersion.V3,
        CONF_IP_ADDRESS: "192.0.2.10",
        CONF_PORT: 6444,
        CONF_MODEL: "JSLQ27M10SPlus",
        CONF_SUBTYPE: 0,
        CONF_TOKEN: "",
        CONF_KEY: "",
    }

    assert await flow.async_step_manually(user_input) == "tls"

    flow.async_step_auto.assert_awaited_once_with({CONF_DEVICE: _DEVICE_ID})
    flow._check_key_from_cloud.assert_not_awaited()
    flow._try_connect_device.assert_not_awaited()
    assert flow.available_device == {_DEVICE_ID: f"{_DEVICE_ID} (E3 Device)"}
    assert flow.manual_device_name == "TLS device"
    assert flow.manual_device_model == "JSLQ27M10SPlus"
    assert flow.manual_device_subtype == 0


async def test_manual_step_rejects_tls_identity_edits() -> None:
    """Reject type and port edits instead of silently ignoring them."""
    flow = _flow()
    flow.devices = {_DEVICE_ID: _tls_device()}
    input_data = {
        CONF_NAME: "TLS device",
        CONF_DEVICE_ID: _DEVICE_ID,
        CONF_TYPE: 0xAC,
        CONF_PROTOCOL: ProtocolVersion.V3,
        CONF_IP_ADDRESS: "192.0.2.10",
        CONF_PORT: 6445,
        CONF_MODEL: "JSLQ27M10SPlus",
        CONF_SUBTYPE: 0,
        CONF_TOKEN: "",
        CONF_KEY: "",
    }

    assert (await flow.async_step_manually(input_data))["errors"] == {
        "base": "type MUST be 227",
    }

    input_data[CONF_TYPE] = 0xE3
    assert (await flow.async_step_manually(input_data))["errors"] == {
        "base": "port MUST be 6444",
    }


async def test_auto_step_reuses_stored_tls_certificate() -> None:
    """Re-adding a TLS device restores its certificate before token handling."""
    flow = _flow()
    flow.cloud = None
    bundle = _make_bundle()
    storage = {
        CONF_NAME: "Stored TLS device",
        CONF_SUBTYPE: 3,
        CONF_CLOUD_NAME: "SmartHome",
    }
    with (
        patch.object(flow, "_load_device_config", return_value=storage),
        patch(
            "custom_components.midea_ac_lan.config_flow.cert_bundle_from_storage",
            return_value=bundle,
        ) as restore,
        patch.object(
            flow,
            "_async_add_tls_device",
            new_callable=AsyncMock,
            return_value="tls",
        ) as tls_add,
    ):
        assert await flow.async_step_auto({CONF_DEVICE: _DEVICE_ID}) == "tls"
    restore.assert_called_once_with(storage)
    tls_add.assert_awaited_once_with(_DEVICE_ID, flow.devices[_DEVICE_ID], bundle)
    assert flow.found_device[CONF_NAME] == "Stored TLS device"


async def test_auto_step_reprovisions_damaged_tls_certificate() -> None:
    """A damaged TLS record never falls back to classic token/key setup."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.get_account_device_info = AsyncMock(return_value={"model_number": 3})
    storage = {
        CONF_NAME: "Stored TLS device",
        CONF_SUBTYPE: 3,
        CONF_SN8: "stored01",
        CONF_MANUFACTURER_CODE: "stored-vendor",
        CONF_CLOUD_NAME: "SmartHome",
        CONF_TOKEN: "",
        CONF_KEY: "",
        "tls_cert_private_key": "damaged",
    }
    with (
        patch.object(flow, "_load_device_config", return_value=storage),
        patch.object(
            flow,
            "_async_add_tls_device",
            new_callable=AsyncMock,
            return_value="tls",
        ) as tls_add,
        patch.object(
            flow,
            "async_step_manually",
            new_callable=AsyncMock,
        ) as manual,
    ):
        assert await flow.async_step_auto({CONF_DEVICE: _DEVICE_ID}) == "tls"
    tls_add.assert_awaited_once_with(_DEVICE_ID, flow.devices[_DEVICE_ID])
    manual.assert_not_awaited()
    assert flow.found_device[CONF_NAME] == "Stored TLS device"
    assert flow.found_device[CONF_SUBTYPE] == 3
    assert flow.found_device[CONF_SN8] == "stored01"
    assert flow.found_device[CONF_MANUFACTURER_CODE] == "stored-vendor"
    assert flow.found_device[CONF_CLOUD_NAME] == "SmartHome"


async def test_auto_step_merges_partial_cloud_tls_metadata() -> None:
    """Fresh cloud values override stored TLS metadata without erasing fallbacks."""
    flow = _flow()
    flow.cloud = Mock()
    flow.cloud.get_account_device_info = AsyncMock(
        return_value={
            "name": "Cloud TLS device",
            "model_number": None,
            "sn8": "cloud001",
            "manufacturer_code": None,
        },
    )
    storage = {
        CONF_NAME: "Stored TLS device",
        CONF_SUBTYPE: 3,
        CONF_SN8: "stored01",
        CONF_MANUFACTURER_CODE: "stored-vendor",
        CONF_CLOUD_NAME: "SmartHome",
        "tls_cert_private_key": "damaged",
    }
    with (
        patch.object(flow, "_load_device_config", return_value=storage),
        patch.object(
            flow,
            "_async_add_tls_device",
            new_callable=AsyncMock,
            return_value="tls",
        ) as tls_add,
        patch.object(
            flow,
            "async_step_manually",
            new_callable=AsyncMock,
        ) as manual,
    ):
        assert await flow.async_step_auto({CONF_DEVICE: _DEVICE_ID}) == "tls"
    tls_add.assert_awaited_once_with(_DEVICE_ID, flow.devices[_DEVICE_ID])
    manual.assert_not_awaited()
    assert flow.found_device[CONF_NAME] == "Cloud TLS device"
    assert flow.found_device[CONF_SUBTYPE] == 3
    assert flow.found_device[CONF_SN8] == "cloud001"
    assert flow.found_device[CONF_MANUFACTURER_CODE] == "stored-vendor"
    assert flow.found_device[CONF_CLOUD_NAME] == "SmartHome"
