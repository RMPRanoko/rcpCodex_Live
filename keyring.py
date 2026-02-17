# keyring.py
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional, Dict, Tuple

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from kam_v1 import KAM, verify_kam
from tam_v1 import TAM, verify_tam


@dataclass
class KeyringEntry:
    kid: bytes
    pk: bytes
    it: int
    exp: int
    ts: int
    lbl: Optional[str] = None
    meta: Optional[dict] = None
    last_seen: int = 0


class Keyring:
    """
    Minimal in-memory keyring:
      - ingest KAM blobs
      - keep latest non-expired KAM per kid
      - resolve kid -> Ed25519PublicKey
    Later we can back this with SQLite.
    """

    def __init__(self) -> None:
        self._by_kid: Dict[bytes, KeyringEntry] = {}

    def ingest_kam_bytes(self, blob: bytes, *, now: Optional[int] = None) -> Tuple[bool, str, Optional[bytes]]:
        """
        Returns (ok, reason, kid).
        """
        nowi = int(time.time()) if now is None else int(now)

        try:
            kam = KAM.decode(blob)
        except Exception as e:
            return False, f"decode_failed: {e}", None

        if kam.exp < nowi:
            return False, "expired", kam.kid

        if not verify_kam(kam):
            return False, "bad_sig_or_kid", kam.kid

        existing = self._by_kid.get(kam.kid)
        # Keep the newest KAM (by ts), or replace if none exists
        if existing is None or kam.ts >= existing.ts:
            self._by_kid[kam.kid] = KeyringEntry(
                kid=kam.kid,
                pk=kam.pk,
                it=kam.it,
                exp=kam.exp,
                ts=kam.ts,
                lbl=kam.lbl,
                meta=kam.meta,
                last_seen=nowi,
            )
        else:
            # still update last_seen for the existing entry
            existing.last_seen = nowi

        return True, "ok", kam.kid

    def resolve_pubkey(self, kid: bytes, *, now: Optional[int] = None) -> Optional[Ed25519PublicKey]:
        nowi = int(time.time()) if now is None else int(now)
        ent = self._by_kid.get(kid)
        if not ent:
            return None
        if ent.exp < nowi:
            return None
        return Ed25519PublicKey.from_public_bytes(ent.pk)

    def get_entry(self, kid: bytes) -> Optional[KeyringEntry]:
        return self._by_kid.get(kid)

    def purge_expired(self, *, now: Optional[int] = None) -> int:
        nowi = int(time.time()) if now is None else int(now)
        expired = [kid for kid, ent in self._by_kid.items() if ent.exp < nowi]
        for kid in expired:
            del self._by_kid[kid]
        return len(expired)


def verify_tam_with_keyring(tam: TAM, keyring: Keyring) -> Tuple[bool, str]:
    """
    Verify TAM using keyring lookup on tam.sid.
    Returns (ok, reason)
    """
    pub = keyring.resolve_pubkey(tam.sid)
    if pub is None:
        return False, "unknown_or_expired_signer_kam"
    if not verify_tam(tam, pub):
        return False, "bad_sig"
    return True, "ok"
