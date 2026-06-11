# keyring_store.py
from __future__ import annotations

import sqlite3
import time
import threading
from dataclasses import dataclass
from typing import Optional, Tuple

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from kam_v1 import KAM, verify_kam

SCHEMA = """
CREATE TABLE IF NOT EXISTS kam (
  kid       BLOB PRIMARY KEY,
  pk        BLOB NOT NULL,
  it        INTEGER NOT NULL,
  ts        INTEGER NOT NULL,
  exp       INTEGER NOT NULL,
  lbl       TEXT,
  meta_json TEXT,
  last_seen INTEGER NOT NULL,
  blob      BLOB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_kam_exp ON kam(exp);
CREATE INDEX IF NOT EXISTS idx_kam_ts  ON kam(ts);
"""

@dataclass
class KeyringRow:
    kid: bytes
    pk: bytes
    it: int
    ts: int
    exp: int
    lbl: Optional[str]
    meta_json: Optional[str]
    last_seen: int
    blob: bytes

class KeyringStore:
    def __init__(self, path: str = "rcp.db") -> None:
        self._path = path
        self._local = threading.local()
        self._lock = threading.Lock()
        # Initialise schema once on the main thread
        _init = sqlite3.connect(path)
        _init.execute("PRAGMA journal_mode=WAL;")
        _init.execute("PRAGMA synchronous=NORMAL;")
        _init.execute("PRAGMA busy_timeout=5000;")
        _init.execute("PRAGMA wal_autocheckpoint=200;")
        _init.executescript(SCHEMA)
        _init.commit()
        _init.close()

    def _conn(self) -> sqlite3.Connection:
        """Return a per-thread SQLite connection (avoids cross-thread transaction errors)."""
        if not hasattr(self._local, "db"):
            conn = sqlite3.connect(self._path, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA wal_autocheckpoint=200;")
            self._local.db = conn
        return self._local.db

    @property
    def db(self) -> sqlite3.Connection:
        return self._conn()

    def ingest_kam_bytes(self, blob: bytes, *, now: Optional[int] = None) -> Tuple[bool, str, Optional[bytes]]:
        nowi = int(time.time()) if now is None else int(now)

        try:
            kam = KAM.decode(blob)
        except Exception as e:
            return False, f"decode_failed: {e}", None

        if kam.exp < nowi:
            return False, "expired", kam.kid

        if not verify_kam(kam):
            return False, "bad_sig_or_kid", kam.kid

        meta_json = None
        if kam.meta is not None:
            import json
            meta_json = json.dumps(kam.meta, separators=(",", ":"), ensure_ascii=False)

        with self._lock:
            cur = self.db.execute("SELECT ts FROM kam WHERE kid=?", (kam.kid,))
            row = cur.fetchone()
            existing_ts = row[0] if row else None

            if existing_ts is None or kam.ts >= existing_ts:
                self.db.execute(
                    "INSERT OR REPLACE INTO kam (kid, pk, it, ts, exp, lbl, meta_json, last_seen, blob) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (kam.kid, kam.pk, kam.it, kam.ts, kam.exp, kam.lbl, meta_json, nowi, blob),
                )
            else:
                self.db.execute("UPDATE kam SET last_seen=? WHERE kid=?", (nowi, kam.kid))

            self.db.commit()

        return True, "ok", kam.kid

    def resolve_pubkey(self, kid: bytes, *, now: Optional[int] = None) -> Optional[Ed25519PublicKey]:
        nowi = int(time.time()) if now is None else int(now)

        with self._lock:
            cur = self.db.execute("SELECT pk, exp FROM kam WHERE kid=?", (kid,))
            row = cur.fetchone()

        if not row:
            return None

        pk, exp = row
        if exp < nowi:
            return None

        return Ed25519PublicKey.from_public_bytes(pk)

    def get_kam_blob(self, kid: bytes) -> Optional[bytes]:
        with self._lock:
            cur = self.db.execute("SELECT blob FROM kam WHERE kid=?", (kid,))
            row = cur.fetchone()
        return row[0] if row else None

    def purge_expired(self, *, now: Optional[int] = None) -> int:
        nowi = int(time.time()) if now is None else int(now)
        with self._lock:
            cur = self.db.execute("DELETE FROM kam WHERE exp < ?", (nowi,))
            self.db.commit()
            return cur.rowcount

    def count(self) -> int:
        with self._lock:
            cur = self.db.execute("SELECT COUNT(*) FROM kam")
            return int(cur.fetchone()[0])

    def get_kam_meta(self, kid: bytes):
        """
        Returns basic KAM fields for UI: label, meta_json, ts, exp, it, last_seen
        """
        with self._lock:
            cur = self.db.execute(
            "SELECT lbl, meta_json, ts, exp, it, last_seen FROM kam WHERE kid=?",
            (kid,),
        )
        row = cur.fetchone()
        if not row:
            return None
        lbl, meta_json, ts, exp, it, last_seen = row
        return {
        "kid": kid.hex(),
        "label": lbl,
        "meta_json": meta_json,
        "ts": int(ts),
        "exp": int(exp),
        "it": int(it),
        "last_seen": int(last_seen),
        }
    
    def get_kam_row(self, kid: bytes):
        cur = self.db.execute(
            "SELECT kid, it, ts, exp, lbl, meta_json, last_seen FROM kam WHERE kid=?",
            (kid,),
        )
        r = cur.fetchone()
        if not r:
            return None
        return {
            "kid": r[0].hex() if isinstance(r[0], (bytes, bytearray)) else r[0],
            "it": r[1],
            "ts": r[2],
            "exp": r[3],
            "label": r[4],        # normalize to 'label' for API/UI
            "meta_json": r[5],
            "last_seen": r[6],
        }

    def get_label_override(self, sub: bytes):
        cur = self.db.execute(
            "SELECT label, zone, role, updated_ts FROM labels WHERE sub=?",
            (sub,),
        )
        r = cur.fetchone()
        if not r:
            return None
        return {"label": r[0], "zone": r[1], "role": r[2], "updated_ts": r[3]}

    def set_label_override(self, sub: bytes, label: str | None, zone: str | None, role: int | None):
        import time
        nowi = int(time.time())
        self.db.execute(
            "INSERT INTO labels(sub,label,zone,role,updated_ts) VALUES(?,?,?,?,?) "
            "ON CONFLICT(sub) DO UPDATE SET label=excluded.label, zone=excluded.zone, role=excluded.role, updated_ts=excluded.updated_ts",
            (sub, label, zone, role, nowi),
        )
        self.db.commit()
        return nowi
