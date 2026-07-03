# ingest_api.py
from __future__ import annotations

import logging
import time
import asyncio

log = logging.getLogger("ingest_api")

from typing import Optional
from pydantic import BaseModel
import sqlite3
import os
import cbor2
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi import Body

import base64
import hashlib
import hmac as _hmac
import json
import requests as _requests

from replay_guard import ReplayGuard
from kam_v1 import KAM, verify_kam
from tam_v1 import TAM, verify_tam, sign_tam, CLAIM, SCOPE

from keyring_store import KeyringStore
from tam_store_sqlite import TAMStoreSQLite
import operator_identity

from fastapi.responses import HTMLResponse
from ui import UI_HTML

from collections import deque
from rooms_schema import ensure_meshtastic_schema
from rooms_schema import upsert_mesh_node
from rooms_schema import ensure_radio_config_schema

from rcp_schema import (
    ensure_rcp_schema,
    upsert_node_seen,
    add_event,
    upsert_transport_last,
)
from rooms_schema import ensure_rooms_schema
import threading as _threading
import contextlib as _contextlib

# DB_WRITE_LOCK: all FastAPI sync-endpoint writes must acquire this before touching SQLite.
# Using a 30-second timeout so a stuck holder is detected and callers get a 503 instead
# of queueing forever until the next container restart.
_DB_LOCK_RAW = _threading.Lock()
_DB_LOCK_TIMEOUT = 30.0

@_contextlib.contextmanager
def DB_WRITE_LOCK():
    """Context manager that acquires _DB_LOCK_RAW with a 30-second timeout."""
    acquired = _DB_LOCK_RAW.acquire(timeout=_DB_LOCK_TIMEOUT)
    if not acquired:
        import logging as _logging
        _logging.getLogger("ingest_api").error(
            "DB_WRITE_LOCK: could not acquire within %.0fs — possible deadlock or stuck commit",
            _DB_LOCK_TIMEOUT,
        )
        raise RuntimeError("db_write_lock_timeout")
    try:
        yield
    finally:
        _DB_LOCK_RAW.release()

EVENTS = deque(maxlen=2000)
EVENT_WAITERS = set()
EVENT_LOCK = asyncio.Lock()

app = FastAPI(title="RCP Control Plane", version="0.1")

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-RCP-Key"],
)

def _db_maintenance_work() -> None:
    """Blocking DB maintenance — run via asyncio.to_thread to keep event loop free."""
    cutoff = int(time.time()) - 7 * 86400
    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute("DELETE FROM rcp_event WHERE at_ts < ?", (cutoff,))
            keyring_store.db.commit()
    except Exception:
        pass
    # WAL checkpoint outside the write lock — PASSIVE never blocks, but keep it
    # off the event loop thread since it touches the filesystem.
    try:
        keyring_store.db.execute("PRAGMA wal_checkpoint(PASSIVE);")
    except Exception:
        pass


async def _db_maintenance_loop():
    """Hourly: prune old events and checkpoint WAL. Offloaded to a thread so the
    event loop is never blocked by filesystem or SQLite I/O."""
    while True:
        await asyncio.sleep(3600)
        try:
            await asyncio.to_thread(_db_maintenance_work)
        except Exception:
            pass


@app.on_event("startup")
async def _startup():
    asyncio.create_task(_federation_sync_loop())
    asyncio.create_task(_sighting_push_loop())
    asyncio.create_task(_db_maintenance_loop())
    if not HOSTED_SLUG and not SELF_API_KEY:
        log.warning(
            "RCP_API_KEY not set — /admin/* endpoints are unauthenticated. "
            "Set RCP_API_KEY in .env to restrict access if this panel is internet-facing."
        )


# ── Hosted instance session middleware ────────────────────────────────────────
# Only active when HOSTED_SLUG env var is set (cloud-provisioned instances).
# Self-hosted Pi instances have HOSTED_SLUG="" so this is a no-op for them.

_PUBLIC_PATHS = {"/auth/portal", "/health", "/status"}

@app.middleware("http")
async def hosted_session_guard(request: Request, call_next):
    # Self-hosted API key guard (opt-in, protects /admin/* when internet-facing)
    if SELF_API_KEY and not HOSTED_SLUG and request.url.path.startswith("/admin/"):
        auth = request.headers.get("authorization", "")
        if auth != f"Bearer {SELF_API_KEY}":
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
    if not HOSTED_SLUG:
        return await call_next(request)
    if request.url.path in _PUBLIC_PATHS:
        return await call_next(request)
    if AGENT_KEY and request.url.path.startswith("/admin/"):
        if request.headers.get("authorization") == f"Bearer {AGENT_KEY}":
            return await call_next(request)
    # Allow loopback (docker exec / internal health scripts) on all paths
    if request.client and request.client.host in ("127.0.0.1", "::1"):
        return await call_next(request)
    if request.headers.get("upgrade", "").lower() == "websocket":
        email = _verify_session_cookie(request.cookies.get("rcp_session", ""))
        if not email:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)
    email = _verify_session_cookie(request.cookies.get("rcp_session", ""))
    if email:
        return await call_next(request)
    login_url = f"{PORTAL_URL}/portal/access/{HOSTED_SLUG}"
    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>rcpCodex — Sign In</title>
