# operator_identity.py
from __future__ import annotations

import os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tam_v1 import (
    export_private_key_raw,
    export_public_key_raw,
    load_private_key_raw,
    generate_ed25519_keypair,
)
from kam_v1 import sign_kam, IDENTITY_TYPE, pubkey_to_kid

KEY_PATH = os.environ.get("RCP_OPERATOR_KEY", "data/operator.key")
_ONE_YEAR_SEC = 365 * 24 * 3600

_priv: Ed25519PrivateKey | None = None
_pub_bytes: bytes | None = None
_kid: bytes | None = None


def load_or_create(keyring_store, label: str = "RCP Panel") -> tuple[Ed25519PrivateKey, bytes, bytes]:
    """Returns (private_key, pub_bytes, kid_bytes). Creates keypair + OPERATOR KAM on first run."""
    global _priv, _pub_bytes, _kid

    if _priv is not None:
        return _priv, _pub_bytes, _kid

    key_path = KEY_PATH
    dir_part = os.path.dirname(key_path)
    if dir_part:
        os.makedirs(dir_part, exist_ok=True)

    if os.path.exists(key_path):
        with open(key_path, "rb") as f:
            raw = f.read()
        priv = load_private_key_raw(raw)
    else:
        priv, _ = generate_ed25519_keypair()
        raw = export_private_key_raw(priv)
        with open(key_path, "wb") as f:
            f.write(raw)

    pub_bytes = export_public_key_raw(priv.public_key())
    kid = pubkey_to_kid(pub_bytes)

    # Self-register as OPERATOR KAM (renewed each startup so it stays non-expired)
    kam = sign_kam(
        priv,
        identity_type=IDENTITY_TYPE["OPERATOR"],
        expires_in_sec=_ONE_YEAR_SEC,
        label=label[:40],
    )
    keyring_store.ingest_kam_bytes(kam.encode())

    _priv = priv
    _pub_bytes = pub_bytes
    _kid = kid
    return priv, pub_bytes, kid


def get_operator_priv() -> Ed25519PrivateKey | None:
    return _priv


def get_operator_kid() -> bytes | None:
    return _kid


def get_operator_pub_bytes() -> bytes | None:
    return _pub_bytes
