"""Serialize certificate material for udp_version >= 4 LAN sessions."""

from __future__ import annotations

import base64
import binascii
from typing import TYPE_CHECKING

from Crypto.PublicKey import ECC  # ruff: ignore[suspicious-pycrypto-import]
from midealan.tls import CertBundle

if TYPE_CHECKING:
    from collections.abc import Mapping

_CERT_PRIVATE_KEY = "tls_cert_private_key"
_APP_CERT = "tls_app_cert"
_CENTER_CERT = "tls_center_cert"
_ROOT_CERT = "tls_root_cert"
_AP_PRIVATE_KEY = "tls_ap_private_key"
_KEY_ID = "tls_key_id"


def cert_bundle_to_storage(bundle: CertBundle) -> dict[str, str]:
    """Return a JSON-compatible representation of a certificate bundle.

    Returns
    -------
    Base64-encoded certificate and private-key fields.

    """
    private_key = bundle.cert_private_key.export_key(format="DER")
    return {
        _CERT_PRIVATE_KEY: base64.b64encode(private_key).decode("ascii"),
        _APP_CERT: base64.b64encode(bundle.app_cert).decode("ascii"),
        _CENTER_CERT: base64.b64encode(bundle.center_cert).decode("ascii"),
        _ROOT_CERT: base64.b64encode(bundle.root_cert).decode("ascii"),
        _AP_PRIVATE_KEY: bundle.ap_private_key,
        _KEY_ID: bundle.key_id,
    }


def cert_bundle_from_storage(data: Mapping[str, object]) -> CertBundle | None:
    """Restore a certificate bundle from persisted JSON fields.

    Returns
    -------
    The restored bundle, or None for incomplete/corrupt data.

    """
    try:
        private_key = ECC.import_key(_decode(data[_CERT_PRIVATE_KEY]))
        app_cert, center_cert, root_cert = (
            _decode(data[field]) for field in (_APP_CERT, _CENTER_CERT, _ROOT_CERT)
        )
        ap_private_key = _nonempty_string(data[_AP_PRIVATE_KEY])
        key_id = _nonempty_string(data[_KEY_ID])
    except (KeyError, TypeError, ValueError, IndexError, binascii.Error):
        return None
    if not private_key.has_private() or not all((app_cert, center_cert, root_cert)):
        return None
    return CertBundle(
        cert_private_key=private_key,
        app_cert=app_cert,
        center_cert=center_cert,
        root_cert=root_cert,
        ap_private_key=ap_private_key,
        key_id=key_id,
    )


def _decode(value: object) -> bytes:
    """Strictly decode one base64 storage value.

    Returns
    -------
    Decoded bytes.

    Raises
    ------
    TypeError
        If the persisted value is not a string.

    """
    if not isinstance(value, str):
        raise TypeError
    return base64.b64decode(value, validate=True)


def _nonempty_string(value: object) -> str:
    """Validate one nonempty string storage value.

    Returns
    -------
    The validated string.

    Raises
    ------
    TypeError
        If the value is not a nonempty string.

    """
    if not isinstance(value, str) or not value:
        raise TypeError
    return value