<style>*{{box-sizing:border-box;margin:0;padding:0}}body{{background:#0a0a0a;color:#e5e7eb;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh}}.card{{background:#111;border:1px solid #1f2937;border-radius:12px;padding:48px;text-align:center;max-width:380px;width:90%}}h1{{font-size:1.25rem;font-weight:600;margin-bottom:8px}}p{{font-size:.875rem;color:#6b7280;margin-bottom:32px}}a{{display:inline-block;background:#059669;color:#fff;font-weight:500;padding:12px 32px;border-radius:8px;text-decoration:none;font-size:.9rem}}a:hover{{background:#10b981}}.slug{{font-size:.75rem;color:#4b5563;margin-top:24px}}</style>
</head>
<body><div class="card">
<div style="font-size:2rem;margin-bottom:16px">⬡</div>
<h1>rcpCodex</h1>
<p>Sign in via the RemappedProtocol Portal to access this hosted instance.</p>
<a href="{login_url}">Sign in with Portal →</a>
<div class="slug">Instance: {HOSTED_SLUG}</div>
</div></body></html>""", status_code=200)


@app.get("/auth/portal")
def auth_portal(token: str, response: Response):
    """Portal SSO callback — validates a portal-issued token and sets a session cookie."""
    try:
        r = _requests.get(f"{PORTAL_URL}/portal/verify-token", params={"t": token}, timeout=5)
        if r.status_code != 200:
            return HTMLResponse("Access denied. <a href='/'>Try again</a>", status_code=403)
        data = r.json()
        if not data.get("ok") or data.get("slug") != HOSTED_SLUG:
            return HTMLResponse("Access denied. <a href='/'>Try again</a>", status_code=403)
    except Exception:
        return HTMLResponse("Portal unreachable. <a href='/'>Try again</a>", status_code=503)
    resp = Response(status_code=303)
    resp.headers["Location"] = "/"
    resp.set_cookie("rcp_session", _make_session_cookie(data["email"]),
                    httponly=True, max_age=28800, samesite="lax", secure=bool(HOSTED_SLUG))
    return resp

# DB files (we are using ONE database file)
DB_PATH = os.environ.get("RCP_DB_PATH", "rcp.db")

keyring_store = KeyringStore(DB_PATH)
def ensure_labels_db():
    keyring_store.db.execute("""
    CREATE TABLE IF NOT EXISTS labels (
      sub       BLOB PRIMARY KEY,
      label     TEXT,
      zone      TEXT,
      role      INTEGER,
      updated_ts INTEGER NOT NULL
    );
    """)
    keyring_store.db.execute("CREATE INDEX IF NOT EXISTS idx_labels_updated ON labels(updated_ts);")
    keyring_store.db.commit()

ensure_labels_db()
ensure_rcp_schema(keyring_store.db)
ensure_rooms_schema(keyring_store.db)
ensure_meshtastic_schema(keyring_store.db)
ensure_radio_config_schema(keyring_store.db)
tam_store = TAMStoreSQLite(DB_PATH)

# Operator identity (created/loaded at startup)
operator_identity.load_or_create(keyring_store)

# Hosted instance identity (set when running as a cloud-provisioned instance)
HOSTED_SLUG            = os.environ.get("HOSTED_SLUG", "")
PORTAL_URL             = os.environ.get("PORTAL_URL", "https://portal.remappedprotocol.org")
# Session secret: use dedicated key if set, fall back to relay key for backward compat
_PORTAL_SESSION_SECRET = (
    os.environ.get("RCP_SESSION_SECRET")
    or os.environ.get("RCP_RELAY_KEY", "")
)
AGENT_KEY              = os.environ.get("RCP_AGENT_KEY", "")
# Self-hosted API key: opt-in protection for /admin/* endpoints when internet-facing
SELF_API_KEY           = os.environ.get("RCP_API_KEY", "")


def _load_fed_config_from_db() -> dict:
    try:
        rows = keyring_store.db.execute("SELECT key, value FROM fed_config").fetchall()
        return {r[0]: r[1] for r in rows}
    except Exception:
        return {}


_db_fed = _load_fed_config_from_db()

# DB-first, env var fallback — changes via PUT /federation/config persist across restarts
_fed_config: dict = {
    "relay_url":         _db_fed.get("relay_url")         or os.environ.get("RCP_RELAY_URL", ""),
    "api_key":           _db_fed.get("api_key")           or os.environ.get("RCP_RELAY_KEY", ""),
    "auto_sync_minutes": int(_db_fed.get("auto_sync_minutes") or os.environ.get("RCP_RELAY_SYNC_MIN", "30")),
}
_fed_status: dict = {"last_sync_ts": 0, "last_error": "", "ok": True, "tier": ""}


# ── Hosted session helpers ────────────────────────────────────────────────────

def _make_session_cookie(email: str) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"email": email, "exp": int(time.time()) + 28800}).encode()
    ).rstrip(b"=").decode()
    sig = _hmac.new(_PORTAL_SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def _verify_session_cookie(cookie_val: str) -> str | None:
    if not _PORTAL_SESSION_SECRET or not cookie_val:
        return None
    try:
        b64, sig = cookie_val.split(".", 1)
        expected = _hmac.new(_PORTAL_SESSION_SECRET.encode(), b64.encode(), hashlib.sha256).hexdigest()
        if not _hmac.compare_digest(expected, sig):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded))
        if payload["exp"] < time.time():
            return None
        return payload["email"]
    except Exception:
        return None

# Replay protection (in-memory)
replay = ReplayGuard(max_ids=20000)

# Message type values
TYPE_TAM = 1
TYPE_KAM = 2

# Simple in-memory event bus (SSE)
event_queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=2000)

def emit(evt: dict) -> None:
    # best-effort; drop if queue full
    try:
        event_queue.put_nowait(evt)
    except Exception:
        pass

def get_transport_summary(db, node_ids: list[bytes]):
    if not node_ids:
        return {}

    qmarks = ",".join("?" for _ in node_ids)
    rows = db.execute(f"""
      SELECT node_id, transport, status, source
      FROM rcp_transport_last
      WHERE node_id IN ({qmarks})
    """, node_ids).fetchall()

    out = {}
    for nid, transport, status, source in rows:
        d = out.setdefault(nid.hex(), [])
        d.append({
            "transport": transport,
            "status": status,
            "source": source,
        })
    return out

def derive_health(node, transports, now_ts):
    if not node or not node.get("last_seen_ts"):
        return "unknown"

    age = now_ts - node["last_seen_ts"]
    if age > 300:
        return "offline"

    if any(t["status"] == "up" for t in transports):
        return "online"

    return "degraded"

import json
import hashlib
from typing import Any

def _now() -> int:
    return int(time.time())

def _j(obj: Any) -> str:
    try:
        return json.dumps(obj or {}, separators=(",", ":"), ensure_ascii=False)
    except Exception:
        return "{}"

def make_msg_id(fabric: str, src: str | None, ts: int, body: str) -> str:
    # stable-ish id: hash of payload (good enough for v1)
    h = hashlib.sha256()
    h.update((fabric or "").encode())
    h.update(b"|")
    h.update((src or "").encode())
    h.update(b"|")
    h.update(str(ts).encode())
    h.update(b"|")
    h.update((body or "").encode())
    return f"{fabric}:{h.hexdigest()[:24]}"

def get_radio_health_snapshot(db, fabric: str = "meshtastic"):
    now = _now()
    fabric_lc = fabric.lower()

    mesh_row = db.execute("""
      SELECT node_num, node_id, short_name, long_name, last_heard_ts, snr, rssi, updated_ts
      FROM rcp_mesh_node
      WHERE lower(fabric)=?
      ORDER BY COALESCE(last_heard_ts, 0) DESC, updated_ts DESC
      LIMIT 1
    """, (fabric_lc,)).fetchone()

    transport_rows = db.execute("""
        SELECT node_id, transport, status, source, last_seen_ts, meta_json
        FROM rcp_transport_last
        WHERE lower(transport)=?
        ORDER BY COALESCE(last_seen_ts, 0) DESC
        LIMIT 12
    """, (fabric_lc,)).fetchall()

    transport_row = transport_rows[0] if transport_rows else None

    radio = {
        "usb_connected": None,
        "battery_percent": None,
        "tx_count": None,
        "rx_count": None,
        "chutil": None,
        "air_utilization": None,
        "rssi": None,
        "snr": None,
        "last_packet_ts": None,
    }

    network = {
        "online": None,
        "status": None,
    }

    def as_int(v):
        try:
            return int(float(v))
        except Exception:
            return None

    def as_float(v):
        try:
            return float(v)
        except Exception:
            return None

    def set_if_valid(dst: dict, key: str, value, *, kind: str):
        if value is None:
            return

        if kind == "battery":
            iv = as_int(value)
            if iv is not None and 1 <= iv <= 101:
                dst[key] = iv
            return

        if kind == "count":
            iv = as_int(value)
            if iv is not None and iv >= 0:
                dst[key] = iv
            return

        if kind == "util":
            fv = as_float(value)
            if fv is not None and fv > 0:
                dst[key] = fv
            return

        if kind == "rssi":
            fv = as_float(value)
            # Real RSSI is typically negative. Ignore 0.
            if fv is not None and fv < 0:
                dst[key] = fv
            return

        if kind == "snr":
            fv = as_float(value)
            # SNR can be negative or positive, but ignore exact 0 as likely placeholder.
            if fv is not None and abs(fv) > 0.01:
                dst[key] = fv
            return

        if kind == "ts":
            iv = as_int(value)
            if iv is not None and iv > 0:
                dst[key] = iv
            return

    def first_present(d: dict, *keys):
        for k in keys:
            if k in d:
                return d.get(k)
        return None

    def parse_json_obj(raw):
        try:
            obj = json.loads(raw or "{}")
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def has_value(dst: dict, key: str) -> bool:
        return dst.get(key) is not None
    
    def fill_radio_from_meta(dst: dict, meta: dict, row_last_seen_ts=None):
        if not has_value(dst, "battery_percent"):
            set_if_valid(
                dst,
                "battery_percent",
                first_present(meta, "batteryLevel", "battery_percent", "battery", "batt"),
                kind="battery",
            )

        if not has_value(dst, "tx_count"):
            set_if_valid(
                dst,
                "tx_count",
                first_present(meta, "tx_count", "tx"),
                kind="count",
            )

        if not has_value(dst, "rx_count"):
            set_if_valid(
                dst,
                "rx_count",
                first_present(meta, "rx_count", "rx"),
                kind="count",
            )

        if not has_value(dst, "chutil"):
            set_if_valid(
                dst,
                "chutil",
                first_present(meta, "channelUtilization", "channel_utilization", "chutil"),
                kind="util",
            )

        if not has_value(dst, "air_utilization"):
            set_if_valid(
                dst,
                "air_utilization",
                first_present(meta, "airUtilTx", "air_utilization", "airtime_utilization"),
                kind="util",
            )

        if not has_value(dst, "rssi"):
            set_if_valid(
                dst,
                "rssi",
                first_present(meta, "rssi", "last_rssi"),
                kind="rssi",
            )

        if not has_value(dst, "snr"):
            set_if_valid(
                dst,
                "snr",
                first_present(meta, "snr", "last_snr"),
                kind="snr",
            )

        if not has_value(dst, "last_packet_ts"):
            set_if_valid(dst, "last_packet_ts", row_last_seen_ts, kind="ts")

    transport_meta = {}
    transport_status = None
    node_id = None
    last_seen_ts = None

    if transport_row:
        node_id, transport, status, source, last_seen_ts, meta_json = transport_row
        transport_status = (status or "").strip().lower()

        transport_meta = parse_json_obj(meta_json)

    anchored_mesh_row = None

    node_id_text = None
    if isinstance(node_id, (bytes, bytearray)):
        node_id_text = node_id.hex()
    elif node_id is not None:
        node_id_text = str(node_id)

    meta_node_id = first_present(transport_meta, "node_id", "id")
    if meta_node_id:
        meta_node_id = str(meta_node_id).strip().lower()

    lookup_node_id = meta_node_id or node_id_text

    if lookup_node_id:
        anchored_mesh_row = db.execute("""
            SELECT node_num, node_id, short_name, long_name, last_heard_ts, snr, rssi, updated_ts
            FROM rcp_mesh_node
            WHERE lower(node_id)=lower(?)
            ORDER BY COALESCE(last_heard_ts, 0) DESC, updated_ts DESC
            LIMIT 1
            """, (lookup_node_id,)).fetchone()

    fill_radio_from_meta(radio, transport_meta, last_seen_ts)

    for row in transport_rows[1:]:
        if all(
            radio.get(k) is not None
            for k in ("battery_percent", "tx_count", "rx_count", "chutil", "air_utilization", "rssi", "snr", "last_packet_ts")
        ):
            break

        row_node_id, row_transport, row_status, row_source, row_last_seen_ts, row_meta_json = row
        row_meta = parse_json_obj(row_meta_json)
        fill_radio_from_meta(radio, row_meta, row_last_seen_ts)

    chosen_mesh_row = anchored_mesh_row or mesh_row

    if chosen_mesh_row:
        (
            mesh_node_num,
            mesh_node_id,
            mesh_short_name,
            mesh_long_name,
            last_heard_ts,
            mesh_snr,
            mesh_rssi,
            mesh_updated_ts,
        ) = chosen_mesh_row

        set_if_valid(radio, "last_packet_ts", last_heard_ts, kind="ts")

        # Prefer mesh table values when valid
        set_if_valid(radio, "rssi", mesh_rssi, kind="rssi")
        set_if_valid(radio, "snr", mesh_snr, kind="snr")

    fresh_ts_candidates = []

    if radio.get("last_packet_ts") is not None:
        fresh_ts_candidates.append(int(radio["last_packet_ts"]))

    if transport_row:
        _, _, _, _, anchor_last_seen_ts, _ = transport_row
        if anchor_last_seen_ts:
            fresh_ts_candidates.append(int(anchor_last_seen_ts))

    if chosen_mesh_row:
        if last_heard_ts:
            fresh_ts_candidates.append(int(last_heard_ts))
        if mesh_updated_ts:
            fresh_ts_candidates.append(int(mesh_updated_ts))

    if fresh_ts_candidates:
        radio["last_packet_ts"] = max(fresh_ts_candidates)

    pkt = radio["last_packet_ts"]
    age = None if pkt is None else max(0, now - int(pkt))

    # Fold in agent heartbeat: if the agent is alive and connected to the USB port,
    # use whichever timestamp is more recent — last mesh packet or last heartbeat.
    hb_ts = _agent_heartbeats.get(fabric_lc)
    if hb_ts is not None:
        hb_age = max(0, now - hb_ts)
        age = hb_age if age is None else min(age, hb_age)
        # Expose heartbeat time as a synthetic last_packet_ts so the JS can show "Live" / ago()
        if radio["last_packet_ts"] is None:
            radio["last_packet_ts"] = int(hb_ts)

    # Important: this is "recent live radio link", not guaranteed literal USB cable state.
    if age is not None:
        if age <= 120:
            radio["usb_connected"] = True
            network["online"] = True
            network["status"] = "Telemetry fresh"
        elif age <= 600:
            radio["usb_connected"] = True
            network["online"] = True
            network["status"] = "Telemetry warm"
        else:
            radio["usb_connected"] = False
            network["online"] = False
            network["status"] = "Telemetry stale"
    else:
        radio["usb_connected"] = False
        network["online"] = False
        network["status"] = transport_status.title() if transport_status else "No telemetry"

    # Meshcore-specific extras — read from radio_config table (pushed by agent on connect)
    if fabric_lc == "meshcore":
        def _to_mhz(hz):
            try:
                return round(float(hz) / 1e6, 4)
            except Exception:
                return None

        # Pull from radio_config table first (most reliable — agent pushes on connect)
        rc_row = db.execute(
            "SELECT config_json FROM radio_config WHERE fabric=?", ("meshcore",)
        ).fetchone()
        rc = {}
        if rc_row:
            try:
                rc = json.loads(rc_row[0] or "{}")
            except Exception:
                rc = {}

        identity = rc.get("identity", {})
        radio_cfg = rc.get("radio", {})

        # Prefer radio_config values; fall back to transport meta for older agents
        # Units from Meshcore self_info: freq=MHz, bw=kHz, sf/cr=integers, tx_power=dBm
        freq_mhz = radio_cfg.get("freq") or transport_meta.get("freq")
        bw_khz   = radio_cfg.get("bw")   or transport_meta.get("bw")
        sf       = radio_cfg.get("sf")   or transport_meta.get("sf")
        cr       = radio_cfg.get("cr")   or transport_meta.get("radio_cr")
        txpow    = radio_cfg.get("tx_power") or transport_meta.get("tx_power")

        def _safe_float(v):
            try: return float(v)
            except Exception: return None
        def _safe_int(v):
            try: return int(float(v))
            except Exception: return None

        radio["radio_freq_mhz"]     = round(_safe_float(freq_mhz), 4) if freq_mhz is not None else None
        radio["radio_bw_hz"]        = int(_safe_float(bw_khz) * 1000) if bw_khz is not None else None
        radio["radio_sf"]           = _safe_int(sf)
        radio["radio_cr"]           = _safe_int(cr)
        radio["radio_tx_power_dbm"] = _safe_int(txpow)

        cnt_row = db.execute(
            "SELECT COUNT(*) FROM rcp_mesh_node WHERE lower(fabric)=?",
            (fabric_lc,)
        ).fetchone()
        radio["contact_count"] = cnt_row[0] if cnt_row else 0

    return {"radio": radio, "network": network}

@app.get("/health")
def health():
    now = _now()

    try:
        snap = get_radio_health_snapshot(keyring_store.db)
    except Exception as e:
        print("health snapshot error:", e)
        snap = None

    if not isinstance(snap, dict):
        snap = {
            "radio": {
                "usb_connected": False,
                "battery_percent": None,
                "tx_count": None,
                "rx_count": None,
                "chutil": None,
                "air_utilization": None,
                "rssi": None,
                "snr": None,
                "last_packet_ts": None,
            },
            "network": {
                "online": False,
                "status": "Health unavailable",
            },
        }

    return {
        "ok": True,
        "time": now,
        "kam_count": keyring_store.count(),
        "radio": snap.get("radio", {}),
        "network": snap.get("network", {}),
    }


@app.get("/health/all")
def health_all():
    now = _now()
    radios = []
    for f in ("meshtastic", "meshcore", "lxmf"):
        try:
            snap = get_radio_health_snapshot(keyring_store.db, f)
        except Exception:
            continue
        # Include fabric if agent is alive or has recent data
        if _agent_heartbeats.get(f) or snap["radio"].get("last_packet_ts"):
            radios.append({"fabric": f, **snap})
    # Ensure at least one entry so the health card always renders
    if not radios:
        try:
            snap = get_radio_health_snapshot(keyring_store.db, "meshtastic")
            radios.append({"fabric": "meshtastic", **snap})
        except Exception:
            pass
    return {"ok": True, "time": now, "kam_count": keyring_store.count(), "radios": radios}

from fastapi.responses import StreamingResponse
import json

@app.get("/events")
async def events():
    async def gen():
        # Helpful headers: see below
        yield 'retry: 1500\n'  # client reconnect delay (ms)
        yield 'event: hello\ndata: {"ok":true}\n\n'

        # keepalive ping every ~20s even if no events
        last_ping = time.time()

        while True:
            try:
                evt = await asyncio.wait_for(event_queue.get(), timeout=20)
                yield f"data: {json.dumps(evt)}\n\n"

                # drain burst
                while True:
                    try:
                        evt2 = event_queue.get_nowait()
                        yield f"data: {json.dumps(evt2)}\n\n"
                    except Exception:
                        break

            except asyncio.TimeoutError:
                # keepalive ping (prevents some proxies from closing idle SSE)
                yield "event: ping\ndata: {}\n\n"

            await asyncio.sleep(0)

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",  # helps if behind nginx someday
    }
    return StreamingResponse(gen(), media_type="text/event-stream", headers=headers)

@app.post("/ingest")
async def ingest(request: Request):
    """
    Accept raw CBOR bytes containing either a KAM or TAM.
    We first parse the CBOR dict to read 't' then decode and verify accordingly.
    """
    blob = await request.body()
    if not blob:
        return JSONResponse({"ok": False, "error": "empty_body"}, status_code=400)

    # Peek type
    try:
        m = cbor2.loads(blob)
        if not isinstance(m, dict):
            return JSONResponse({"ok": False, "error": "not_cbor_map"}, status_code=400)
        msg_type = m.get("t")
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"cbor_parse_failed: {e}"}, status_code=400)

    # --- KAM ---
    if msg_type == TYPE_KAM:
        try:
            kam = KAM.decode(blob)
        except Exception as e:
            return JSONResponse({"ok": False, "kind": "KAM", "error": f"kam_decode_failed: {e}"}, status_code=400)

        d = replay.check(msg_id=kam.id, ts=kam.ts, exp=kam.exp)
        if not d.ok:
            return JSONResponse({"ok": False, "kind": "KAM", "error": d.reason}, status_code=400)

        if not verify_kam(kam):
            return JSONResponse({"ok": False, "kind": "KAM", "error": "bad_sig_or_kid"}, status_code=400)

        ok, reason, kid = keyring_store.ingest_kam_bytes(blob)
        if ok:
            evt = {"type": "KAM", "kid": kid.hex() if kid else None, "reason": reason, "ts": int(time.time())}
            emit(evt)
            log.debug("EMIT %s", evt)
        if ok and kid:
            now_ts = int(time.time())
            upsert_node_seen(keyring_store.db, kid, now_ts, state="online")
            add_event(keyring_store.db, kid, "kam_ingested", "KAM ingested", now_ts)
            keyring_store.db.commit()
        return {"ok": ok, "kind": "KAM", "reason": reason, "kid": kid.hex() if kid else None}

    # --- TAM ---
    if msg_type == TYPE_TAM:
        try:
            tam = TAM.decode(blob)
        except Exception as e:
            return JSONResponse({"ok": False, "kind": "TAM", "error": f"tam_decode_failed: {e}"}, status_code=400)

        d = replay.check(msg_id=tam.id, ts=tam.ts, exp=tam.exp)
        if not d.ok:
            return JSONResponse({"ok": False, "kind": "TAM", "error": d.reason}, status_code=400)

        pub = keyring_store.resolve_pubkey(tam.sid)
        if pub is None:
            return JSONResponse({"ok": False, "kind": "TAM", "error": "unknown_signer_kam"}, status_code=400)

        if not verify_tam(tam, pub):
            return JSONResponse({"ok": False, "kind": "TAM", "error": "bad_sig"}, status_code=400)

        tam_store.put(tam)
        now_ts = int(time.time())
        upsert_node_seen(keyring_store.db, tam.sid, now_ts, state="online")
        upsert_node_seen(keyring_store.db, tam.sub, now_ts, state="online")
        add_event(keyring_store.db, tam.sub, "tam_about", f"TAM about node from {tam.sid.hex()[:8]}", now_ts)
        keyring_store.db.commit()
        emit({
            "type": "TAM",
            "sid": tam.sid.hex(),
            "sub": tam.sub.hex(),
            "ct": tam.ct,
            "sc": tam.sc,
            "cnf": tam.cnf,
            "ts": int(time.time()),
        })

        return {
            "ok": True,
            "kind": "TAM",
            "sid": tam.sid.hex(),
            "sub": tam.sub.hex(),
            "ct": tam.ct,
            "sc": tam.sc,
            "cnf": tam.cnf,
        }

    return JSONResponse({"ok": False, "error": "unknown_type", "t": msg_type}, status_code=400)


@app.get("/kam/{kid_hex}")
def get_kam(kid_hex: str):
    try:
        kid = bytes.fromhex(kid_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    blob = keyring_store.get_kam_blob(kid)
    if blob is None:
        return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

    return Response(content=blob, media_type="application/cbor")


@app.get("/tam/recent")
def tam_recent(limit: int = 50):
    limit = max(1, min(int(limit), 500))
    out = []
    for _id, blob in tam_store.iter_recent(limit=limit):
        out.append({"id": _id.hex(), "size": len(blob)})
    return {"ok": True, "items": out}

@app.get("/trust/{sub_hex}")
def trust(sub_hex: str, limit: int = 500):
    try:
        sub = bytes.fromhex(sub_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    nowi = int(time.time())
    limit = max(1, min(int(limit), 2000))

    rows = tam_store.list_active_for_subject(sub, now_epoch=nowi, limit=limit)

    # Step 1: group claims per (svc_key, signer) to enable revoke awareness
    signer_claims = {}  # (svc_key, sid_hex) -> list of (ts, ct, cnf, exp, sc)
    all_ev = {}         # svc_key -> list of evidence dicts

    for ts, exp, sc, ct, sid, cnf, svc in rows:
        svc_key = "global" if svc is None else str(int(svc))
        sid_hex = sid.hex() if isinstance(sid, (bytes, bytearray)) else str(sid)
        ct_i, ts_i, cnf_i = int(ct), int(ts), int(cnf)
        signer_claims.setdefault((svc_key, sid_hex), []).append(
            (ts_i, ct_i, cnf_i, int(exp), int(sc))
        )
        evl = all_ev.setdefault(svc_key, [])
        if len(evl) < 10:
            evl.append({"ts": ts_i, "exp": int(exp), "ct": ct_i,
                        "sc": int(sc), "sid": sid_hex, "cnf": cnf_i})

    # Step 2: per-service aggregation with revoke awareness
    svc_map = {}
    for (svc_key, sid_hex), claims in signer_claims.items():
        entry = svc_map.setdefault(svc_key, {"vouch_sum": 0, "warn_sum": 0, "warn_sids": set()})

        best_vouch_ts, best_vouch_cnf = -1, 0
        best_revoke_ts = -1

        for ts_i, ct_i, cnf_i, _exp, _sc in claims:
            if ct_i == 0 and ts_i > best_vouch_ts:    # VOUCH — keep most recent
                best_vouch_ts, best_vouch_cnf = ts_i, cnf_i
            elif ct_i == 4 and ts_i > best_revoke_ts:  # REVOKE — keep most recent
                best_revoke_ts = ts_i
            elif ct_i == 5:                             # WARN — cumulative
                entry["warn_sum"] += cnf_i
                entry["warn_sids"].add(sid_hex)

        # Count vouch only if it is newer than any revoke from this signer
        if best_vouch_ts >= 0 and best_vouch_ts > best_revoke_ts:
            entry["vouch_sum"] += best_vouch_cnf

    # compute status per service
    trust_out = {}
    for svc_key, data in svc_map.items():
        s = int(data.get("vouch_sum", 0))
        warn_s = int(data.get("warn_sum", 0))
        warn_sids = data.get("warn_sids", set())
        unique_warn_signers = len(warn_sids)
        evi = list(all_ev.get(svc_key, []))

        count = len(evi)
        unique_signers = len({e.get("sid") for e in evi if e.get("sid")})

        # signer score rollup (sum of cnf per signer for VOUCH only)
        signer_scores = {}
        for e in evi:
            if e.get("ct") != 0:
                continue
            sid = e.get("sid")
            if not sid:
                continue
            signer_scores[sid] = signer_scores.get(sid, 0) + int(e.get("cnf", 0))

        top = sorted(signer_scores.items(), key=lambda kv: kv[1], reverse=True)[:10]
        top_signers = [{"sid": sid, "score": score} for sid, score in top]

        # FLAGGED takes priority over TRUSTED when warn threshold met
        if warn_s >= 50 and unique_warn_signers >= 2:
            status = "FLAGGED"
        elif s >= 100:
            status = "TRUSTED"
        elif s >= 50:
            status = "NEUTRAL"
        else:
            status = "UNKNOWN"

        trust_out[svc_key] = {
            "status": status,
            "score": s,
            "threshold": 100,
            "warn_score": warn_s,
            "warn_signers": unique_warn_signers,
            "flagged": status == "FLAGGED",
            "explain": f"{count} claim(s), vouch={s}, warn={warn_s}, from {unique_signers} signer(s)",
            "signers": {
                "unique": unique_signers,
                "top": top_signers,
            },
            "evidence": evi,
        }

    return {"ok": True, "sub": sub_hex, "services": trust_out, "now": nowi}

@app.get("/subjects")
def subjects(limit: int = 50, enrich: int = 0):
    nowi = int(time.time())
    limit = max(1, min(int(limit), 2000))

    rows = tam_store.list_active_subjects(now_epoch=nowi, limit=limit)

    items = []
    for sub, last_ts, tam_count in rows:
        sub_hex = sub.hex()

        # Reuse our trust logic by calling the trust evaluator inline (cheap enough for now)
        trust_json = trust(sub_hex, limit=500)
        services = trust_json.get("services", {}) if isinstance(trust_json, dict) else {}

        # Flatten a simple “best” status for UI list
        best_status = "UNKNOWN"
        best_score = 0
        for svc_key, sdata in services.items():
            sc = int(sdata.get("score", 0))
            if sc > best_score:
                best_score = sc
                best_status = sdata.get("status", "UNKNOWN")

        item = {
            "sub": sub_hex,
            "last_ts": last_ts,
            "tam_count": tam_count,
            "best_status": best_status,
            "best_score": best_score,
            "services": services,
        }

        if enrich:
            kam_row = keyring_store.get_kam_row(bytes.fromhex(sub_hex))
            if kam_row:
                item["label"] = kam_row.get("label")
                item["meta_json"] = kam_row.get("meta_json")
                try:
                    meta = json.loads(kam_row.get("meta_json") or "{}")
                except Exception:
                    meta = {}
                item["zone"] = meta.get("zone")
                item["role"] = meta.get("role")

        ovr = keyring_store.get_label_override(bytes.fromhex(sub_hex))
        if ovr:
            if ovr.get("label") is not None:
                item["label"] = ovr["label"]
            if ovr.get("zone") is not None:
                item["zone"] = ovr["zone"]
            if ovr.get("role") is not None:
                item["role"] = ovr["role"]
            item["label_override"] = True
        else:
            item["label_override"] = False

        items.append(item)

    # Batch fetch mesh names via rcp_transport_last (node_id bytes = KAM kid = subject.sub)
    sub_bytes_list = [bytes.fromhex(item["sub"]) for item in items]
    if sub_bytes_list:
        placeholders = ",".join("?" * len(sub_bytes_list))
        try:
            name_rows = keyring_store.db.execute(
                f"SELECT node_id, meta_json FROM rcp_transport_last "
                f"WHERE node_id IN ({placeholders})",
                sub_bytes_list,
            ).fetchall()
            name_map = {}
            for nid, mj in name_rows:
                if nid not in name_map:
                    try:
                        meta = json.loads(mj or "{}")
                        n = (meta.get("longName") or meta.get("long_name")
                             or meta.get("shortName") or meta.get("short_name") or "")
                        if n:
                            name_map[nid] = n
                    except Exception:
                        pass
            for item in items:
                nm = name_map.get(bytes.fromhex(item["sub"]))
                if nm:
                    item["mesh_name"] = nm
        except Exception:
            pass

    return {"ok": True, "now": nowi, "items": items}

@app.get("/node/{id_hex}")
def node(id_hex: str, limit: int = 200):
    try:
        kid = bytes.fromhex(id_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    nowi = int(time.time())
    limit = max(1, min(int(limit), 2000))

    kam = keyring_store.get_kam_meta(kid)

    # Trust about this node (subject)
    trust_json = trust(id_hex, limit=500)
    services = trust_json.get("services", {}) if isinstance(trust_json, dict) else {}

    # Recent TAMs ABOUT this node
    about_rows = tam_store.list_active_for_subject_full(kid, now_epoch=nowi, limit=limit)
    about = []
    for ts, exp, sc, ct, sid, sub, cnf, svc in about_rows:
        about.append({
            "ts": int(ts),
            "exp": int(exp),
            "sc": int(sc),
            "ct": int(ct),
            "sid": sid.hex(),
            "sub": sub.hex(),
            "cnf": int(cnf),
            "svc": "global" if svc is None else str(int(svc)),
        })

    # Recent TAMs ISSUED BY this node (if it’s an operator / signer)
    by_rows = tam_store.list_active_for_signer(kid, now_epoch=nowi, limit=limit)
    issued = []
    for ts, exp, sc, ct, sid, sub, cnf, svc in by_rows:
        issued.append({
            "ts": int(ts),
            "exp": int(exp),
            "sc": int(sc),
            "ct": int(ct),
            "sid": sid.hex(),
            "sub": sub.hex(),
            "cnf": int(cnf),
            "svc": "global" if svc is None else str(int(svc)),
        })

    # --- local label overrides + effective display (for UI convenience) ---
    ovr = keyring_store.get_label_override(bytes.fromhex(id_hex))

    eff = {"label": None, "zone": None, "role": None}

    # from KAM (if exists)
    if kam:
        eff["label"] = kam.get("label")
        try:
            meta = json.loads(kam.get("meta_json") or "{}")
        except Exception:
            meta = {}
        eff["zone"] = meta.get("zone")
        eff["role"] = meta.get("role")

    # apply operator overrides (if exists)
    if ovr:
        if ovr.get("label") is not None:
            eff["label"] = ovr["label"]
        if ovr.get("zone") is not None:
            eff["zone"] = ovr["zone"]
        if ovr.get("role") is not None:
            eff["role"] = ovr["role"]

    # RCP spine: node + transports + events
    mrow = keyring_store.db.execute("""
        SELECT first_seen_ts, last_seen_ts, last_state, pinned, trust_tier, owner_type, tags_json, notes
        FROM rcp_node WHERE node_id = ?;
    """, (kid,)).fetchone()

    rcp_node = None
    if mrow:
        rcp_node = {
            "first_seen_ts": mrow[0],
            "last_seen_ts": mrow[1],
            "last_state": mrow[2],
            "pinned": bool(mrow[3]),
            "trust_tier": mrow[4],
            "owner_type": mrow[5],
            "tags_json": mrow[6],
            "notes": mrow[7],
    }

    trows = keyring_store.db.execute("""
        SELECT transport, status, quality, latency_ms, hop_count, last_seen_ts, meta_json
        FROM rcp_transport_last
        WHERE node_id = ?
        ORDER BY transport ASC;
    """, (kid,)).fetchall()

    transports = [{
        "transport": r[0],
        "status": r[1],
        "quality": r[2],
        "latency_ms": r[3],
        "hop_count": r[4],
        "last_seen_ts": r[5],
        "meta_json": r[6],
    } for r in trows]
    
    # Observed neighbors (peer-to-peer) from reticulum adjacency
    obs_rows = keyring_store.db.execute("""
        SELECT b_node_id, last_seen_ts, COALESCE(hops, 0)
        FROM rcp_rns_adj
        WHERE a_node_id=?
        ORDER BY last_seen_ts DESC
        LIMIT 50
    """, (kid,)).fetchall()

    observed_neighbors = [{
        "id": r[0].hex(),
        "last_ts": int(r[1]),
        "hops": int(r[2]) if r[2] is not None else 0
    } for r in obs_rows]

    erows = keyring_store.db.execute("""
        SELECT event_type, severity, at_ts, actor_type, summary, details_json
        FROM rcp_event
        WHERE node_id = ?
        ORDER BY at_ts DESC
        LIMIT 50;
    """, (kid,)).fetchall()

    events = [{
        "event_type": r[0],
        "severity": r[1],
        "at_ts": r[2],
        "actor_type": r[3],
        "summary": r[4],
        "details_json": r[5],
    } for r in erows]

    return {
        "ok": True,
        "now": nowi,
        "node": id_hex,
        "kam": kam,
        "label_override": ovr,
        "effective": eff,
        "trust": services,
        "tams_about": about,
        "tams_issued": issued,
        "rcp": {"node": rcp_node, "transports": transports, "events": events},
        "health": derive_health(rcp_node, transports, nowi),
        "observed": {"neighbors": observed_neighbors},
    }

@app.get("/graph")
def graph(limit: int = 5000):
    nowi = int(time.time())
    limit = max(1, min(int(limit), 50000))

    rows = tam_store.list_edges_active(now_epoch=nowi, limit=limit)

    # Aggregate edges
    edges = {}
    nodes = set()

    for sid, sub, ct, cnf, svc, ts, exp in rows:
        sid_hex = sid.hex()
        sub_hex = sub.hex()
        nodes.add(sid_hex)
        nodes.add(sub_hex)

        svc_key = "global" if svc is None else str(int(svc))
        ct_i = int(ct)
        cnf_i = int(cnf)

        key = (sid_hex, sub_hex, svc_key, ct_i)
        e = edges.get(key)
        if e is None:
            edges[key] = {
                "from": sid_hex,
                "to": sub_hex,
                "svc": svc_key,
                "ct": ct_i,
                "weight": cnf_i,
                "last_ts": int(ts),
            }
        else:
            e["weight"] += cnf_i
            if int(ts) > e["last_ts"]:
                e["last_ts"] = int(ts)

    return {
        "ok": True,
        "now": nowi,
        "nodes": [{"id": n} for n in nodes],
        "edges": list(edges.values()),
    }

@app.get("/graph_observed")
def graph_observed(limit: int = 5000, undirected: int = 1):
    nowi = int(time.time())
    limit = max(1, min(int(limit), 50000))

    rows = keyring_store.db.execute("""
      SELECT a_node_id, b_node_id, last_seen_ts,
             COALESCE(quality, 0) as quality,
             COALESCE(hops, 0)    as hops
      FROM rcp_rns_adj
      ORDER BY last_seen_ts DESC
      LIMIT ?
    """, (limit,)).fetchall()

    edges = {}
    nodes = set()

    for a, b, last_ts, quality, hops in rows:
        a_hex = a.hex()
        b_hex = b.hex()
        nodes.add(a_hex)
        nodes.add(b_hex)

        # Undirected: canonicalize endpoints
        if undirected:
            u, v = (a_hex, b_hex) if a_hex <= b_hex else (b_hex, a_hex)
        else:
            u, v = a_hex, b_hex

        # Weight heuristic v1: closer hops + optional quality
        hops_i = int(hops) if hops is not None else 0
        q_i = int(quality) if quality is not None else 0
        w = int(max(1, (100 / max(1, hops_i)) + q_i))

        key = (u, v, "reticulum", 999)
        e = edges.get(key)
        if e is None:
            edges[key] = {
                "from": u,
                "to": v,
                "svc": "reticulum",
                "ct": 999,         # observed edge
                "weight": w,
                "last_ts": int(last_ts),
                "hops": hops_i,
                "quality": q_i,
            }
        else:
            # combine weights, keep freshest timestamp, keep best (lowest) hop count
            e["weight"] += w
            if int(last_ts) > int(e["last_ts"]):
                e["last_ts"] = int(last_ts)
            if hops_i and (e.get("hops") in (None, 0) or hops_i < e["hops"]):
                e["hops"] = hops_i
            if q_i > int(e.get("quality", 0)):
                e["quality"] = q_i

    return {
        "ok": True,
        "now": nowi,
        "nodes": [{"id": n} for n in nodes],
        "edges": list(edges.values()),
    }

@app.get("/label/{sub_hex}")
def get_label(sub_hex: str):
    try:
        sub = bytes.fromhex(sub_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)
    row = keyring_store.get_label_override(sub)
    return {"ok": True, "sub": sub_hex, "label": row}

from pydantic import BaseModel
from typing import Optional

class LabelIn(BaseModel):
    label: Optional[str] = None
    zone: Optional[str] = None
    role: Optional[int] = None

@app.post("/label/{sub_hex}")
def set_label(sub_hex: str, body: LabelIn):
    try:
        sub = bytes.fromhex(sub_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    # normalize empty strings -> None
    label = (body.label or "").strip() or None
    zone = (body.zone or "").strip() or None
    role = body.role

    ts = keyring_store.set_label_override(sub, label, zone, role)
    emit({"type": "LABEL", "sub": sub_hex, "label": label, "zone": zone, "role": role, "ts": ts})
    return {"ok": True, "sub": sub_hex, "updated_ts": ts}
@app.post("/admin/backfill_nodes")
def backfill_nodes():
    now_ts = int(time.time())

    # gather distinct node ids from tam + kam
    # NOTE: use keyring_store.db (same file) but tam_store has its own connection.
    # We'll query through keyring_store.db to avoid cross-connection visibility timing.
    rows = keyring_store.db.execute("SELECT DISTINCT sid FROM tam").fetchall()
    rows += keyring_store.db.execute("SELECT DISTINCT sub FROM tam").fetchall()
    rows += keyring_store.db.execute("SELECT DISTINCT kid FROM kam").fetchall()

    seen = set()
    count = 0
    for (b,) in rows:
        if not b or b in seen:
            continue
        seen.add(b)
        upsert_node_seen(keyring_store.db, b, now_ts, state="unknown")
        count += 1

    add_event(keyring_store.db, None, "backfill", f"Backfilled {count} nodes", now_ts)
    keyring_store.db.commit()

    return {"ok": True, "nodes_backfilled": count}

class IngestMsgIn(BaseModel):
    fabric: str
    room_id: Optional[str] = None
    src: Optional[str] = None
    dst: Optional[str] = None
    text: str
    kind: Optional[str] = None
    meta: Optional[dict] = None


def ensure_room_exists(db, room_id: str, *, name: str | None = None, vis: str = "private"):
    now = int(time.time())
    rid = (room_id or "").strip()
    if not rid:
        return

    # If already exists, just bump updated_ts
    row = db.execute("SELECT room_id FROM rcp_room WHERE room_id=?", (rid,)).fetchone()
    if row:
        db.execute("UPDATE rcp_room SET updated_ts=? WHERE room_id=?", (now, rid))
        return

    # Create minimal room
    rname = (name or rid).strip()[:80]
    db.execute("""
      INSERT INTO rcp_room (room_id, name, vis, policy_json, created_ts, updated_ts)
      VALUES (?, ?, ?, ?, ?, ?)
    """, (rid, rname, vis, "{}", now, now))

def ensure_room_route(db, room_id: str, fabric: str, selector: str, meta: dict | None = None, enabled: int = 1):
    now = int(time.time())
    db.execute("""
      INSERT OR IGNORE INTO rcp_room_route
        (room_id, fabric, selector, meta_json, enabled, updated_ts)
      VALUES (?,?,?,?,?,?)
    """, (room_id, fabric, selector, _j(meta or {}), int(enabled), now))

@app.post("/admin/ingest_message")
def ingest_message(body: IngestMsgIn):
    now = _now()

    fabric = (body.fabric or "").strip().lower()
    text = (body.text or "").strip()
    if not fabric or not text:
        return JSONResponse({"ok": False, "error": "fabric_and_text_required"}, status_code=400)

    # ---- Determine room id ----
    rid = (body.room_id or "").strip()
    if not rid:
        rid = "ops"  # fallback default

    # ---- Optional: normalize inbound DM rooms ----
    if fabric == "meshtastic":
        if rid.startswith("dm_mt_") or (body.dst or "").startswith("dm:"):
            try:
                if body.src and body.src.startswith("mt:"):
                    nn = int(body.src.split(":", 1)[1])
                    rid = f"dm_mt_{nn}"
            except Exception:
                pass

    default_name = None
    if rid.startswith("dm_mt_"):
        default_name = f"DM: {body.src or rid}"

    msg_id = make_msg_id(fabric, body.src, now, text)

    try:
        with DB_WRITE_LOCK():
            # ---- Ensure room exists ----
            ensure_room_exists(keyring_store.db, rid, name=default_name, vis="private")

            # If we learned a better name, upgrade DM room name
            if rid.startswith("dm_mt_"):
                try:
                    meta = body.meta or {}
                    nick = (meta.get("shortName") or meta.get("longName") or "").strip()
                    if nick:
                        nowi = int(time.time())
                        keyring_store.db.execute(
                            "UPDATE rcp_room SET name=?, updated_ts=? WHERE room_id=?",
                            (f"DM: {nick}", nowi, rid)
                        )
                except Exception:
                    pass

            # ---- Ensure DM route exists (so reply works) ----
            if rid.startswith("dm_mt_"):
                try:
                    node_num = int(rid.split("_", 2)[2])
                except Exception:
                    node_num = None

                if node_num:
                    ensure_room_route(
                        keyring_store.db,
                        rid,
                        fabric="meshtastic",
                        selector=f"dm:{node_num}",
                        meta={}
                    )

            if fabric == "meshcore" and rid.startswith("dm_mc_") and body.src:
                ensure_room_route(
                    keyring_store.db,
                    rid,
                    fabric="meshcore",
                    selector=f"dest:{body.src}",
                    meta={}
                )

            # ---- Dedup: skip room server echo of operator-sent message ----
            # When a meshcore room server relays a message back to the Pi, it arrives as a
            # CONTACT_MSG_RECV with src=room_server_prefix and room_id=dm_mc_{prefix}.
            # room_send() already stored it with src="operator" — skip the echo.
            if (fabric == "meshcore"
                    and rid.startswith("dm_mc_")
                    and body.src
                    and body.src != "operator"
                    and rid == f"dm_mc_{body.src[:12]}"):
                cutoff = now - 60
                _echo = keyring_store.db.execute(
                    "SELECT 1 FROM rcp_message WHERE room_id=? AND body=? AND src='operator' AND ts>=? LIMIT 1",
                    (rid, text, cutoff)
                ).fetchone()
                if _echo:
                    keyring_store.db.commit()
                    return {"ok": True, "msg_id": msg_id, "dedup": True}

            # ---- Insert message ----
            msg_kind = (body.kind or "text").strip() or "text"
            keyring_store.db.execute("""
              INSERT OR REPLACE INTO rcp_message
                (msg_id, room_id, fabric, src, dst, ts, kind, body, meta_json)
              VALUES(?,?,?,?,?,?,?,?,?)
            """, (
                msg_id,
                rid,
                fabric,
                body.src,
                body.dst,
                now,
                msg_kind,
                text,
                _j(body.meta)
            ))

            keyring_store.db.commit()

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

    emit({
        "type": "MSG",
        "room_id": rid,
        "fabric": fabric,
        "src": body.src,
        "dst": body.dst,
        "ts": now,
        "text": text,
        "meta": body.meta or {}
    })

    return {"ok": True, "msg_id": msg_id}

class TxEnqueueIn(BaseModel):
    fabric: str
    room_id: Optional[str] = None
    selector: Optional[str] = None
    dst: Optional[str] = None
    text: str
    meta: Optional[dict] = None
@app.post("/admin/tx")
def tx_enqueue(body: TxEnqueueIn):
    now = _now()
    fabric = (body.fabric or "").strip()
    text = (body.text or "").strip()
    if not fabric or not text:
        return JSONResponse({"ok": False, "error": "fabric_and_text_required"}, status_code=400)

    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute("""
              INSERT INTO rcp_tx_job(created_ts, fabric, room_id, selector, dst, body, meta_json, status)
              VALUES(?,?,?,?,?,?,?, 'queued')
            """, (now, fabric, body.room_id, body.selector, body.dst, text, _j(body.meta)))

            keyring_store.db.commit()

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

    return {"ok": True}

@app.get("/admin/tx/next")
def tx_next(fabric: str = "meshtastic"):
    now = _now()
    fabric = (fabric or "").strip().lower()

    try:
        with DB_WRITE_LOCK():
            row = keyring_store.db.execute("""
              SELECT job_id, fabric, room_id, selector, dst, body, meta_json, created_ts
              FROM rcp_tx_job
              WHERE status='queued' AND lower(fabric)=?
              ORDER BY created_ts ASC
              LIMIT 1
            """, (fabric,)).fetchone()

            if not row:
                return {"ok": True, "job": None}

            job_id, fabric, room_id, selector, dst, body_text, meta_json, created_ts = row

            # claim it
            keyring_store.db.execute("""
              UPDATE rcp_tx_job SET status='claimed', claimed_ts=?
              WHERE job_id=? AND status='queued'
            """, (now, job_id))
            keyring_store.db.commit()

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

    return {
        "ok": True,
        "job": {
            "job_id": int(job_id),
            "fabric": fabric,
            "room_id": room_id,
            "selector": selector,
            "dst": dst,
            "text": body_text,
            "meta": json.loads(meta_json or "{}"),
            "created_ts": int(created_ts),
        }
    }

class TxAckIn(BaseModel):
    ok: bool = True
    error: Optional[str] = None
@app.post("/admin/tx/{job_id}/ack")
def tx_ack(job_id: int, body: TxAckIn):
    now = _now()

    try:
        with DB_WRITE_LOCK():
            if body.ok:
                keyring_store.db.execute("""
                  UPDATE rcp_tx_job SET status='done', done_ts=?, error=NULL
                  WHERE job_id=?
                """, (now, int(job_id)))
            else:
                keyring_store.db.execute("""
                  UPDATE rcp_tx_job SET status='error', done_ts=?, error=?
                  WHERE job_id=?
                """, (now, body.error or "send_failed", int(job_id)))

            keyring_store.db.commit()

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

    return {"ok": True}


# ── Meshcore-specific action endpoints ─────────────────────────────────────

_mc_pending: dict = {}  # flags polled by meshcore_agent


@app.post("/admin/mc/send_advert")
def mc_send_advert():
    """Queue a flooded network advert from the Meshcore radio."""
    _mc_pending["send_advert"] = True
    return {"ok": True}


@app.get("/admin/mc/pending")
def mc_pending():
    """Meshcore agent polls this to pick up pending actions."""
    actions = dict(_mc_pending)
    _mc_pending.clear()
    return {"ok": True, "actions": actions}


@app.post("/admin/mc/room_join")
def mc_room_join(payload: dict = Body(...)):
    """Queue a room-server login TX job."""
    contact_key = str(payload.get("contact_key", "")).strip()
    password    = str(payload.get("password", "hello")).strip()
    if not contact_key:
        return JSONResponse({"ok": False, "error": "contact_key required"}, status_code=400)
    # Verify room server is known to the agent's companion radio
    row = keyring_store.db.execute(
        "SELECT 1 FROM rcp_mesh_node WHERE fabric='meshcore' AND node_id=? LIMIT 1",
        (contact_key,),
    ).fetchone()
    if not row:
        # Try prefix match (contacts use first N chars)
        prefix_row = keyring_store.db.execute(
            "SELECT 1 FROM rcp_mesh_node WHERE fabric='meshcore' AND node_id LIKE ? LIMIT 1",
            (contact_key[:12] + "%",),
        ).fetchone()
        if not prefix_row:
            return JSONResponse(
                {"ok": False, "error": "room_server_not_in_contacts"},
                status_code=404,
            )
    now = _now()
    import json as _json
    with DB_WRITE_LOCK():
        keyring_store.db.execute("""
            INSERT INTO rcp_tx_job(created_ts, fabric, selector, body, meta_json, status)
            VALUES(?, 'meshcore', ?, ?, ?, 'queued')
        """, (now, f"dest:{contact_key}", password,
              _json.dumps({"login": True})))
        keyring_store.db.commit()
    return {"ok": True}


@app.get("/admin/mc/adverts")
def mc_adverts(limit: int = 50):
    """Return recent Meshcore advert events. Prefers live advert messages; falls back to
    rcp_mesh_node contacts so room servers remain visible after rooms are cleared."""
    limit = max(1, min(int(limit), 200))
    rows = keyring_store.db.execute("""
        SELECT msg_id, room_id, src, ts, body, meta_json
        FROM rcp_message
        WHERE fabric='meshcore' AND kind='advert'
        ORDER BY ts DESC
        LIMIT ?
    """, (limit,)).fetchall()
    items = []
    seen_src: set = set()
    for msg_id, room_id, src, ts, body, meta_json in rows:
        try:
            meta = json.loads(meta_json or "{}")
        except Exception:
            meta = {}
        items.append({
            "msg_id": msg_id,
            "src": src,
            "ts": ts,
            "name": body,
            "adv_type": meta.get("adv_type"),
            "freq": meta.get("freq"),
            "tx_power": meta.get("tx_power"),
        })
        seen_src.add(src)

    # Supplement with rcp_mesh_node contacts not already represented above.
    # This ensures contacts (especially room servers) remain visible after rooms are cleared.
    _hw_to_adv_type = {"CLI": 1, "REP": 2, "ROOM": 3, "STORE": 4}
    try:
        node_rows = keyring_store.db.execute("""
            SELECT node_id, short_name, long_name, hw_model, last_heard_ts
            FROM rcp_mesh_node
            WHERE fabric='meshcore'
            ORDER BY COALESCE(last_heard_ts, 0) DESC
        """).fetchall()
        for node_id, short_name, long_name, hw_model, last_heard_ts in node_rows:
            if not node_id or node_id in seen_src:
                continue
            # hw_model is "meshcore/ROOM", "meshcore/CLI", etc.
            type_part = (hw_model or "").replace("meshcore/", "").upper()
            adv_type = _hw_to_adv_type.get(type_part, 1)
            items.append({
                "msg_id": f"node:{node_id[:12]}",
                "src": node_id,
                "ts": last_heard_ts or 0,
                "name": short_name or long_name or node_id[:12],
                "adv_type": adv_type,
                "freq": None,
                "tx_power": None,
            })
            seen_src.add(node_id)
    except Exception:
        pass

    items.sort(key=lambda x: x["ts"] or 0, reverse=True)
    return {"ok": True, "items": items[:limit]}


class TransportIn(BaseModel):
    transport: str
    status: str
    quality: Optional[int] = None
    latency_ms: Optional[int] = None
    hop_count: Optional[int] = None
    meta: Optional[dict] = None

class TransportBulkItem(BaseModel):
    sub_hex: str
    transport: str
    status: str
    quality: Optional[int] = None
    latency_ms: Optional[int] = None
    hop_count: Optional[int] = None
    meta: Optional[dict] = None

class TransportBulkRequest(BaseModel):
    items: List[TransportBulkItem]

@app.post("/admin/node/transports_bulk")
def set_transports_bulk(body: TransportBulkRequest):
    """Single-transaction bulk transport update — avoids 201 individual POSTs."""
    now_ts = int(time.time())
    n = 0
    try:
        with DB_WRITE_LOCK():
            for item in body.items:
                try:
                    sub = bytes.fromhex(item.sub_hex)
                except Exception:
                    continue
                upsert_node_seen(keyring_store.db, sub, now_ts, state="online")
                upsert_transport_last(
                    keyring_store.db,
                    sub,
                    transport=item.transport,
                    status=item.status,
                    now_ts=now_ts,
                    quality=item.quality,
                    latency_ms=item.latency_ms,
                    hop_count=item.hop_count,
                    meta=item.meta,
                    source="operator",
                )
                n += 1
            keyring_store.db.commit()
    except (sqlite3.OperationalError, RuntimeError) as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse({"ok": False, "error": str(e)}, status_code=503)
    return {"ok": True, "count": n}

@app.post("/admin/node/{sub_hex}/transport")
def set_transport(sub_hex: str, body: TransportIn):
    try:
        sub = bytes.fromhex(sub_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    now_ts = int(time.time())

    try:
        with DB_WRITE_LOCK():
            upsert_node_seen(keyring_store.db, sub, now_ts, state="online")
            upsert_transport_last(
                keyring_store.db,
                sub,
                transport=body.transport,
                status=body.status,
                now_ts=now_ts,
                quality=body.quality,
                latency_ms=body.latency_ms,
                hop_count=body.hop_count,
                meta=body.meta,
                source="operator",
            )
            add_event(
                keyring_store.db,
                sub,
                "transport_set",
                f"Transport {body.transport} => {body.status}",
                now_ts,
                actor_type="operator",
            )
            keyring_store.db.commit()

        return {"ok": True}

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass

        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

@app.post("/admin/sweep_offline")
def sweep_offline(ttl_sec: int = 300, degrade_sec: int = 60):
    now = _now()
    ttl_sec = max(30, min(int(ttl_sec), 86400))
    degrade_sec = max(15, min(int(degrade_sec), ttl_sec))

    try:
        with DB_WRITE_LOCK():
            # mark offline
            keyring_store.db.execute("""
              UPDATE rcp_node
              SET last_state='offline', updated_ts=?
              WHERE last_seen_ts IS NOT NULL
                AND (? - last_seen_ts) > ?
                AND last_state != 'offline'
            """, (now, now, ttl_sec))

            # mark degraded
            keyring_store.db.execute("""
              UPDATE rcp_node
              SET last_state='degraded', updated_ts=?
              WHERE last_seen_ts IS NOT NULL
                AND (? - last_seen_ts) > ?
                AND (? - last_seen_ts) <= ?
                AND last_state NOT IN ('offline','degraded')
            """, (now, now, degrade_sec, now, ttl_sec))

            keyring_store.db.commit()

        return {"ok": True, "now": now, "ttl_sec": ttl_sec, "degrade_sec": degrade_sec}

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass

        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )   
from pydantic import BaseModel
from typing import Optional
import hashlib
import json

@app.post("/admin/agent/heartbeat")
def agent_heartbeat(fabric: str = Body(..., embed=True)):
    _agent_heartbeats[fabric.lower()] = time.time()
    return {"ok": True}


class MeshGatewayIn(BaseModel):
    node_num: int
    port: Optional[str] = None
    label: Optional[str] = None
    meta: Optional[dict] = None

@app.post("/admin/meshtastic/gateway")
def meshtastic_gateway(body: MeshGatewayIn):
    now = _now()

    # Reuse your identity scheme: src string -> sha256 -> 32B node_id
    src = f"mt:{int(body.node_num)}"
    nid = hashlib.sha256(src.encode("utf-8")).digest()

    # Mark transport as UP + tag as gateway in transport meta
    meta = body.meta or {}
    meta.update({
        "gateway": True,
        "src": src,
        "port": body.port,
    })

    try:
        with DB_WRITE_LOCK():
            upsert_node_seen(keyring_store.db, nid, now, state="online")
            upsert_transport_last(
                keyring_store.db,
                nid,
                transport="meshtastic",
                status="up",
                now_ts=now,
                quality=None,
                latency_ms=None,
                hop_count=None,
                meta=meta,
                source="observed",
            )
            if body.label:
                keyring_store.set_label_override(nid, body.label.strip() or None, None, None)
            add_event(
                keyring_store.db,
                nid,
                "gateway_online",
                f"Meshtastic gateway online ({src})",
                now,
                actor_type="system",
                details={"port": body.port, **(body.meta or {})},
            )
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)

    # Return the RCP node hex so you can debug quickly
    return {"ok": True, "src": src, "rcp_node_id": nid.hex()}

@app.delete("/rooms/{room_id}")
def room_delete(room_id: str):
    room_id = (room_id or "").strip()
    if not room_id:
        return JSONResponse({"ok": False, "error": "bad_room_id"}, status_code=400)

    try:
        with DB_WRITE_LOCK():
            # delete messages first (if no FK cascade)
            keyring_store.db.execute("DELETE FROM rcp_message WHERE room_id=?", (room_id,))
            keyring_store.db.execute("DELETE FROM rcp_room_route WHERE room_id=?", (room_id,))
            keyring_store.db.execute("DELETE FROM rcp_room WHERE room_id=?", (room_id,))
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)

    emit({"type":"ROOM_DEL", "room_id": room_id, "ts": int(time.time())})
    return {"ok": True, "room_id": room_id}

@app.get("/node/{id_hex}/graph")
def node_graph(id_hex: str, limit: int = 5000):
    try:
        nid = bytes.fromhex(id_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    nowi = int(time.time())
    limit = max(1, min(int(limit), 50000))

    rows = tam_store.list_edges_active(now_epoch=nowi, limit=limit)

    # inbound/outbound aggregation
    out_map = {}   # neighbor -> weight (all edges)
    in_map  = {}
    out_vouch = {}
    in_vouch  = {}

    total_out = 0
    total_in = 0
    total_out_v = 0
    total_in_v = 0

    for sid, sub, ct, cnf, svc, ts, exp in rows:
        cnf_i = int(cnf)
        ct_i = int(ct)

        # outbound: nid -> sub
        if sid == nid:
            total_out += cnf_i
            k = sub
            out_map[k] = out_map.get(k, 0) + cnf_i
            if ct_i == 0:  # VOUCH
                total_out_v += cnf_i
                out_vouch[k] = out_vouch.get(k, 0) + cnf_i

        # inbound: sid -> nid
        if sub == nid:
            total_in += cnf_i
            k = sid
            in_map[k] = in_map.get(k, 0) + cnf_i
            if ct_i == 0:  # VOUCH
                total_in_v += cnf_i
                in_vouch[k] = in_vouch.get(k, 0) + cnf_i

    def top_n(m: dict[bytes,int], n: int = 10):
        items = sorted(m.items(), key=lambda kv: kv[1], reverse=True)[:n]
        return [{"id": k.hex(), "w": v} for k, v in items]

    # ---- compute top lists once ----
    top_out = top_n(out_map, 8)
    top_in = top_n(in_map, 8)
    top_out_v = top_n(out_vouch, 8)
    top_in_v = top_n(in_vouch, 8)

    # ---- collect neighbor ids from those lists ----
    neighbor_ids: set[bytes] = set()
    for lst in (top_out, top_in, top_out_v, top_in_v):
        for x in lst:
            try:
                neighbor_ids.add(bytes.fromhex(x["id"]))
            except Exception:
                pass

    # ---- look up neighbor transports ----
    neighbor_transports = get_transport_summary(keyring_store.db, list(neighbor_ids))

    return {
        "ok": True,
        "node": id_hex,
        "now": nowi,
        "counts": {
            "peers_all": len(set(out_map.keys()) | set(in_map.keys())),
            "out_peers": len(out_map),
            "in_peers": len(in_map),
            "peers_vouch": len(set(out_vouch.keys()) | set(in_vouch.keys())),
            "out_vouch_peers": len(out_vouch),
            "in_vouch_peers": len(in_vouch),
        },
        "weights": {
            "out_total": total_out,
            "in_total": total_in,
            "out_vouch_total": total_out_v,
            "in_vouch_total": total_in_v,
        },
        "top": {
            "out": top_out,
            "in": top_in,
            "out_vouch": top_out_v,
            "in_vouch": top_in_v,
        },
        "neighbor_transports": neighbor_transports,
    }

@app.get("/rcp/nodes")
def rcp_nodes(limit: int = 200):
    limit = max(1, min(int(limit), 2000))
    nowi = int(time.time())

    rows = keyring_store.db.execute("""
      SELECT node_id, last_seen_ts, last_state, trust_tier, owner_type, pinned, updated_ts
      FROM rcp_node
      ORDER BY COALESCE(last_seen_ts, 0) DESC
      LIMIT ?
    """, (limit,)).fetchall()

    items = []
    for node_id, last_seen_ts, last_state, trust_tier, owner_type, pinned, updated_ts in rows:
        trows = keyring_store.db.execute("""
          SELECT transport, status, quality, latency_ms, hop_count, source, last_seen_ts, meta_json
          FROM rcp_transport_last
          WHERE node_id=?
          ORDER BY transport ASC
        """, (node_id,)).fetchall()

        transports = [{
          "transport": r[0],
          "status": r[1],
          "quality": r[2],
          "latency_ms": r[3],
          "hop_count": r[4],
          "source": r[5],
          "last_seen_ts": r[6],
          "meta_json": r[7] or "{}",
        } for r in trows]

        mesh_node_id = None
        mesh_node_num = None
        mesh_short_name = None
        mesh_long_name = None

        for t in transports:
            if (t.get("transport") or "").lower() != "meshtastic":
                continue

            try:
                meta = json.loads(t.get("meta_json") or "{}")
            except Exception:
                meta = {}

            mesh_node_id = meta.get("node_id") or mesh_node_id
            mesh_node_num = meta.get("node_num") or mesh_node_num
            mesh_short_name = (
                meta.get("shortName")
                or meta.get("short_name")
                or meta.get("short")
                or mesh_short_name
            )
            mesh_long_name = (
                meta.get("longName")
                or meta.get("long_name")
                or meta.get("name")
                or mesh_long_name
            )
            break

        # Fallback: rcp_mesh_node has names from the nodes_upsert path even when transport meta doesn't
        if (mesh_short_name is None and mesh_long_name is None) and mesh_node_num is not None:
            mn = keyring_store.db.execute(
                "SELECT short_name, long_name FROM rcp_mesh_node "
                "WHERE fabric='meshtastic' AND node_num=? LIMIT 1",
                (int(mesh_node_num),),
            ).fetchone()
            if mn:
                mesh_short_name = mn[0] or mesh_short_name
                mesh_long_name = mn[1] or mesh_long_name

        # Overlay TAM-derived trust status so synced trust from relay is visible
        tam_status = "UNKNOWN"
        tam_score = 0
        try:
            tam_rows = tam_store.list_active_for_subject(node_id, now_epoch=nowi, limit=100)
            vouch_sum = 0
            warn_sum = 0
            warn_sids: set = set()
            seen_revoke: dict = {}
            seen_vouch: dict = {}
            for ts_r, _exp, _sc, ct_r, sid_r, cnf_r, _svc in tam_rows:
                sid_h = sid_r.hex() if isinstance(sid_r, (bytes, bytearray)) else str(sid_r)
                if int(ct_r) == 0:  # VOUCH
                    if ts_r > seen_vouch.get(sid_h, (-1, 0))[0]:
                        seen_vouch[sid_h] = (ts_r, cnf_r)
                elif int(ct_r) == 4:  # REVOKE
                    seen_revoke[sid_h] = max(seen_revoke.get(sid_h, -1), ts_r)
                elif int(ct_r) == 5:  # WARN
                    warn_sum += int(cnf_r)
                    warn_sids.add(sid_h)
            for sid_h, (vts, vcnf) in seen_vouch.items():
                if vts > seen_revoke.get(sid_h, -1):
                    vouch_sum += int(vcnf)
            if warn_sum >= 50 and len(warn_sids) >= 2:
                tam_status = "FLAGGED"
            elif vouch_sum >= 100:
                tam_status = "TRUSTED"
            elif vouch_sum >= 50:
                tam_status = "NEUTRAL"
            tam_score = vouch_sum
        except Exception:
            pass

        items.append({
            "node_id": node_id.hex(),
            "last_seen_ts": int(last_seen_ts) if last_seen_ts is not None else None,
            "state": last_state,
            "trust_tier": trust_tier,
            "tam_status": tam_status,
            "tam_score": tam_score,
            "owner_type": owner_type,
            "pinned": int(pinned),
            "updated_ts": int(updated_ts),
            "mesh_node_id": mesh_node_id,
            "mesh_node_num": int(mesh_node_num) if mesh_node_num is not None else None,
            "mesh_short_name": mesh_short_name,
            "mesh_long_name": mesh_long_name,
            "transports": transports,
        })

    return {"ok": True, "now": nowi, "items": items}
    
@app.patch("/rcp/node/{node_hex}")
def rcp_update_node(node_hex: str, body: dict = Body(...)):
    try:
        node_id = bytes.fromhex(node_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_node_id"}, status_code=400)

    row = keyring_store.db.execute(
        "SELECT 1 FROM rcp_node WHERE node_id = ?",
        (node_id,)
    ).fetchone()

    if not row:
        return JSONResponse({"ok": False, "error": "node_not_found"}, status_code=404)

    pinned = 1 if bool(body.get("pinned", False)) else 0
    trust_tier = str(body.get("trust_tier") or "unknown")
    owner_type = str(body.get("owner_type") or "unknown")
    notes = str(body.get("notes") or "")
    nowi = int(time.time())

    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute("""
                UPDATE rcp_node
                SET pinned = ?,
                    trust_tier = ?,
                    owner_type = ?,
                    notes = ?,
                    updated_ts = ?
                WHERE node_id = ?
            """, (pinned, trust_tier, owner_type, notes, nowi, node_id))
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)

    return {"ok": True}

@app.get("/rcp/global_map")
def rcp_global_map(since_hours: int = 24):
    """Proxy the relay's global map, merged with local GPS nodes as a fallback."""
    relay_url   = _fed_config.get("relay_url", "").rstrip("/")
    api_key     = _fed_config.get("api_key", "")
    since_local = int(time.time()) - (since_hours * 3600)

    # Always include local nodes (GPS and non-GPS) for the fallback + directory
    local_nodes: list = []
    try:
        rows = keyring_store.db.execute(
            """SELECT fabric, node_id, node_num, short_name, lat, lon, last_heard_ts, updated_ts
               FROM rcp_mesh_node
               WHERE (last_heard_ts >= ? OR updated_ts >= ?)""",
            (since_local, since_local),
        ).fetchall()
        for r in rows:
            fabric, node_id_raw, node_num, short_name, lat, lon, last_heard_ts, updated_ts = r
            try:
                n_num = int(node_num or 0)
                if fabric == "meshcore":
                    _src = f"mc:{node_id_raw or n_num}"
                elif fabric == "lxmf":
                    _src = f"lxmf:{node_id_raw or n_num}"
                else:
                    _src = f"mt:{n_num}"
                rcp_id = hashlib.sha256(_src.encode()).hexdigest()
            except Exception:
                continue
            local_nodes.append({
                "node_id":      rcp_id,
                "name":         short_name or rcp_id[:8],
                "fabric":       fabric,
                "last_seen_ts": last_heard_ts or updated_ts,
                "reporter_count": 1,
                "lat":          lat if lat and lat != 0.0 else None,
                "lon":          lon if lon and lon != 0.0 else None,
                "trust_status": "UNKNOWN",
                "vouch_count":  0,
                "warn_count":   0,
                "source":       "local",
            })
    except Exception:
        pass

    if not relay_url:
        return {"ok": True, "nodes": local_nodes, "relay_url": None,
                "since_hours": since_hours}

    try:
        headers = {"X-RCP-Key": api_key} if api_key else {}
        r = requests.get(f"{relay_url}/relay/map",
                         params={"since_hours": since_hours},
                         headers=headers, timeout=10)
        data = r.json()
        relay_nodes = data.get("nodes", [])
        # Enrich relay nodes with local friendly names
        local_name_map = {n["node_id"]: n["name"] for n in local_nodes if n.get("name")}
        for n in relay_nodes:
            if "name" not in n or not n.get("name"):
                n["name"] = local_name_map.get(n["node_id"])
        # Relay nodes take precedence (have multi-reporter trust); local fills gaps
        relay_ids   = {n["node_id"] for n in relay_nodes}
        data["nodes"]     = relay_nodes + [n for n in local_nodes if n["node_id"] not in relay_ids]
        data["relay_url"] = relay_url
        return data
    except Exception as exc:
        return {"ok": True, "nodes": local_nodes, "relay_url": relay_url,
                "error": str(exc), "since_hours": since_hours}


@app.get("/observed/stats")
def observed_stats(limit: int = 5000):
    limit = max(1, min(int(limit), 50000))
    rows = keyring_store.db.execute("""
      SELECT a_node_id, COUNT(*) as deg, MAX(last_seen_ts) as last_ts
      FROM rcp_rns_adj
      GROUP BY a_node_id
      ORDER BY deg DESC
      LIMIT ?
    """, (limit,)).fetchall()

    items = [{"id": r[0].hex(), "deg": int(r[1]), "last_ts": int(r[2])} for r in rows]
    return {"ok": True, "items": items}

from collections import deque

@app.get("/observed/path")
def observed_path(a: str, b: str, max_hops: int = 10):
    try:
        a_id = bytes.fromhex(a)
        b_id = bytes.fromhex(b)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_hex"}, status_code=400)

    max_hops = max(1, min(int(max_hops), 30))

    # Build adjacency (fast enough for now; later we can cache)
    rows = keyring_store.db.execute("""
      SELECT a_node_id, b_node_id
      FROM rcp_rns_adj
    """).fetchall()

    adj = {}
    for x, y in rows:
        adj.setdefault(x, set()).add(y)

    # BFS
    q = deque([a_id])
    prev = {a_id: None}
    depth = {a_id: 0}

    while q:
        cur = q.popleft()
        if cur == b_id:
            break
        if depth[cur] >= max_hops:
            continue
        for nxt in adj.get(cur, ()):
            if nxt in prev:
                continue
            prev[nxt] = cur
            depth[nxt] = depth[cur] + 1
            q.append(nxt)

    if b_id not in prev:
        return {"ok": True, "found": False, "path": []}

    # reconstruct
    path = []
    cur = b_id
    while cur is not None:
        path.append(cur.hex())
        cur = prev[cur]
    path.reverse()

    return {"ok": True, "found": True, "path": path}

from pydantic import BaseModel
from typing import Optional, List, Dict

class RoomRouteIn(BaseModel):
    fabric: str              # 'meshtastic' | 'lxmf' | 'reticulum'
    selector: str            # 'chan:3' | 'dest:...' | 'tag:ops'
    enabled: int = 1
    meta: Optional[dict] = None

class RoomCreateIn(BaseModel):
    room_id: str
    name: str
    vis: str = "private"
    policy: Optional[dict] = None
    routes: Optional[List[RoomRouteIn]] = None

class RoomSendIn(BaseModel):
    text: str
    # optional override: send on a particular fabric/selector (otherwise use room routes)
    fabric: Optional[str] = None
    selector: Optional[str] = None

@app.get("/rooms")
def rooms():
    rows = keyring_store.db.execute("""
      SELECT room_id, name, vis, policy_json, created_ts, updated_ts
      FROM rcp_room
      ORDER BY updated_ts DESC
    """).fetchall()

    items = []
    for room_id, name, vis, policy_json, created_ts, updated_ts in rows:
        rrows = keyring_store.db.execute("""
          SELECT fabric, selector, enabled, meta_json, updated_ts
          FROM rcp_room_route
          WHERE room_id=?
          ORDER BY fabric ASC, selector ASC
        """, (room_id,)).fetchall()

        routes = [{
            "fabric": rr[0],
            "selector": rr[1],
            "enabled": int(rr[2]),
            "meta": json.loads(rr[3] or "{}"),
            "updated_ts": int(rr[4]),
        } for rr in rrows]

        items.append({
            "room_id": room_id,
            "name": name,
            "vis": vis,
            "policy": json.loads(policy_json or "{}"),
            "created_ts": int(created_ts),
            "updated_ts": int(updated_ts),
            "routes": routes,
        })

    return {"ok": True, "items": items}

@app.post("/rooms")
def create_room(body: RoomCreateIn):
    now = _now()
    rid = (body.room_id or "").strip()
    if not rid:
        return JSONResponse({"ok": False, "error": "room_id_required"}, status_code=400)

    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute("""
              INSERT INTO rcp_room(room_id, name, vis, policy_json, created_ts, updated_ts)
              VALUES(?,?,?,?,?,?)
              ON CONFLICT(room_id) DO UPDATE SET
                name=excluded.name,
                vis=excluded.vis,
                policy_json=excluded.policy_json,
                updated_ts=excluded.updated_ts
            """, (rid, body.name.strip(), body.vis.strip(), _j(body.policy), now, now))

            # routes (optional)
            if body.routes:
                for r in body.routes:
                    keyring_store.db.execute("""
                      INSERT INTO rcp_room_route(room_id, fabric, selector, meta_json, enabled, updated_ts)
                      VALUES(?,?,?,?,?,?)
                      ON CONFLICT(room_id, fabric, selector) DO UPDATE SET
                        meta_json=excluded.meta_json,
                        enabled=excluded.enabled,
                        updated_ts=excluded.updated_ts
                    """, (rid, r.fabric.strip(), r.selector.strip(), _j(r.meta), int(r.enabled), now))

            add_event(keyring_store.db, None, "room_create", f"Room {rid} created/updated", now, actor_type="operator")
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)

    emit({"type": "ROOM", "op": "upsert", "room_id": rid, "ts": now})
    return {"ok": True, "room_id": rid}

@app.get("/rooms/{room_id}/messages")
def room_messages(room_id: str, limit: int = 200):
    limit = max(1, min(int(limit), 500))
    rows = keyring_store.db.execute("""
      SELECT msg_id, room_id, fabric, src, dst, ts, kind, body, meta_json
      FROM rcp_message
      WHERE room_id=?
      ORDER BY ts DESC
      LIMIT ?
    """, (room_id, limit)).fetchall()

    items = [{
        "msg_id": r[0],
        "room_id": r[1],
        "fabric": r[2],
        "src": r[3],
        "dst": r[4],
        "ts": int(r[5]),
        "kind": r[6],
        "body": r[7],
        "meta": json.loads(r[8] or "{}"),
    } for r in rows]

    items.reverse()  # UI usually wants oldest->newest
    return {"ok": True, "room_id": room_id, "items": items}

def _room_routes(room_id: str):
    rrows = keyring_store.db.execute("""
      SELECT fabric, selector, enabled, meta_json
      FROM rcp_room_route
      WHERE room_id=? AND enabled=1
      ORDER BY fabric ASC, selector ASC
    """, (room_id,)).fetchall()
    out = []
    for fabric, selector, enabled, meta_json in rrows:
        out.append({
            "fabric": fabric,
            "selector": selector,
            "meta": json.loads(meta_json or "{}"),
        })
    return out

@app.post("/rooms/{room_id}/send")
def room_send(room_id: str, body: RoomSendIn):
    now = _now()
    text = (body.text or "").strip()
    if not text:
        return JSONResponse({"ok": False, "error": "empty_text"}, status_code=400)

    # choose routes:
    if body.fabric and body.selector:
        routes = [{"fabric": body.fabric.strip(), "selector": body.selector.strip(), "meta": {}}]
    else:
        routes = _room_routes(room_id)

    try:
        with DB_WRITE_LOCK():
            # Self-heal ops ONLY if there are no configured routes
            if not routes and room_id == "ops":
                ensure_room_route(keyring_store.db, "ops", "meshtastic", "chan:0", meta={"auto": True}, enabled=1)
                keyring_store.db.commit()
                routes = _room_routes("ops")

            # Self-heal Meshcore public channel rooms (chan_mc_N)
            if not routes and room_id.startswith("chan_mc_"):
                chan_idx = room_id.split("_")[-1]
                ensure_room_route(keyring_store.db, room_id, "meshcore", f"chan:{chan_idx}", meta={"auto": True}, enabled=1)
                keyring_store.db.commit()
                routes = _room_routes(room_id)

            if not routes:
                routes = [{"fabric": "local", "selector": "room", "meta": {"note": "no_routes_configured"}}]

            fabric0 = routes[0]["fabric"]
            msg_id = make_msg_id(fabric0, src="operator", ts=now, body=text)

            # enqueue tx jobs for all agent-facing routes
            for r in routes:
                fabric_r = (r.get("fabric") or "").strip().lower()
                if not fabric_r or fabric_r == "local":
                    continue
                keyring_store.db.execute("""
                  INSERT INTO rcp_tx_job(created_ts, fabric, room_id, selector, body, meta_json, status)
                  VALUES(?,?,?,?,?,?, 'queued')
                """, (now, fabric_r, room_id, r.get("selector"), text, _j({"routes": routes})))

            keyring_store.db.execute("""
              INSERT OR REPLACE INTO rcp_message(msg_id, room_id, fabric, src, dst, ts, kind, body, meta_json)
              VALUES(?,?,?,?,?,?,?,?,?)
            """, (msg_id, room_id, fabric0, "operator", routes[0].get("selector"), now, "text", text, _j({"routes": routes})))

            add_event(
                keyring_store.db,
                None,
                "room_send",
                f"Sent to room {room_id}",
                now,
                actor_type="operator",
                details={"room_id": room_id, "routes": routes}
            )
            keyring_store.db.commit()

    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse(
            {"ok": False, "error": f"sqlite_operational_error: {e}"},
            status_code=503,
        )

    emit({
        "type": "MSG",
        "room_id": room_id,
        "fabric": fabric0,
        "src": "operator",
        "dst": routes[0]["selector"],
        "ts": now,
        "text": text,
        "meta": {"routes": routes},
    })

    return {"ok": True, "msg_id": msg_id, "routes": routes}

@app.post("/admin/rooms/{room_id}/ensure_default")
def ensure_default_room(room_id: str):
    now = _now()

    rid = (room_id or "").strip()
    if not rid:
        return JSONResponse({"ok": False, "error": "bad_room_id"}, status_code=400)

    try:
        with DB_WRITE_LOCK():
            ensure_room_exists(keyring_store.db, rid, name=("Ops" if rid == "ops" else rid), vis="private")
            if rid == "ops":
                ensure_room_route(
                    keyring_store.db,
                    rid,
                    fabric="meshtastic",
                    selector="chan:0",
                    meta={"note": "default ops channel"},
                    enabled=1
                )
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)
    return {"ok": True, "room_id": rid}

