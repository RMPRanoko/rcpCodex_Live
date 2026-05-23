# rooms_schema.py
from __future__ import annotations
import sqlite3

def ensure_rooms_schema(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys = ON;")

    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_room (
      room_id     TEXT PRIMARY KEY,
      name        TEXT NOT NULL,
      vis         TEXT NOT NULL DEFAULT 'private', -- private/public
      policy_json TEXT NOT NULL DEFAULT '{}',
      created_ts  INTEGER NOT NULL,
      updated_ts  INTEGER NOT NULL
    );
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_room_route (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      room_id     TEXT NOT NULL,
      fabric      TEXT NOT NULL,     -- 'reticulum' | 'lxmf' | 'meshtastic' | 'meshcore'
      selector    TEXT NOT NULL,     -- e.g. 'chan:3' or 'dest:abcd...' or 'tag:ops'
      meta_json   TEXT NOT NULL DEFAULT '{}',
      enabled     INTEGER NOT NULL DEFAULT 1,
      updated_ts  INTEGER NOT NULL,
      UNIQUE(room_id, fabric, selector),
      FOREIGN KEY(room_id) REFERENCES rcp_room(room_id) ON DELETE CASCADE
    );
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_message (
      msg_id     TEXT PRIMARY KEY, -- stable id: fabric:src:nonce or fabric:hash
      room_id    TEXT,
      fabric     TEXT NOT NULL,
      src        TEXT,
      dst        TEXT,
      ts         INTEGER NOT NULL,
      kind       TEXT NOT NULL DEFAULT 'text',
      body       TEXT,
      meta_json  TEXT NOT NULL DEFAULT '{}',
      FOREIGN KEY(room_id) REFERENCES rcp_room(room_id) ON DELETE SET NULL
    );
    """)

    db.execute("""
CREATE TABLE IF NOT EXISTS rcp_tx_job (
  job_id      INTEGER PRIMARY KEY AUTOINCREMENT,
  created_ts  INTEGER NOT NULL,
  claimed_ts  INTEGER,
  done_ts     INTEGER,
  fabric      TEXT NOT NULL,     -- 'meshtastic' | 'lxmf' etc
  room_id     TEXT,
  selector    TEXT,              -- chan:0 / dest:...
  dst         TEXT,              -- optional explicit dst
  body        TEXT NOT NULL,
  meta_json   TEXT NOT NULL DEFAULT '{}',
  status      TEXT NOT NULL DEFAULT 'queued', -- queued/claimed/done/error
  error       TEXT
);
""")

def ensure_meshtastic_schema(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS rcp_mesh_node (
      fabric        TEXT NOT NULL,
      node_num      INTEGER NOT NULL,
      node_id       TEXT NOT NULL,
      short_name    TEXT,
      long_name     TEXT,
      hw_model      TEXT,
      role          TEXT,
      last_heard_ts INTEGER,
      hops_away     INTEGER,
      snr           REAL,
      rssi          REAL,
      lat           REAL,
      lon           REAL,
      alt           INTEGER,
      updated_ts    INTEGER NOT NULL,
      PRIMARY KEY(fabric, node_num)
    );
    """)

    db.execute("""
    CREATE INDEX IF NOT EXISTS idx_rcp_mesh_node_updated
    ON rcp_mesh_node(updated_ts DESC);
    """)


def ensure_radio_config_schema(db: sqlite3.Connection) -> None:
    db.execute("""
    CREATE TABLE IF NOT EXISTS radio_config (
        fabric      TEXT PRIMARY KEY,
        config_json TEXT NOT NULL DEFAULT '{}',
        updated_ts  INTEGER NOT NULL DEFAULT 0
    );
    """)
    db.execute("""
    CREATE TABLE IF NOT EXISTS radio_config_pending (
        fabric      TEXT PRIMARY KEY,
        config_json TEXT NOT NULL DEFAULT '{}',
        queued_ts   INTEGER NOT NULL DEFAULT 0
    );
    """)
    db.commit()


def upsert_mesh_node(
    db,
    *,
    fabric: str,
    node_num: int,
    node_id: str,
    short_name: str | None = None,
    long_name: str | None = None,
    hw_model: str | None = None,
    role: str | None = None,
    last_heard_ts: int | None = None,
    hops_away: int | None = None,
    snr: float | None = None,
    rssi: float | None = None,
    lat: float | None = None,
    lon: float | None = None,
    alt: int | None = None,
    now_ts: int | None = None,
):
    import time
    now = int(now_ts or time.time())

    db.execute(
        """
        INSERT INTO rcp_mesh_node(
          fabric, node_num, node_id,
          short_name, long_name, hw_model, role,
          last_heard_ts, hops_away, snr, rssi,
          lat, lon, alt,
          updated_ts
        )
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(fabric, node_num) DO UPDATE SET
          node_id=excluded.node_id,
          short_name=COALESCE(excluded.short_name, rcp_mesh_node.short_name),
          long_name=COALESCE(excluded.long_name, rcp_mesh_node.long_name),
          hw_model=COALESCE(excluded.hw_model, rcp_mesh_node.hw_model),
          role=COALESCE(excluded.role, rcp_mesh_node.role),
          last_heard_ts=COALESCE(excluded.last_heard_ts, rcp_mesh_node.last_heard_ts),
          hops_away=COALESCE(excluded.hops_away, rcp_mesh_node.hops_away),
          snr=COALESCE(excluded.snr, rcp_mesh_node.snr),
          rssi=COALESCE(excluded.rssi, rcp_mesh_node.rssi),
          lat=COALESCE(excluded.lat, rcp_mesh_node.lat),
          lon=COALESCE(excluded.lon, rcp_mesh_node.lon),
          alt=COALESCE(excluded.alt, rcp_mesh_node.alt),
          updated_ts=excluded.updated_ts
        """,
        (
            fabric,
            int(node_num),
            str(node_id),
            short_name,
            long_name,
            hw_model,
            role,
            last_heard_ts,
            hops_away,
            snr,
            rssi,
            lat,
            lon,
            alt,
            now,
        ),
    )

    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_tx_job_status ON rcp_tx_job(status, created_ts);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_message_room_ts ON rcp_message(room_id, ts DESC);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_rcp_message_fabric_ts ON rcp_message(fabric, ts DESC);")

    db.commit()