"""Tests for persisted udp_version >= 4 certificate material."""

import base64

import pytest
from midealan.tls import CertBundle, generate_ec_keypair

from custom_components.midea_ac_lan.tls_storage import (
    cert_bundle_from_storage,
    cert_bundle_to_storage,
)


def _bundle() -> CertBundle:
    """Build certificate material without needing cloud-issued test fixtures."""
    return CertBundle(
        cert_private_key=generate_ec_keypair(),
        app_cert=b"app-certificate",
        center_cert=b"center-certificate",
        root_cert=b"root-certificate",
        ap_private_key="ap-private-key",
        key_id="test-key-id",
    )


def test_cert_bundle_storage_round_trip() -> None:
    """Restore the private key and every certificate field from JSON values."""
    original = _bundle()

    restored = cert_bundle_from_storage(cert_bundle_to_storage(original))

    assert restored is not None
    assert restored.cert_private_key.export_key(format="DER") == (
        original.cert_private_key.export_key(format="DER")
    )
    assert restored.app_cert == original.app_cert
    assert restored.center_cert == original.center_cert
    assert restored.root_cert == original.root_cert
    assert restored.ap_private_key == original.ap_private_key
    assert restored.key_id == original.key_id


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"tls_cert_private_key": "%%%"},
        {
            "tls_cert_private_key": "",
            "tls_app_cert": "YQ==",
            "tls_center_cert": "Yg==",
            "tls_root_cert": "Yw==",
            "tls_ap_private_key": "key",
            "tls_key_id": "id",
        },
    ],
)
def test_invalid_cert_storage_returns_none(data: dict[str, object]) -> None:
    """Missing or malformed key material is rejected."""
    assert cert_bundle_from_storage(data) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tls_cert_private_key", 123),
        ("tls_app_cert", ""),
        ("tls_ap_private_key", ""),
    ],
)
def test_invalid_complete_cert_storage_returns_none(
    field: str,
    value: object,
) -> None:
    """Reject wrong field types, empty certificates, and empty string fields."""
    stored: dict[str, object] = dict(cert_bundle_to_storage(_bundle()))
    stored[field] = value
    assert cert_bundle_from_storage(stored) is None


def test_public_only_cert_key_returns_none() -> None:
    """A public key cannot replace the private ECDH key in storage."""
    bundle = _bundle()
    stored = cert_bundle_to_storage(bundle)
    public_key = bundle.cert_private_key.public_key().export_key(format="DER")
    stored["tls_cert_private_key"] = base64.b64encode(public_key).decode("ascii")
    assert cert_bundle_from_storage(stored) is None