from pydantic import BaseModel
from typing import Optional, List

class MeshNodeIn(BaseModel):
    node_num: int
    node_id: str
    short_name: Optional[str] = None
    long_name: Optional[str] = None
    hw_model: Optional[str] = None
    role: Optional[str] = None
    last_heard_ts: Optional[int] = None
    hops_away: Optional[int] = None
    snr: Optional[float] = None
    rssi: Optional[float] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    alt: Optional[int] = None

class MeshNodesUpsertIn(BaseModel):
    fabric: str = "meshtastic"
    nodes: List[MeshNodeIn] = []

@app.post("/admin/meshtastic/nodes_upsert")
def meshtastic_nodes_upsert(body: MeshNodesUpsertIn):
    now = _now()
    fabric = (body.fabric or "meshtastic").strip().lower()

    n = 0
    try:
        with DB_WRITE_LOCK():
            for it in (body.nodes or []):
                try:
                    upsert_mesh_node(
                        keyring_store.db,
                        fabric=fabric,
                        node_num=int(it.node_num),
                        node_id=str(it.node_id),
                        short_name=(it.short_name or None),
                        long_name=(it.long_name or None),
                        hw_model=(it.hw_model or None),
                        role=(it.role or None),
                        last_heard_ts=(int(it.last_heard_ts) if it.last_heard_ts is not None else None),
                        hops_away=(int(it.hops_away) if it.hops_away is not None else None),
                        snr=(float(it.snr) if it.snr is not None else None),
                        rssi=(float(it.rssi) if it.rssi is not None else None),
                        lat=(float(it.lat) if it.lat is not None else None),
                        lon=(float(it.lon) if it.lon is not None else None),
                        alt=(int(it.alt) if it.alt is not None else None),
                        now_ts=now,
                    )
                    n += 1
                except Exception:
                    continue
            try:
                keyring_store.db.commit()
            except Exception:
                keyring_store.db.rollback()
    except RuntimeError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=503)
    except sqlite3.OperationalError as e:
        try:
            keyring_store.db.rollback()
        except Exception:
            pass
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)

    emit({"type": "MESH_DIR", "fabric": fabric, "count": n, "ts": now})
    return {"ok": True, "count": n}

