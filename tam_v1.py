# tam_v1.py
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
    PrivateFormat,
    PublicFormat,
    NoEncryption,
)

# ---- Constants ----
TAM_VERSION = 1
TAM_TYPE = 1  # message type = TAM

# Enums (match what we defined)
SCOPE = {"LOCAL": 0, "CLUSTER": 1, "REGIONAL": 2, "EVENT": 3, "SERVICE": 4}
CLAIM = {"VOUCH": 0, "ROLE": 1, "OPERATOR": 2, "HEALTH": 3, "REVOKE": 4, "WARN": 5}

# Canonical key order (lexicographic) is handled by cbor2 if canonical=True.
# We'll still build maps consistently.

def now_epoch() -> int:
    return int(time.time())

def blake2s_256(data: bytes) -> bytes:
    return hashlib.blake2s(data, digest_size=32).digest()

def make_msg_id(nbytes: int = 8) -> bytes:
    return secrets.token_bytes(nbytes)

def pubkey_to_id(pubkey_bytes: bytes, out_len: int = 32) -> bytes:
    """Derive a stable node/service/operator id from pubkey bytes."""
    h = hashlib.blake2s(pubkey_bytes, digest_size=32).digest()
    return h[:out_len] if out_len < 32 else h

def cbor_canonical(obj: Any) -> bytes:
    # canonical=True enforces deterministic key ordering and minimal encoding.
    return cbor2.dumps(obj, canonical=True)

@dataclass
class TAM:
    # Required
    v: int
    t: int
    id: bytes
    ts: int
    exp: int
    sc: int
    ct: int
    sid: bytes
    sub: bytes
    cnf: int
    sig: bytes

    # Optional
    svc: Optional[int] = None
    r: Optional[int] = None
    note: Optional[str] = None
    p: Optional[Dict[str, Any]] = None

    def to_body_map(self) -> Dict[str, Any]:
        """Return CBOR map excluding signature."""
        m: Dict[str, Any] = {
            "v": self.v,
            "t": self.t,
            "id": self.id,
            "ts": self.ts,
            "exp": self.exp,
            "sc": self.sc,
            "ct": self.ct,
            "sid": self.sid,
            "sub": self.sub,
            "cnf": self.cnf,
        }
        if self.svc is not None:
            m["svc"] = self.svc
        if self.r is not None:
            m["r"] = self.r
        if self.note is not None:
            if len(self.note) > 80:
                raise ValueError("note too long (max 80 chars)")
            m["note"] = self.note
        if self.p is not None:
            m["p"] = self.p
        return m

    def to_full_map(self) -> Dict[str, Any]:
        m = self.to_body_map()
        m["sig"] = self.sig
        return m

    def encode(self) -> bytes:
        """Encode full TAM (including signature) as CBOR."""
        return cbor_canonical(self.to_full_map())

    @staticmethod
    def decode(blob: bytes) -> "TAM":
        m = cbor2.loads(blob)
        # Basic validation
        for k in ("v", "t", "id", "ts", "exp", "sc", "ct", "sid", "sub", "cnf", "sig"):
            if k not in m:
                raise ValueError(f"missing field {k}")
        return TAM(
            v=m["v"], t=m["t"], id=m["id"], ts=m["ts"], exp=m["exp"],
            sc=m["sc"], ct=m["ct"], sid=m["sid"], sub=m["sub"], cnf=m["cnf"],
            svc=m.get("svc"), r=m.get("r"), note=m.get("note"), p=m.get("p"),
            sig=m["sig"],
        )

def tam_hash_body(body_map: Dict[str, Any]) -> bytes:
    body_cbor = cbor_canonical(body_map)
    return blake2s_256(body_cbor)

def sign_tam(
    signer_priv: Ed25519PrivateKey,
    *,
    scope: int,
    claim_type: int,
    subject_id: bytes,
    confidence: int,
    expires_in_sec: int,
    service_id: Optional[int] = None,
    reason_code: Optional[int] = None,
    note: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    issued_at: Optional[int] = None,
    msg_id: Optional[bytes] = None,
) -> TAM:
    if not (0 <= confidence <= 100):
        raise ValueError("confidence must be 0..100")
    ts = issued_at if issued_at is not None else now_epoch()
    exp = ts + int(expires_in_sec)
    mid = msg_id if msg_id is not None else make_msg_id(8)

    pub = signer_priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    signer_id = pubkey_to_id(pub)

    tam = TAM(
        v=TAM_VERSION,
        t=TAM_TYPE,
        id=mid,
        ts=ts,
        exp=exp,
        sc=scope,
        ct=claim_type,
        sid=signer_id,
        sub=subject_id,
        cnf=confidence,
        svc=service_id,
        r=reason_code,
        note=note,
        p=params,
        sig=b"",  # filled after signing
    )

    body = tam.to_body_map()
    h = tam_hash_body(body)
    sig = signer_priv.sign(h)
    tam.sig = sig
    return tam

def verify_tam(
    tam: TAM,
    signer_pub: Ed25519PublicKey,
) -> bool:
    """Verify signature against canonical body hash."""
    body = tam.to_body_map()
    h = tam_hash_body(body)
    try:
        signer_pub.verify(tam.sig, h)
        return True
    except Exception:
        return False

def generate_ed25519_keypair() -> Tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()

def export_private_key_raw(priv: Ed25519PrivateKey) -> bytes:
    return priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())

def export_public_key_raw(pub: Ed25519PublicKey) -> bytes:
    return pub.public_bytes(Encoding.Raw, PublicFormat.Raw)

def load_private_key_raw(raw: bytes) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(raw)

def load_public_key_raw(raw: bytes) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(raw)
