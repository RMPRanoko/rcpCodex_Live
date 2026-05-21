# rcp_schema.py
from __future__ import annotations
import sqlite3
import time
import json
from typing import Optional

def ensure_rcp_schema(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys = ON;")

    # Node registry: node_id == subject bytes (same id you use everywhere)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_node (
      node_id        BLOB PRIMARY KEY,
      tags_json      TEXT NOT NULL DEFAULT '[]',
      notes          TEXT,
      pinned         INTEGER NOT NULL DEFAULT 0,

      trust_tier     TEXT NOT NULL DEFAULT 'unknown',  -- unknown/seen/verified/council/system
      owner_type     TEXT NOT NULL DEFAULT 'unknown',  -- unknown/operator/org/third_party

      first_seen_ts  INTEGER,
      last_seen_ts   INTEGER,
      last_state     TEXT NOT NULL DEFAULT 'unknown',  -- online/degraded/offline/unknown

      updated_ts     INTEGER NOT NULL
    );
    """)

    # Durable-ish capabilities (optional for now)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_node_cap (
      node_id                   BLOB PRIMARY KEY,
      can_forward               INTEGER NOT NULL DEFAULT 0,
      can_sign_receipts         INTEGER NOT NULL DEFAULT 0,
      can_verify_locally        INTEGER NOT NULL DEFAULT 0,
      is_gateway                INTEGER NOT NULL DEFAULT 0,
      no_custody                INTEGER NOT NULL DEFAULT 1,
      supports_transports_json  TEXT NOT NULL DEFAULT '[]',
      source                    TEXT NOT NULL DEFAULT 'observed',
      last_validated_ts         INTEGER,
      FOREIGN KEY(node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE
    );
    """)

    # Transport last-seen (this powers transport badges even when offline)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_transport_last (
      node_id      BLOB NOT NULL,
      transport    TEXT NOT NULL,                   -- wan/lora/wifi_direct/serial/cellular/offline_relay/other
      status       TEXT NOT NULL DEFAULT 'unknown',  -- up/down/degraded/unknown
      quality      INTEGER,
      latency_ms   INTEGER,
      hop_count    INTEGER,
      last_seen_ts INTEGER,
      meta_json    TEXT NOT NULL DEFAULT '{}',
      PRIMARY KEY(node_id, transport),
      FOREIGN KEY(node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE
    );
    """)

    # Reticulum peer mapping (dest_hash -> RCP node_id)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_rns_peer (
      dest_hash     BLOB PRIMARY KEY,
      node_id       BLOB NOT NULL,
      last_seen_ts  INTEGER NOT NULL,
      hops          INTEGER,
      via_iface     TEXT,
      next_hop      BLOB,
    FOREIGN KEY(node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE
    );
    """)

    db.execute("""
    CREATE INDEX IF NOT EXISTS idx_rcp_rns_peer_node
    ON rcp_rns_peer(node_id);
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_rns_adj (
      a_node_id    BLOB NOT NULL,
      b_node_id    BLOB NOT NULL,
      last_seen_ts INTEGER NOT NULL,
      quality      INTEGER,
      hops         INTEGER,
      source       TEXT NOT NULL DEFAULT 'observed',
      PRIMARY KEY(a_node_id, b_node_id),
      FOREIGN KEY(a_node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE,
      FOREIGN KEY(b_node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE
    );
    """)

    db.execute("""
    CREATE INDEX IF NOT EXISTS idx_rcp_rns_adj_last
    ON rcp_rns_adj(last_seen_ts);
    """)

    # Add 'source' column if missing (SQLite-safe migration)
    cols = [r[1] for r in db.execute("PRAGMA table_info(rcp_transport_last);").fetchall()]
    if "source" not in cols:
        db.execute("ALTER TABLE rcp_transport_last ADD COLUMN source TEXT NOT NULL DEFAULT 'observed';")

    # Event timeline (durable, low-frequency)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_event (
      event_id     INTEGER PRIMARY KEY AUTOINCREMENT,
      node_id      BLOB,
      event_type   TEXT NOT NULL,
      severity     TEXT NOT NULL DEFAULT 'info',
      at_ts        INTEGER NOT NULL,
      actor_type   TEXT NOT NULL DEFAULT 'system',   -- system/operator/api/council
      summary      TEXT NOT NULL,
      details_json TEXT NOT NULL DEFAULT '{}'
    );
    """)

    # Optional: observations (high-frequency; keep tiny retention on Pi)
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_observation (
      obs_id        INTEGER PRIMARY KEY AUTOINCREMENT,
      node_id       BLOB NOT NULL,
      observed_ts   INTEGER NOT NULL,
      state         TEXT NOT NULL,
      metrics_json  TEXT NOT NULL DEFAULT '{}',
      topology_json TEXT NOT NULL DEFAULT '{}',
      paths_json    TEXT NOT NULL DEFAULT '{}',
      transports_json TEXT NOT NULL DEFAULT '{}',
      FOREIGN KEY(node_id) REFERENCES rcp_node(node_id) ON DELETE CASCADE
    );
    """)

    # Indexes
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_node_last_seen ON rcp_node(last_seen_ts);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_event_node_time ON rcp_event(node_id, at_ts DESC);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_obs_node_time ON rcp_observation(node_id, observed_ts DESC);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_transport_status ON rcp_transport_last(transport, status);")

    db.execute("""
    CREATE TABLE IF NOT EXISTS fed_config (
        key        TEXT PRIMARY KEY,
        value      TEXT NOT NULL DEFAULT '',
        updated_ts INTEGER NOT NULL DEFAULT 0
    );
    """)

    db.commit()


