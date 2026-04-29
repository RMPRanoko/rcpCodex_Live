# tam_store_sqlite.py
from __future__ import annotations

import sqlite3
import threading
from typing import Iterable, Optional, Tuple

from tam_v1 import TAM, now_epoch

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
CREATE INDEX IF NOT EXISTS idx_tam_ts  ON tam(ts);
"""

class TAMStoreSQLite:
    def __init__(self, path: str = "rcp.db") -> None:
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self.db.execute("PRAGMA journal_mode=WAL;")
        self.db.execute("PRAGMA synchronous=NORMAL;")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def put(self, tam: TAM) -> None:
        blob = tam.encode()
        with self._lock:
            self.db.execute(
                "INSERT OR REPLACE INTO tam (id, ts, exp, sc, ct, sid, sub, cnf, svc, blob) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (tam.id, tam.ts, tam.exp, tam.sc, tam.ct, tam.sid, tam.sub, tam.cnf, tam.svc, blob),
            )
            self.db.commit()

    def get_blob(self, msg_id: bytes) -> Optional[bytes]:
        with self._lock:
            cur = self.db.execute("SELECT blob FROM tam WHERE id=?", (msg_id,))
            row = cur.fetchone()
        return row[0] if row else None

    def purge_expired(self, now_epoch: int) -> int:
        with self._lock:
            cur = self.db.execute("DELETE FROM tam WHERE exp < ?", (now_epoch,))
            self.db.commit()
            return cur.rowcount

    def iter_recent(self, limit: int = 100) -> Iterable[Tuple[bytes, bytes]]:
        with self._lock:
            cur = self.db.execute(
                "SELECT id, blob FROM tam ORDER BY ts DESC LIMIT ?",
                (limit,),
            )
            rows = cur.fetchall()

        for row in rows:
            yield row[0], row[1]

    def list_active_for_subject(self, sub: bytes, now_epoch: int, limit: int = 500):
    # Returns rows: (ts, exp, sc, ct, sid, cnf, svc)
        with self._lock:
            cur = self.db.execute(
            "SELECT ts, exp, sc, ct, sid, cnf, svc "
            "FROM tam WHERE sub=? AND exp >= ? "
            "ORDER BY ts DESC LIMIT ?",
            (sub, now_epoch, limit),
        )
        return cur.fetchall()

    def list_active_subjects(self, now_epoch: int, limit: int = 200):
        """
        Returns recent subjects with basic stats from active TAMs.
        Rows: (sub, last_ts, tam_count)
         """
        limit = max(1, min(int(limit), 2000))
        with self._lock:
            cur = self.db.execute(
            "SELECT sub, MAX(ts) as last_ts, COUNT(*) as tam_count "
            "FROM tam WHERE exp >= ? "
            "GROUP BY sub "
            "ORDER BY last_ts DESC "
            "LIMIT ?",
            (now_epoch, limit),
        )
        return cur.fetchall()
    
    def list_edges_active(self, now_epoch: int, limit: int = 5000):
        """
        Returns active TAM edges signer->subject.
        Rows: (sid, sub, ct, cnf, svc, ts, exp)
        """
        limit = max(1, min(int(limit), 50000))
        with self._lock:
            cur = self.db.execute(
            "SELECT sid, sub, ct, cnf, svc, ts, exp "
            "FROM tam WHERE exp >= ? "
            "ORDER BY ts DESC "
            "LIMIT ?",
            (now_epoch, limit),
        )
        return cur.fetchall()
    
    def list_active_for_signer(self, sid: bytes, now_epoch: int, limit: int = 500):
        with self._lock:
            cur = self.db.execute(
            "SELECT ts, exp, sc, ct, sid, sub, cnf, svc "
            "FROM tam WHERE sid=? AND exp >= ? "
            "ORDER BY ts DESC LIMIT ?",
            (sid, now_epoch, limit),
        )
        return cur.fetchall()

    def list_active_for_subject_full(self, sub: bytes, now_epoch: int, limit: int = 500):
        with self._lock:
            cur = self.db.execute(
            "SELECT ts, exp, sc, ct, sid, sub, cnf, svc "
            "FROM tam WHERE sub=? AND exp >= ? "
            "ORDER BY ts DESC LIMIT ?",
            (sub, now_epoch, limit),
        )
        return cur.fetchall()