from fastapi import Query
import time

@app.get("/mesh/nodes")
def mesh_nodes(
    fabric: str = "meshtastic",
    limit: int = 200,
    offset: int = 0,
    max_age_sec: int | None = Query(default=None),
    only_fresh: int = Query(default=0),  # 0/1
):
    now = _now()
    fabric = (fabric or "").strip()

    where = ["fabric=?"]
    args: list = [fabric]

    if only_fresh:
        cutoff = int(now - 900)  # 15 minutes
        where.append("(last_heard_ts IS NOT NULL AND last_heard_ts >= ?)")
        args.append(cutoff)
    elif max_age_sec is not None:
        cutoff = int(now - int(max_age_sec))
        where.append("(last_heard_ts IS NOT NULL AND last_heard_ts >= ?)")
        args.append(cutoff)

    sql = f"""
      SELECT fabric,node_num,node_id,short_name,long_name,hw_model,role,
             last_heard_ts,hops_away,snr,rssi,lat,lon,alt,updated_ts
      FROM rcp_mesh_node
      WHERE {" AND ".join(where)}
      ORDER BY COALESCE(last_heard_ts,0) DESC, updated_ts DESC
      LIMIT ? OFFSET ?
    """
    args.extend([int(limit), int(offset)])

    rows = keyring_store.db.execute(sql, tuple(args)).fetchall()

    def rcp_id_for_node(fab: str, node_num: int, node_id: str | None) -> str:
        if fab == "meshcore":
            src = f"mc:{node_id or int(node_num)}"
        elif fab == "lxmf":
            src = f"lxmf:{node_id or int(node_num)}"
        else:
            src = f"mt:{int(node_num)}"
        return hashlib.sha256(src.encode("utf-8")).digest().hex()

    items = []
    for r in rows:
        (fabric,node_num,node_id,short_name,long_name,hw_model,role,
         last_heard_ts,hops_away,snr,rssi,lat,lon,alt,updated_ts) = r
        items.append({
            "fabric": fabric,
            "node_num": int(node_num),
            "node_id": node_id,
            "rcp_node_id": rcp_id_for_node(fabric, int(node_num), node_id),
            "short_name": short_name,
            "long_name": long_name,
            "hw_model": hw_model,
            "role": role,
            "last_heard_ts": int(last_heard_ts) if last_heard_ts is not None else None,
            "hops_away": hops_away,
            "snr": snr,
            "rssi": rssi,
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "updated_ts": int(updated_ts),
        })

    return {"ok": True, "items": items, "now": int(now)}