def upsert_node_seen(db: sqlite3.Connection, node_id: bytes, now_ts: int, state: str = "online") -> None:
    db.execute("""
      INSERT INTO rcp_node(node_id, first_seen_ts, last_seen_ts, last_state, updated_ts)
      VALUES (?, ?, ?, ?, ?)
      ON CONFLICT(node_id) DO UPDATE SET
        last_seen_ts = excluded.last_seen_ts,
        last_state   = excluded.last_state,
        updated_ts   = excluded.updated_ts;
    """, (node_id, now_ts, now_ts, state, now_ts))


def add_event(db: sqlite3.Connection, node_id: Optional[bytes], event_type: str, summary: str,
              now_ts: int, severity: str = "info", actor_type: str = "system",
              details: Optional[dict] = None) -> None:
    details_json = "{}" if details is None else json.dumps(details, separators=(",", ":"), ensure_ascii=False)
    db.execute("""
      INSERT INTO rcp_event(node_id, event_type, severity, at_ts, actor_type, summary, details_json)
      VALUES (?, ?, ?, ?, ?, ?, ?);
    """, (node_id, event_type, severity, now_ts, actor_type, summary, details_json))


def upsert_transport_last(db: sqlite3.Connection, node_id: bytes, transport: str, status: str,
                          now_ts: int, quality: int, source: str = "observed", latency_ms: int | None = None,
                          hop_count: int | None = None, meta: Optional[dict] = None) -> None:
    meta_json = "{}" if meta is None else json.dumps(meta, separators=(",", ":"), ensure_ascii=False)
    db.execute("""
      INSERT INTO rcp_transport_last(node_id, transport, status, quality, latency_ms, hop_count, last_seen_ts, meta_json, source)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(node_id, transport) DO UPDATE SET
        status=excluded.status,
        quality=excluded.quality,
        latency_ms=excluded.latency_ms,
        hop_count=excluded.hop_count,
        last_seen_ts=excluded.last_seen_ts,
        meta_json=excluded.meta_json,
        source=excluded.source;
    """, (node_id, transport, status, quality, latency_ms, hop_count, now_ts, meta_json, source))
