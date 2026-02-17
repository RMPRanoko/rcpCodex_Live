# kam_v1.py
from __future__ import annotations

import time
import secrets
import hashlib
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import cbor2
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PublicFormat,
)

# ---- Constants ----
KAM_VERSION = 1
KAM_TYPE = 2  # message type = KAM

# Identity type enum
IDENTITY_TYPE = {
    "NODE": 0,
    "SERVICE": 1,
    "OPERATOR": 2,
    "AUTHORITY": 3,
}

def now_epoch() -> int:
    return int(time.time())

def blake2s_256(data: bytes) -> bytes:
    return hashlib.blake2s(data, digest_size=32).digest()

def make_msg_id(nbytes: int = 8) -> bytes:
    return secrets.token_bytes(nbytes)

def cbor_canonical(obj: Any) -> bytes:
    # canonical=True enforces deterministic key ordering and minimal encoding.
    return cbor2.dumps(obj, canonical=True)

def pubkey_to_kid(pubkey_bytes: bytes, out_len: int = 32) -> bytes:
    """Derive key id from pubkey bytes (stable)."""
    h = hashlib.blake2s(pubkey_bytes, digest_size=32).digest()
    return h[:out_len] if out_len < 32 else h

@dataclass
class KAM:
    # Required
    v: int
    t: int
    id: bytes
    ts: int
    exp: int
    kid: bytes
    pk: bytes
    it: int
    sig: bytes

    # Optional
    lbl: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None

    def to_body_map(self) -> Dict[str, Any]:
        """Return CBOR map excluding signature."""
        m: Dict[str, Any] = {
            "v": self.v,
            "t": self.t,
            "id": self.id,
            "ts": self.ts,
            "exp": self.exp,
            "kid": self.kid,
            "pk": self.pk,
            "it": self.it,
        }
        if self.lbl is not None:
            # Keep labels short; it’s metadata, not a profile
            if len(self.lbl) > 40:
                raise ValueError("lbl too long (max 40 chars)")
            m["lbl"] = self.lbl
        if self.meta is not None:
            m["meta"] = self.meta
        return m

    def to_full_map(self) -> Dict[str, Any]:
        m = self.to_body_map()
        m["sig"] = self.sig
        return m

    def encode(self) -> bytes:
        return cbor_canonical(self.to_full_map())

    @staticmethod
    def decode(blob: bytes) -> "KAM":
        m = cbor2.loads(blob)
        for k in ("v", "t", "id", "ts", "exp", "kid", "pk", "it", "sig"):
            if k not in m:
                raise ValueError(f"missing field {k}")
        return KAM(
            v=m["v"], t=m["t"], id=m["id"], ts=m["ts"], exp=m["exp"],
            kid=m["kid"], pk=m["pk"], it=m["it"],
            lbl=m.get("lbl"), meta=m.get("meta"),
            sig=m["sig"],
        )

def kam_hash_body(body_map: Dict[str, Any]) -> bytes:
    body_cbor = cbor_canonical(body_map)
    return blake2s_256(body_cbor)

def sign_kam(
    owner_priv: Ed25519PrivateKey,
    *,
    identity_type: int,
    expires_in_sec: int,
    label: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
    issued_at: Optional[int] = None,
    msg_id: Optional[bytes] = None,
) -> KAM:
    """
    Create a Key Announcement Message.
    'owner_priv' is the private key being announced (self-assertion).
    """
    ts = issued_at if issued_at is not None else now_epoch()
    exp = ts + int(expires_in_sec)
    mid = msg_id if msg_id is not None else make_msg_id(8)

    pub = owner_priv.public_key()
    pk_raw = pub.public_bytes(Encoding.Raw, PublicFormat.Raw)
    kid = pubkey_to_kid(pk_raw)

    kam = KAM(
        v=KAM_VERSION,
        t=KAM_TYPE,
        id=mid,
        ts=ts,
        exp=exp,
        kid=kid,
        pk=pk_raw,
        it=identity_type,
        lbl=label,
        meta=meta,
        sig=b"",
    )

    body = kam.to_body_map()
    h = kam_hash_body(body)
    sig = owner_priv.sign(h)
    kam.sig = sig
    return kam

def verify_kam(kam: KAM) -> bool:
    """
    Verify a KAM is self-consistent:
    - pk hashes to kid
    - signature verifies using pk
    """
    # Check kid matches pk
    expected_kid = pubkey_to_kid(kam.pk, out_len=len(kam.kid))
    if expected_kid != kam.kid:
        return False

    # Verify signature
    pub = Ed25519PublicKey.from_public_bytes(kam.pk)
    body = kam.to_body_map()
    h = kam_hash_body(body)
    try:
        pub.verify(kam.sig, h)
        return True
    except Exception:
        return False

def public_key_from_kam(kam: KAM) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(kam.pk)
