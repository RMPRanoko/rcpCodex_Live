# tam_store.py
from __future__ import annotations

import sqlite3
from typing import Iterable, Optional, Tuple

from tam_v1 import TAM

SCHEMA = """
CREATE TABLE IF NOT EXISTS tam (
  id      BLOB PRIMARY KEY,
  ts      INTEGER NOT NULL,
  exp     INTEGER NOT NULL,
  sc      INTEGER NOT NULL,
  ct      INTEGER NOT NULL,
  sid     BLOB NOT NULL,
  sub     BLOB NOT NULL,
  cnf     INTEGER NOT NULL,
  svc     INTEGER,
  blob    BLOB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tam_exp ON tam(exp);
CREATE INDEX IF NOT EXISTS idx_tam_sid ON tam(sid);
CREATE INDEX IF NOT EXISTS idx_tam_sub ON tam(sub);
"""

class TAMStore:
    def __init__(self, path: str = "tam.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL;")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def put(self, tam: TAM) -> None:
        blob = tam.encode()
        self.db.execute(
            "INSERT OR REPLACE INTO tam (id, ts, exp, sc, ct, sid, sub, cnf, svc, blob) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (tam.id, tam.ts, tam.exp, tam.sc, tam.ct, tam.sid, tam.sub, tam.cnf, tam.svc, blob),
        )
        self.db.commit()

    def get(self, msg_id: bytes) -> Optional[bytes]:
        cur = self.db.execute("SELECT blob FROM tam WHERE id=?", (msg_id,))
        row = cur.fetchone()
        return row[0] if row else None

    def purge_expired(self, now_epoch: int) -> int:
        cur = self.db.execute("DELETE FROM tam WHERE exp < ?", (now_epoch,))
        self.db.commit()
        return cur.rowcount

    def iter_recent(self, limit: int = 100) -> Iterable[Tuple[bytes, bytes]]:
        cur = self.db.execute("SELECT id, blob FROM tam ORDER BY ts DESC LIMIT ?", (limit,))
        for row in cur.fetchall():
            yield row[0], row[1]
