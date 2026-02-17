# rooms_schema.py
from __future__ import annotations
import sqlite3

def ensure_rooms_schema(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys = ON;")

    db.execute("""
    CREATE TABLE IF NOT EXISTS mcn_room (
      room_id     TEXT PRIMARY KEY,
      name        TEXT NOT NULL,
      vis         TEXT NOT NULL DEFAULT 'private', -- private/public
      policy_json TEXT NOT NULL DEFAULT '{}',
      created_ts  INTEGER NOT NULL,
      updated_ts  INTEGER NOT NULL
    );
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS mcn_room_route (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      room_id     TEXT NOT NULL,
      fabric      TEXT NOT NULL,     -- 'reticulum' | 'lxmf' | 'meshtastic'
      selector    TEXT NOT NULL,     -- e.g. 'chan:3' or 'dest:abcd...' or 'tag:ops'
      meta_json   TEXT NOT NULL DEFAULT '{}',
      enabled     INTEGER NOT NULL DEFAULT 1,
      updated_ts  INTEGER NOT NULL,
      UNIQUE(room_id, fabric, selector),
      FOREIGN KEY(room_id) REFERENCES mcn_room(room_id) ON DELETE CASCADE
    );
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS mcn_message (
      msg_id     TEXT PRIMARY KEY, -- stable id: fabric:src:nonce or fabric:hash
      room_id    TEXT,
      fabric     TEXT NOT NULL,
      src        TEXT,
      dst        TEXT,
      ts         INTEGER NOT NULL,
      kind       TEXT NOT NULL DEFAULT 'text',
      body       TEXT,
      meta_json  TEXT NOT NULL DEFAULT '{}',
      FOREIGN KEY(room_id) REFERENCES mcn_room(room_id) ON DELETE SET NULL
    );
    """)

    db.execute("CREATE INDEX IF NOT EXISTS idx_mcn_message_room_ts ON mcn_message(room_id, ts DESC);")
    db.execute("CREATE INDEX IF NOT EXISTS idx_mcn_message_fabric_ts ON mcn_message(fabric, ts DESC);")

    db.commit()