# ---------------------------------------------------------------------------
# Flash endpoints
# ---------------------------------------------------------------------------
import subprocess
import sys
import tempfile
import urllib.request
import urllib.error
from threading import Lock
from fastapi import BackgroundTasks, UploadFile, File, Form

_flash_lock = Lock()
_flash_lines: list = []
_flash_running = False

_agent_heartbeats: dict[str, float] = {}  # fabric → unix timestamp


class FlashStartIn(BaseModel):
    port: str
    firmware_url: str
    flash_addr: str = "0x0"
    baud: int = 460800
    zip_entry: str = ""   # if set: firmware_url is a .zip; extract this entry before flashing
    full_erase: bool = False        # if True: download all parts → erase → multi-region flash
    factory_parts: list = []       # [{zip_entry: str, addr: str}, ...]


def _flash_emit(line: str) -> None:
    _flash_lines.append(line)
    log.debug("[FLASH] %s", line)


def _run_esptool(port: str, parts: list, baud: int) -> None:
    # parts = [(addr, bin_path), ...]
    cmd = [sys.executable, "-m", "esptool", "--port", port, "--baud", str(baud), "write_flash"]
    for addr, path in parts:
        cmd += [addr, path]
    _flash_emit("$ " + " ".join(cmd))
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for line in proc.stdout:
            _flash_emit(line.rstrip())
        proc.wait()
        if proc.returncode == 0:
            _flash_emit("✓ Flash complete!")
        else:
            _flash_emit(f"✗ esptool exited with code {proc.returncode}")
    except FileNotFoundError:
        _flash_emit("ERROR: esptool not found — is it installed? (pip install esptool)")


def _run_erase(port: str, baud: int) -> bool:
    cmd = [sys.executable, "-m", "esptool", "--port", port, "--baud", str(baud), "erase-flash"]
    _flash_emit("$ " + " ".join(cmd))
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            _flash_emit(line.rstrip())
        proc.wait()
        if proc.returncode == 0:
            _flash_emit("✓ Erase complete — ready to flash.")
            return True
        _flash_emit(f"✗ erase_flash exited with code {proc.returncode}")
        return False
    except FileNotFoundError:
        _flash_emit("ERROR: esptool not found — is it installed? (pip install esptool)")
        return False


def _do_flash(port: str, firmware_url: str, flash_addr: str, baud: int,
              zip_entry: str = "", full_erase: bool = False,
              factory_parts: list | None = None) -> None:
    global _flash_running
    with _flash_lock:
        _flash_lines.clear()
        _flash_running = True
    tmp_paths: list[str] = []
    try:
        if full_erase:
            if not factory_parts:
                _flash_emit("ERROR: No factory parts defined for this board.")
                _flash_emit("Use 'Flash Now' without 'Full erase' for a standard OTA update.")
                return

            import zipfile as _zf
            # Step 1: Download platform zip and extract ALL factory parts BEFORE touching device
            _flash_emit("Fetching factory binaries from platform zip ...")
            _flash_emit(f"Downloading {firmware_url} ...")
            with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as ztmp:
                zip_tmp = ztmp.name
            tmp_paths.append(zip_tmp)
            req = urllib.request.Request(firmware_url, headers={"User-Agent": "rcpCodex/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                with open(zip_tmp, "wb") as f:
                    f.write(r.read())

            extracted: list[tuple[str, str]] = []  # (addr, bin_path)
            with _zf.ZipFile(zip_tmp) as zf:
                names = zf.namelist()
                for part in factory_parts:
                    ze = part["zip_entry"]
                    addr = part["addr"]
                    if ze not in names:
                        _flash_emit(f"ERROR: {ze} not found in platform zip.")
                        _flash_emit("Your device has NOT been erased — it is safe.")
                        return
                    _flash_emit(f"  Extracting {ze} ...")
                    data = zf.read(ze)
                    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as btmp:
                        btmp.write(data)
                        extracted.append((addr, btmp.name))
                        tmp_paths.append(btmp.name)

            # Step 2: All binaries verified on disk — NOW safe to erase
            _flash_emit("--- Step 1/2: Full chip erase ---")
            ok = _run_erase(port, baud)
            if not ok:
                _flash_emit("Erase failed. Device firmware may still be intact.")
                return

            # Step 3: Flash all 3 regions in one esptool write_flash call
            _flash_emit(f"--- Step 2/2: Writing factory image ({len(extracted)} regions) ---")
            for addr, _ in extracted:
                ze = next(p["zip_entry"] for p in factory_parts if p["addr"] == addr)
                _flash_emit(f"  {addr} ← {ze}")
            _run_esptool(port, extracted, baud)
            return

        suffix = ".zip" if zip_entry else ".bin"
        _flash_emit(f"Downloading {'zip' if zip_entry else 'firmware'} from {firmware_url} ...")
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp_path = tmp.name
        tmp_paths.append(tmp_path)
        req = urllib.request.Request(firmware_url, headers={"User-Agent": "rcpCodex/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            with open(tmp_path, "wb") as f:
                f.write(r.read())
        if zip_entry:
            import zipfile
            _flash_emit(f"Extracting {zip_entry} from zip ...")
            with zipfile.ZipFile(tmp_path) as zf:
                data = zf.read(zip_entry)
            import os as _os
            _os.unlink(tmp_path)
            tmp_paths.remove(tmp_path)
            with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp2:
                tmp2.write(data)
                tmp_path = tmp2.name
            tmp_paths.append(tmp_path)
        _flash_emit(f"Ready. Flashing {port} @ {baud} baud, addr={flash_addr}")
        _run_esptool(port, [(flash_addr, tmp_path)], baud)
    except Exception as exc:
        _flash_emit(f"ERROR: {exc}")
    finally:
        import os as _os
        for p in tmp_paths:
            try:
                _os.unlink(p)
            except Exception:
                pass
        _flash_running = False


def _do_flash_from_file(port: str, file_data: bytes, flash_addr: str, baud: int) -> None:
    global _flash_running
    with _flash_lock:
        _flash_lines.clear()
        _flash_running = True
    tmp_path = None
    try:
        _flash_emit("Writing uploaded firmware to temp file...")
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp:
            tmp.write(file_data)
            tmp_path = tmp.name
        _flash_emit(f"Flashing {port} @ {baud} baud, addr={flash_addr}")
        _run_esptool(port, [(flash_addr, tmp_path)], baud)
    except Exception as exc:
        _flash_emit(f"ERROR: {exc}")
    finally:
        if tmp_path:
            try:
                import os as _os
                _os.unlink(tmp_path)
            except Exception:
                pass
        _flash_running = False


def _mt_platform_label(filename: str) -> str:
    """firmware-esp32s3-2.7.x.zip → 'ESP32-S3'"""
    n = filename.replace(".zip", "")
    parts = n.split("-")
    mapping = {
        "esp32": "ESP32", "esp32s3": "ESP32-S3", "esp32c3": "ESP32-C3",
        "esp32c6": "ESP32-C6", "nrf52840": "nRF52840",
        "rp2040": "RP2040", "rp2350": "RP2350", "stm32": "STM32",
    }
    if len(parts) >= 2:
        return mapping.get(parts[1], parts[1].upper())
    return filename


def _mc_parse_asset(filename: str) -> dict | None:
    """Parse 'Heltec_v3_companion_radio_usb-v1.15.0-dee3e26[-merged].bin'.
    Returns None for .uf2 files, source archives, or unrecognised names."""
    import re as _re
    if not filename.endswith(".bin"):
        return None
    name = filename[:-4]
    merged = name.endswith("-merged")
    if merged:
        name = name[:-7]
    name = _re.sub(r"-v\d+\.\d+\.\d+-[0-9a-f]+$", "", name)
    name = _re.sub(r"-nightly-\d+-[0-9a-f]+$", "", name)
    SUBTYPES = ("companion_radio_usb", "companion_radio_ble", "room_server", "repeater")
    fw_subtype = None
    for st in SUBTYPES:
        if name.endswith("_" + st):
            fw_subtype = st
            name = name[:-(len(st) + 1)]
            break
    if fw_subtype is None:
        return None
    LABELS = {
        "companion_radio_usb": "Companion USB",
        "companion_radio_ble": "Companion BT",
        "room_server":         "Room Server",
        "repeater":            "Repeater",
    }
    label = f"{name.replace('_', ' ')} · {LABELS[fw_subtype]}"
    if merged:
        label += "  [full flash]"
    return {"board": name, "fw_subtype": fw_subtype, "display_name": label, "merged": merged}


def _mc_device_label(filename: str) -> str:
    return (_mc_parse_asset(filename) or {}).get("display_name", filename)


_ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


@app.get("/admin/radio_ports")
def get_radio_ports():
    ports = {"meshcore": "", "meshtastic": "", "meshcore_type": 1}
    try:
        with open(_ENV_PATH) as f:
            for line in f:
                line = line.strip()
                if line.startswith("RCP_MC_PORT="):
                    ports["meshcore"] = line.split("=", 1)[1].strip()
                elif line.startswith("RCP_MESH_PORT="):
                    ports["meshtastic"] = line.split("=", 1)[1].strip()
                elif line.startswith("RCP_MC_TYPE="):
                    try:
                        ports["meshcore_type"] = int(line.split("=", 1)[1].strip())
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    return {"ok": True, "ports": ports, "available_ports": _detected_ports}


@app.post("/admin/radio_ports")
def set_radio_ports(payload: dict = Body(...)):
    # Only update fields explicitly provided — None means "don't touch"
    mc      = payload.get("meshcore")
    mesh    = payload.get("meshtastic")
    mc_type = payload.get("meshcore_type")
    if mc      is not None: mc      = str(mc).strip()
    if mesh    is not None: mesh    = str(mesh).strip()
    if mc_type is not None:
        try: mc_type = int(mc_type)
        except (ValueError, TypeError): mc_type = None

    lines = []
    try:
        with open(_ENV_PATH) as f:
            lines = f.readlines()
    except FileNotFoundError:
        pass
    out = []
    mc_done = mesh_done = mc_type_done = False
    for line in lines:
        if line.startswith("RCP_MC_PORT=") and mc is not None:
            out.append(f"RCP_MC_PORT={mc}\n"); mc_done = True
        elif line.startswith("RCP_MESH_PORT=") and mesh is not None:
            out.append(f"RCP_MESH_PORT={mesh}\n"); mesh_done = True
        elif line.startswith("RCP_MC_TYPE=") and mc_type is not None:
            out.append(f"RCP_MC_TYPE={mc_type}\n"); mc_type_done = True
        else:
            out.append(line)
    if not mc_done      and mc      is not None: out.append(f"RCP_MC_PORT={mc}\n")
    if not mesh_done    and mesh    is not None: out.append(f"RCP_MESH_PORT={mesh}\n")
    if not mc_type_done and mc_type is not None: out.append(f"RCP_MC_TYPE={mc_type}\n")
    with open(_ENV_PATH, "w") as f:
        f.writelines(out)
    return {"ok": True}


# ── Detected serial ports (reported by agents) ────────────────────────────────

_detected_ports: list = []  # [{port, desc}, ...] — last report from any agent

@app.post("/admin/agent/ports_report")
def agent_ports_report(payload: dict = Body(...)):
    global _detected_ports
    _detected_ports = payload.get("ports", [])
    return {"ok": True}

# ── Radio Config (Meshtastic / Meshcore) ──────────────────────────────────────

@app.post("/admin/radio_config/report")
def radio_config_report(payload: dict = Body(...)):
    """Agent reports current device config; stored as cache for the UI."""
    fabric = (payload.get("fabric") or "meshtastic").strip()
    config = payload.get("config") or {}
    ts = int(time.time())
    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute(
                "INSERT INTO radio_config(fabric, config_json, updated_ts) VALUES(?,?,?) "
                "ON CONFLICT(fabric) DO UPDATE SET config_json=excluded.config_json, updated_ts=excluded.updated_ts",
                (fabric, json.dumps(config), ts),
            )
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)
    return {"ok": True}


@app.get("/admin/radio_config/{fabric}")
def get_radio_config(fabric: str):
    """UI reads cached radio config for a given fabric."""
    row = keyring_store.db.execute(
        "SELECT config_json, updated_ts FROM radio_config WHERE fabric=?", (fabric,)
    ).fetchone()
    if not row:
        return {"ok": True, "config": None, "updated_ts": 0}
    return {"ok": True, "config": json.loads(row[0]), "updated_ts": row[1]}


@app.post("/admin/radio_config/{fabric}/pending")
def queue_radio_config(fabric: str, payload: dict = Body(...)):
    """UI submits a config update; agent picks it up on next poll."""
    ts = int(time.time())
    try:
        with DB_WRITE_LOCK():
            keyring_store.db.execute(
                "INSERT INTO radio_config_pending(fabric, config_json, queued_ts) VALUES(?,?,?) "
                "ON CONFLICT(fabric) DO UPDATE SET config_json=excluded.config_json, queued_ts=excluded.queued_ts",
                (fabric, json.dumps(payload), ts),
            )
            keyring_store.db.commit()
    except sqlite3.OperationalError as e:
        return JSONResponse({"ok": False, "error": f"sqlite_operational_error: {e}"}, status_code=503)
    return {"ok": True, "queued_ts": ts}


@app.get("/admin/radio_config/{fabric}/pending")
def get_pending_radio_config(fabric: str):
    """Agent polls for a pending config write request."""
    row = keyring_store.db.execute(
        "SELECT config_json, queued_ts FROM radio_config_pending WHERE fabric=?", (fabric,)
    ).fetchone()
    if not row:
        return {"ok": True, "pending": False}
    return {"ok": True, "pending": True, "config": json.loads(row[0]), "queued_ts": row[1]}


@app.delete("/admin/radio_config/{fabric}/pending")
def clear_pending_radio_config(fabric: str):
    """Agent clears pending after applying."""
    keyring_store.db.execute("DELETE FROM radio_config_pending WHERE fabric=?", (fabric,))
    keyring_store.db.commit()
    return {"ok": True}


@app.get("/flash/ports")
def flash_ports():
    # Build resolved_path → by_id_symlink map; track duplicates (CP2102 with no serial#)
    by_id_map: dict[str, str] = {}
    by_id_counts: dict[str, int] = {}
    try:
        import glob as _glob
        for link in sorted(_glob.glob("/dev/serial/by-id/*")):
            resolved = os.path.realpath(link)
            by_id_map[resolved] = link
            by_id_counts[link] = by_id_counts.get(link, 0) + 1
    except Exception:
        pass

    _SKIP = ("/dev/ttyAMA", "/dev/ttyS")
    ports = []
    try:
        from serial.tools import list_ports
        for p in list_ports.comports():
            if any(p.device.startswith(s) for s in _SKIP):
                continue
            by_id = by_id_map.get(p.device)
            if by_id and by_id_counts.get(by_id, 0) > 1:
                by_id = None  # shared ID — not usable as stable path
            ports.append({
                "port":         by_id or p.device,
                "resolved":     p.device,
                "desc":         p.description,
                "by_id":        by_id,
                "duplicate_id": by_id is None and p.device in by_id_map,
            })
    except Exception:
        pass

    for resolved, link in by_id_map.items():
        if any(resolved.startswith(s) for s in _SKIP):
            continue
        if not any(p["resolved"] == resolved for p in ports):
            ports.append({
                "port": link, "resolved": resolved,
                "desc": os.path.basename(link), "by_id": link, "duplicate_id": False,
            })

    return {"ok": True, "ports": ports}


@app.get("/flash/{target}/releases")
def flash_releases(target: str):
    repos = {
        "meshtastic": "meshtastic/firmware",
        "meshcore": "meshcore-dev/MeshCore",
    }
    repo = repos.get(target)
    if not repo:
        return JSONResponse({"ok": False, "error": "unknown target"}, status_code=400)
    url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "rcpCodex/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            releases = json.loads(r.read())
        out = []
        for rel in releases:
            prerelease = rel.get("prerelease", True)
            if target == "meshtastic":
                ver = rel["tag_name"].lstrip("v")
                manifest_url = (
                    f"https://github.com/meshtastic/firmware/releases/download/"
                    f"{rel['tag_name']}/firmware-{ver}.json"
                )
                # Include zip assets for info, but boards come from manifest
                assets = [
                    {
                        "name": a["name"],
                        "display_name": _mt_platform_label(a["name"]),
                        "url": a["browser_download_url"],
                    }
                    for a in rel.get("assets", [])
                    if a["name"].endswith(".zip")
                    and "firmware" in a["name"]
                    and "debug" not in a["name"]
                    and not a["name"].endswith("-src.zip")
                ]
                out.append({
                    "tag": rel["tag_name"],
                    "name": rel.get("name", ""),
                    "prerelease": prerelease,
                    "manifest_url": manifest_url,
                    "assets": assets,
                })
            else:
                tag_name = rel["tag_name"]
                if tag_name.startswith("companion-"):
                    fw_type = "companion"
                elif tag_name.startswith("repeater-"):
                    fw_type = "repeater"
                elif tag_name.startswith("room-server-"):
                    fw_type = "room_server"
                else:
                    continue  # skip unrelated tags
                assets = []
                for a in rel.get("assets", []):
                    parsed = _mc_parse_asset(a["name"])
                    if parsed is None:
                        continue
                    assets.append({
                        "name": a["name"],
                        "display_name": parsed["display_name"],
                        "url": a["browser_download_url"],
                        "board": parsed["board"],
                        "fw_subtype": parsed["fw_subtype"],
                        "merged": parsed["merged"],
                    })
                out.append({
                    "tag": tag_name,
                    "name": rel.get("name", ""),
                    "prerelease": prerelease,
                    "fw_type": fw_type,
                    "assets": assets,
                })
        return {"ok": True, "releases": out}
    except Exception as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=502)


@app.get("/flash/meshtastic/{tag}/boards")
def flash_mt_boards(tag: str):
    version = tag.lstrip("v")
    BASE = f"https://github.com/meshtastic/firmware/releases/download/{tag}"
    ESP32_PLATFORMS = {"esp32", "esp32s3", "esp32c3", "esp32c6"}
    PLATFORM_LABELS = {
        "esp32": "ESP32", "esp32s3": "ESP32-S3",
        "esp32c3": "ESP32-C3", "esp32c6": "ESP32-C6",
    }

    def _fetch_manifest(t: str, v: str):
        url = (
            f"https://github.com/meshtastic/firmware/releases/download/"
            f"{t}/firmware-{v}.json"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "rcpCodex/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())

    # Stable releases don't ship a manifest; fall back to the most-recent pre-release manifest
    manifest = None
    try:
        manifest = _fetch_manifest(tag, version)
    except Exception:
        pass

    if manifest is None:
        try:
            api_url = "https://api.github.com/repos/meshtastic/firmware/releases?per_page=10"
            req = urllib.request.Request(api_url, headers={"User-Agent": "rcpCodex/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                releases = json.loads(r.read())
            for rel in releases:
                if not rel.get("prerelease"):
                    continue
                try:
                    rv = rel["tag_name"].lstrip("v")
                    manifest = _fetch_manifest(rel["tag_name"], rv)
                    break
                except Exception:
                    continue
        except Exception as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=502)

    if manifest is None:
        return JSONResponse({"ok": False, "error": "Could not fetch board manifest"}, status_code=502)

    BLEOTA_ENTRY = {
        "esp32s3": "bleota-s3.bin",
        "esp32":   "bleota.bin",
        "esp32c3": "bleota-c3.bin",
        "esp32c6": "bleota-c6.bin",
    }

    boards = []
    for t in manifest.get("targets", []):
        board = t["board"]
        platform = t.get("platform", "")
        if platform not in ESP32_PLATFORMS:
            continue
        plabel = PLATFORM_LABELS.get(platform, platform.upper())
        display = board.replace("-", " ").title() + f"  [{plabel}]"
        zip_url = f"{BASE}/firmware-{platform}-{version}.zip"
        zip_entry = f"firmware-{board}-{version}.bin"
        bleota = BLEOTA_ENTRY.get(platform)
        factory_parts = [
            {"zip_entry": f"firmware-{board}-{version}.bin", "addr": "0x0"},
        ]
        if bleota:
            factory_parts.append({"zip_entry": bleota, "addr": "0x340000"})
        factory_parts.append({"zip_entry": f"littlefs-{board}-{version}.bin", "addr": "0x670000"})
        boards.append({
            "board": board,
            "platform": platform,
            "platform_label": plabel,
            "display_name": display,
            "url": zip_url,
            "zip_entry": zip_entry,
            "factory_parts": factory_parts,
            "flash_addr": "0x10000",
        })
    boards.sort(key=lambda b: b["board"])
    return {"ok": True, "boards": boards, "version": version}


@app.post("/flash/start")
async def flash_start(payload: FlashStartIn, bg: BackgroundTasks):
    if _flash_running:
        return JSONResponse({"ok": False, "error": "flash already running"}, status_code=409)
    bg.add_task(_do_flash, payload.port, payload.firmware_url, payload.flash_addr, payload.baud,
                payload.zip_entry, payload.full_erase, payload.factory_parts)
    return {"ok": True}


@app.post("/flash/upload")
async def flash_upload(
    bg: BackgroundTasks,
    port: str = Form(...),
    flash_addr: str = Form("0x0"),
    baud: int = Form(460800),
    file: UploadFile = File(...),
):
    if _flash_running:
        return JSONResponse({"ok": False, "error": "flash already running"}, status_code=409)
    data = await file.read()
    bg.add_task(_do_flash_from_file, port, data, flash_addr, baud)
    return {"ok": True}


@app.get("/flash/output")
def flash_output(since: int = Query(0)):
    lines = _flash_lines[since:]
    return {"ok": True, "lines": lines, "total": len(_flash_lines), "running": _flash_running}


@app.get("/flash/status")
def flash_status():
    return {"ok": True, "running": _flash_running, "lines": len(_flash_lines)}


# ---------------------------------------------------------------------------
# Operator identity
# ---------------------------------------------------------------------------

@app.get("/operator/identity")
def get_operator_identity():
    kid = operator_identity.get_operator_kid()
    pub = operator_identity.get_operator_pub_bytes()
    if kid is None or pub is None:
        return JSONResponse({"ok": False, "error": "not_initialised"}, status_code=503)
    kam_row = keyring_store.get_kam_row(kid)
    label = kam_row.get("label") if kam_row else None
    return {
        "ok": True,
        "kid": kid.hex(),
        "pk_hex": pub.hex(),
        "label": label,
        "it": 2,  # OPERATOR
    }


# ---------------------------------------------------------------------------
# TAM issuance
# ---------------------------------------------------------------------------

class TamIssueIn(BaseModel):
    sub_hex: str
    claim_type: int = 0          # 0=VOUCH, 5=WARN, 4=REVOKE
    confidence: int = 75         # 0-100
    note: str = ""               # max 80 chars
    scope: int = 0               # 0=LOCAL, 1=CLUSTER, 2=REGIONAL
    expiry_hours: int = 720      # default 30 days


@app.post("/tam/issue")
def tam_issue(payload: TamIssueIn):
    priv = operator_identity.get_operator_priv()
    if priv is None:
        return JSONResponse({"ok": False, "error": "operator_not_ready"}, status_code=503)

    try:
        sub = bytes.fromhex(payload.sub_hex)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_sub_hex"}, status_code=400)

    if payload.claim_type not in (0, 4, 5):
        return JSONResponse({"ok": False, "error": "invalid_claim_type (use 0=VOUCH,4=REVOKE,5=WARN)"}, status_code=400)

    confidence = max(0, min(100, int(payload.confidence)))
    note = payload.note[:80] if payload.note else None
    expires_in_sec = max(3600, int(payload.expiry_hours) * 3600)
    scope = max(0, min(4, int(payload.scope)))

    tam = sign_tam(
        priv,
        scope=scope,
        claim_type=payload.claim_type,
        subject_id=sub,
        confidence=confidence,
        expires_in_sec=expires_in_sec,
        note=note or None,
    )
    tam_store.put(tam)

    # Auto-push to relay if configured and scope > LOCAL
    relay_url = _fed_config.get("relay_url", "")
    if relay_url and scope > 0:
        try:
            blob = tam.encode()
            hdrs = {"Content-Type": "application/cbor"}
            if _fed_config.get("api_key"):
                hdrs["X-RCP-Key"] = _fed_config["api_key"]
            r = _requests.post(relay_url.rstrip("/") + "/relay/tams",
                               data=blob, headers=hdrs, timeout=5)
            if r.status_code != 200:
                log.warning("TAM relay push %s failed: %d %s", tam.id.hex()[:16], r.status_code, r.text[:80])
        except Exception as exc:
            log.warning("TAM relay push %s exception: %r", tam.id.hex()[:16], exc)

    return {"ok": True, "tam_id": tam.id.hex()}


# ---------------------------------------------------------------------------
# Federation relay — this panel acts as a relay for others
# ---------------------------------------------------------------------------

@app.post("/relay/tams")
async def relay_tams_receive(request: Request):
    """Accept a raw CBOR TAM blob, validate sig, store if valid."""
    body = await request.body()
    try:
        tam = TAM.decode(body)
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"decode_failed: {e}"}, status_code=400)

    # Verify signature: look up signer's pubkey from keyring
    pub_key = keyring_store.resolve_pubkey(tam.sid)
    if pub_key is not None:
        if not verify_tam(tam, pub_key):
            return JSONResponse({"ok": False, "error": "bad_signature"}, status_code=400)
    # If signer unknown, accept tentatively (no pubkey to verify against)

    nowi = int(time.time())
    if tam.exp < nowi:
        return JSONResponse({"ok": False, "error": "expired"}, status_code=400)

    tam_store.put(tam)
    return {"ok": True, "tam_id": tam.id.hex()}


@app.get("/relay/tams")
def relay_tams_serve(since: int = 0, sub: str = "", limit: int = 200):
    """Serve TAM blobs for federation pull. Returns base64-encoded blobs."""
    limit = max(1, min(int(limit), 1000))
    nowi = int(time.time())

    if sub:
        try:
            sub_bytes = bytes.fromhex(sub)
        except Exception:
            return JSONResponse({"ok": False, "error": "bad_sub_hex"}, status_code=400)
        rows = tam_store.db.execute(
            "SELECT id, blob, ts FROM tam WHERE sub=? AND exp >= ? AND ts >= ? ORDER BY ts DESC LIMIT ?",
            (sub_bytes, nowi, int(since), limit),
        ).fetchall()
    else:
        rows = tam_store.db.execute(
            "SELECT id, blob, ts FROM tam WHERE exp >= ? AND ts >= ? ORDER BY ts DESC LIMIT ?",
            (nowi, int(since), limit),
        ).fetchall()

    items = [{"id": r[0].hex(), "blob_b64": base64.b64encode(r[1]).decode(), "ts": int(r[2])} for r in rows]
    return {"ok": True, "now": nowi, "items": items}


# ---------------------------------------------------------------------------
# Federation client — this panel syncs with a remote relay
# ---------------------------------------------------------------------------

class FedConfigIn(BaseModel):
    relay_url: str = ""
    api_key: str = ""
    auto_sync_minutes: int = 30


@app.get("/federation/config")
def federation_config_get():
    return {"ok": True, "config": dict(_fed_config)}


@app.put("/federation/config")
def federation_config_put(payload: FedConfigIn):
    _fed_config["relay_url"]         = payload.relay_url.strip()
    _fed_config["api_key"]           = payload.api_key.strip()
    _fed_config["auto_sync_minutes"] = max(1, int(payload.auto_sync_minutes))
    now = int(time.time())
    with DB_WRITE_LOCK():
        for key, val in [
            ("relay_url",         _fed_config["relay_url"]),
            ("api_key",           _fed_config["api_key"]),
            ("auto_sync_minutes", str(_fed_config["auto_sync_minutes"])),
        ]:
            keyring_store.db.execute(
                "INSERT INTO fed_config(key,value,updated_ts) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_ts=excluded.updated_ts",
                (key, val, now),
            )
        keyring_store.db.commit()
    return {"ok": True, "config": dict(_fed_config)}


def _sync_from_relay(relay_url: str, since: int = 0) -> tuple[int, str]:
    """Pull TAMs from relay. Returns (count_stored, error_msg)."""
    try:
        hdrs = {}
        if _fed_config.get("api_key"):
            hdrs["X-RCP-Key"] = _fed_config["api_key"]

        # Refresh tier info opportunistically on each sync
        try:
            me = _requests.get(relay_url.rstrip("/") + "/relay/me", headers=hdrs, timeout=5)
            if me.status_code == 200:
                _fed_status["tier"] = me.json().get("tier", "")
        except Exception:
            pass

        resp = _requests.get(
            relay_url.rstrip("/") + "/relay/tams",
            params={"since": since, "limit": 500},
            headers=hdrs,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return 0, str(e)

    # Pull KAMs first so TAM signatures can be verified
    try:
        kr = _requests.get(
            relay_url.rstrip("/") + "/relay/kams",
            headers=hdrs, timeout=10,
        )
        if kr.status_code == 200:
            for kitem in kr.json().get("items", []):
                try:
                    kblob = base64.b64decode(kitem["blob_b64"])
                    ok, _reason, _kid = keyring_store.ingest_kam_bytes(kblob)
                except Exception:
                    pass
    except Exception:
        pass

    stored = 0
    for item in data.get("items", []):
        try:
            blob = base64.b64decode(item["blob_b64"])
            tam = TAM.decode(blob)
            nowi = int(time.time())
            if tam.exp < nowi:
                continue
            pub_key = keyring_store.resolve_pubkey(tam.sid)
            if pub_key is not None and not verify_tam(tam, pub_key):
                continue  # bad sig — drop silently
            tam_store.put(tam)
            stored += 1
        except Exception:
            continue

    return stored, ""


@app.post("/federation/sync")
def federation_sync():
    relay_url = _fed_config.get("relay_url", "")
    if not relay_url:
        return JSONResponse({"ok": False, "error": "no_relay_configured"}, status_code=400)
    since = _fed_status.get("last_sync_ts", 0)
    count, err = _sync_from_relay(relay_url, since)
    nowi = int(time.time())
    _fed_status["last_sync_ts"] = nowi
    _fed_status["last_error"] = err
    _fed_status["ok"] = not bool(err)
    # Notify connected dashboards so they auto-refresh trust data
    try:
        event_queue.put_nowait({"type": "federation_sync", "stored": count, "ts": nowi})
    except Exception:
        pass
    return {"ok": True, "stored": count, "error": err, "now": nowi}


@app.post("/federation/push/{tam_id}")
def federation_push(tam_id: str):
    relay_url = _fed_config.get("relay_url", "")
    if not relay_url:
        return JSONResponse({"ok": False, "error": "no_relay_configured"}, status_code=400)
    try:
        msg_id = bytes.fromhex(tam_id)
    except Exception:
        return JSONResponse({"ok": False, "error": "bad_tam_id"}, status_code=400)
    blob = tam_store.get_blob(msg_id)
    if blob is None:
        return JSONResponse({"ok": False, "error": "tam_not_found"}, status_code=404)
    try:
        hdrs = {"Content-Type": "application/cbor"}
        if _fed_config.get("api_key"):
            hdrs["X-RCP-Key"] = _fed_config["api_key"]
        resp = _requests.post(relay_url.rstrip("/") + "/relay/tams",
                              data=blob, headers=hdrs, timeout=10)
        resp.raise_for_status()
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=502)
    return {"ok": True}


@app.get("/federation/status")
def federation_status():
    nowi = int(time.time())
    return {
        "ok": True,
        "relay_url": _fed_config.get("relay_url", ""),
        "auto_sync_minutes": _fed_config.get("auto_sync_minutes", 30),
        "last_sync_ts": _fed_status.get("last_sync_ts", 0),
        "last_error": _fed_status.get("last_error", ""),
        "healthy": _fed_status.get("ok", True),
        "tier": _fed_status.get("tier", ""),
        "now": nowi,
    }


async def _federation_sync_loop():
    while True:
        minutes = _fed_config.get("auto_sync_minutes", 30)
        await asyncio.sleep(minutes * 60)
        relay_url = _fed_config.get("relay_url", "")
        if relay_url:
            since = _fed_status.get("last_sync_ts", 0)
            count, err = await asyncio.to_thread(_sync_from_relay, relay_url, since)
            nowi = int(time.time())
            _fed_status["last_sync_ts"] = nowi
            _fed_status["last_error"] = err
            _fed_status["ok"] = not bool(err)
            try:
                event_queue.put_nowait({"type": "federation_sync", "stored": count, "ts": nowi})
            except Exception:
                pass


def _push_sightings(relay_url: str, api_key: str) -> None:
    """Batch-push recently-seen nodes to the relay sightings endpoint, including GPS coords."""
    since = int(time.time()) - 310
    try:
        rows = keyring_store.db.execute(
            """SELECT node_id, transport, hop_count, last_seen_ts
               FROM rcp_transport_last
               WHERE last_seen_ts >= ? AND status = 'up'""",
            (since,),
        ).fetchall()
    except Exception:
        return

    if not rows:
        return

    # Build rcp_id → (lat, lon) lookup from rcp_mesh_node for GPS-equipped nodes
    latlon: dict = {}
    try:
        gps_rows = keyring_store.db.execute(
            "SELECT fabric, node_id, node_num, lat, lon FROM rcp_mesh_node "
            "WHERE lat IS NOT NULL AND lon IS NOT NULL AND lat != 0.0 AND lon != 0.0"
        ).fetchall()
        for fabric, node_id, node_num, lat, lon in gps_rows:
            try:
                if fabric == "meshcore":
                    src = f"mc:{node_id or int(node_num)}"
                elif fabric == "lxmf":
                    src = f"lxmf:{node_id or int(node_num)}"
                else:
                    src = f"mt:{int(node_num)}"
                rcp_id = hashlib.sha256(src.encode()).hexdigest()
                latlon[rcp_id] = (lat, lon)
            except Exception:
                pass
    except Exception:
        pass

    sightings = []
    for r in rows:
        if not r[0] or not r[3]:
            continue
        node_hex = r[0].hex() if isinstance(r[0], (bytes, bytearray)) else r[0]
        coords   = latlon.get(node_hex)
        sightings.append({
            "node_id":      node_hex,
            "fabric":       r[1] or "unknown",
            "last_seen_ts": r[3],
            "hop_count":    r[2],
            "lat":          coords[0] if coords else None,
            "lon":          coords[1] if coords else None,
        })

    if not sightings:
        return

    hdrs = {"Content-Type": "application/json", "X-RCP-Key": api_key}
    try:
        _requests.post(
            relay_url.rstrip("/") + "/relay/sightings",
            json=sightings,
            headers=hdrs,
            timeout=10,
        )
    except Exception:
        pass


async def _sighting_push_loop():
    """Every 5 minutes push recently-active node sightings to the relay."""
    while True:
        await asyncio.sleep(300)
        relay_url = _fed_config.get("relay_url", "")
        api_key   = _fed_config.get("api_key", "")
        if relay_url and api_key:
            await asyncio.to_thread(_push_sightings, relay_url, api_key)


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def index():
    if HOSTED_SLUG:
        return UI_HTML.replace('id="panel-flash"', 'id="panel-flash" data-hosted="1"', 1)
    return UI_HTML
