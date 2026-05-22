#!/usr/bin/env python3
"""
Meshcore USB agent for RCP Control Center.

Connects to a Meshcore radio via serial, pushes contacts/telemetry into RCP,
receives messages and forwards them to rooms, and polls the TX queue to send
outbound messages.

Env vars:
  RCP_API             Backend URL (default http://127.0.0.1:8788)
  RCP_MC_PORT         Serial port, e.g. /dev/ttyUSB1 (auto-detect if unset)
  RCP_MC_ROOM_ID      Default broadcast room (default ops)
  RCP_MC_CHAN         Default channel index for broadcast (default 0)
  RCP_MC_RECONNECT_SEC  Reconnect interval in seconds (default 5)
  RCP_MC_DIR_EVERY    Contact directory push interval in seconds (default 30)
  RCP_MC_TEL_EVERY    Telemetry poll interval in seconds (default 30)
  RCP_HTTP_TIMEOUT    HTTP request timeout (default 10)
"""

import asyncio
import glob
import hashlib
import json
import logging
import os
import time
import traceback

import requests
from meshcore import MeshCore, SerialConnection, EventType

logging.basicConfig(level=logging.INFO, format="[MC] %(message)s")
log = logging.getLogger("mc_agent")

RCP_API         = os.environ.get("RCP_API", "http://127.0.0.1:8788").rstrip("/")
RCP_AGENT_KEY   = os.environ.get("RCP_AGENT_KEY", "")
ROOM_ID         = os.environ.get("RCP_MC_ROOM_ID", "ops")
CHANNEL         = int(os.environ.get("RCP_MC_CHAN", "0"))
PORT            = os.environ.get("RCP_MC_PORT", "").strip()
RECONNECT_SEC   = float(os.environ.get("RCP_MC_RECONNECT_SEC", "5"))
BAUD_RATE       = int(os.environ.get("RCP_MC_BAUD", "115200"))
DIR_EVERY       = float(os.environ.get("RCP_MC_DIR_EVERY", "30"))
TEL_EVERY       = float(os.environ.get("RCP_MC_TEL_EVERY", "30"))
HTTP_TIMEOUT    = float(os.environ.get("RCP_HTTP_TIMEOUT", "10"))

# Meshcore contact adv_type values
_ADV_TYPE_NAMES = ["NONE", "CLI", "REP", "ROOM", "SENS"]


def rcp_id_from_mc(node_id_hex: str) -> str:
    src = f"mc:{node_id_hex}"
    return hashlib.sha256(src.encode()).digest().hex()


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {RCP_AGENT_KEY}"} if RCP_AGENT_KEY else {}


def _port_valid_for_os(port: str) -> bool:
    import sys
    if sys.platform == "win32":
        return not port.startswith("/dev/")
    return not port.upper().startswith("COM")


def _autodetect_port() -> str | None:
    import sys
    if sys.platform == "win32":
        try:
            import serial.tools.list_ports
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if ports:
                log.info("auto-detected Windows port: %s", ports[0])
                return ports[0]
        except Exception:
            pass
        return None
    candidates = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*"))
    return candidates[0] if candidates else None


def pick_port() -> str | None:
    try:
        r = requests.get(f"{RCP_API}/admin/radio_ports", headers=_auth_headers(), timeout=3)
        if r.status_code == 200:
            assigned = r.json().get("ports", {}).get("meshcore", "").strip()
            if assigned:
                if _port_valid_for_os(assigned):
                    return assigned
                log.info("skipping API port %r (wrong OS format)", assigned)
    except Exception:
        pass
    if PORT and _port_valid_for_os(PORT):
        return PORT
    return _autodetect_port()


def http_post(path: str, payload: dict) -> bool:
    try:
        r = requests.post(f"{RCP_API}{path}", json=payload, headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            log.warning("POST %s -> %d %s", path, r.status_code, r.text[:120])
            return False
        return True
    except Exception as exc:
        log.warning("POST %s exception: %r", path, exc)
        return False


def http_get(path: str) -> dict | None:
    try:
        r = requests.get(f"{RCP_API}{path}", headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None


def register_gateway(self_info: dict, port: str) -> None:
    pub_hex = self_info.get("public_key", "")
    name    = self_info.get("name", "meshcore")
    http_post("/admin/meshtastic/gateway", {
        "fabric":    "meshcore",
        "node_num":  0,
        "port":      port,
        "label":     name,
        "meta": {
            "public_key": pub_hex,
            "adv_type":   self_info.get("adv_type"),
            "freq":       self_info.get("radio_freq"),
            "bw":         self_info.get("radio_bw"),
            "sf":         self_info.get("radio_sf"),
            "tx_power":   self_info.get("tx_power"),
        },
    })
    log.info("gateway registered: %s (%s)", name, pub_hex[:12])


def push_contacts(mc: MeshCore) -> None:
    contacts = mc.contacts
    if not contacts:
        log.info("no contacts yet")
        return

    nodes = []
    for pub_hex, c in contacts.items():
        adv_type  = c.get("adv_type", 1)
        type_name = _ADV_TYPE_NAMES[adv_type] if adv_type < len(_ADV_TYPE_NAMES) else "NONE"

        # Map Meshcore adv_type to RCP role:
        # REP (2) = repeater/admin node → ROUTER
        # ROOM (3) = channel room node → ROUTER (infrastructure)
        # CLI (1) / SENS (4) / NONE (0) → CLIENT
        role = "ROUTER" if adv_type in (2, 3) else "CLIENT"

        nodes.append({
            "node_num":      0,
            "node_id":       pub_hex,
            "short_name":    c.get("adv_name", pub_hex[:8]),
            "long_name":     c.get("adv_name", ""),
            "hw_model":      f"meshcore/{type_name}",
            "role":          role,
            "last_heard_ts": c.get("last_heard_ts") or int(time.time()),
            "hops_away":     c.get("hops_away"),
            "snr":           None,
            "rssi":          None,
            "lat":           c.get("adv_lat"),
            "lon":           c.get("adv_lon"),
            "alt":           None,
        })

    http_post("/admin/meshtastic/nodes_upsert", {"fabric": "meshcore", "nodes": nodes})
    log.info("pushed %d contacts", len(nodes))


async def poll_telemetry(mc: MeshCore, self_info: dict) -> None:
    pub_hex = self_info.get("public_key", "")
    if not pub_hex:
        log.warning("poll_telemetry: no public_key in self_info — skipping")
        return
    rcp_id = rcp_id_from_mc(pub_hex)

    bat_evt = None
    try:
        bat_evt = await asyncio.wait_for(mc.commands.get_bat(), timeout=5)
    except Exception:
        pass

    bat_pct = None
    if bat_evt and hasattr(bat_evt, "payload"):
        bat_pct = bat_evt.payload.get("bat_pct") or bat_evt.payload.get("bat")

    meta = {
        "public_key": pub_hex,
        "battery":    bat_pct,
        "freq":       self_info.get("radio_freq"),
        "bw":         self_info.get("radio_bw"),
        "sf":         self_info.get("radio_sf"),
        "radio_cr":   self_info.get("radio_cr"),
        "tx_power":   self_info.get("tx_power"),
        "node_id":    pub_hex,
    }

    http_post(f"/admin/node/{rcp_id}/transport", {
        "transport": "meshcore",
        "status":    "up",
        "quality":   None,
        "latency_ms": None,
        "hop_count": None,
        "meta":      meta,
    })


async def poll_tx(mc: MeshCore) -> None:
    data = http_get(f"/admin/tx/next?fabric=meshcore")
    if not data or not data.get("ok") or not data.get("job"):
        return

    job     = data["job"]
    job_id  = job["job_id"]
    selector = job.get("selector") or ""
    text    = job.get("text") or ""

    success = False
    try:
        if selector.startswith("dest:"):
            # Direct message to a contact identified by key prefix
            dest_key = selector[5:]
            contact  = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if contact:
                await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: mc.commands.messaging.send_msg(contact, text),
                    ),
                    timeout=15,
                )
                success = True
            else:
                log.warning("TX job %d: contact not found for selector %s", job_id, selector)
        else:
            # Broadcast on default channel
            await asyncio.wait_for(
                asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: mc.commands.messaging.send_chan_msg(CHANNEL, text),
                ),
                timeout=15,
            )
            success = True
    except Exception as exc:
        log.warning("TX job %d send error: %r", job_id, exc)

    status = "done" if success else "error"
    http_post(f"/admin/tx/{job_id}/ack", {"status": status})
    log.info("TX job %d %s", job_id, status)


def make_dm_room_name(pub_hex: str, mc: MeshCore) -> str:
    contact = mc.get_contact_by_key_prefix(pub_hex[:12])
    name    = contact.get("adv_name", pub_hex[:8]) if contact else pub_hex[:8]
    return f"dm_mc_{pub_hex[:12]}"


def ingest_dm(mc: MeshCore, payload: dict) -> None:
    pubkey_prefix = payload.get("pubkey_prefix", "")
    text          = payload.get("text", "")
    ts            = payload.get("sender_timestamp", int(time.time()))

    # Resolve full public key from prefix for room naming
    contact = mc.get_contact_by_key_prefix(pubkey_prefix)
    full_key = contact.get("public_key", pubkey_prefix) if contact else pubkey_prefix

    room_id = f"dm_mc_{full_key[:12]}"
    http_post("/admin/ingest_message", {
        "fabric":  "meshcore",
        "room_id": room_id,
        "src":     full_key,
        "dst":     "local",
        "text":    text,
        "meta":    {"sender_timestamp": ts, "pubkey_prefix": pubkey_prefix},
    })
    log.info("DM from %s: %s", full_key[:12], text[:60])


def ingest_chan_msg(payload: dict) -> None:
    text    = payload.get("text", "")
    chan    = payload.get("channel_idx", CHANNEL)
    src     = payload.get("pubkey_prefix") or payload.get("src", "unknown")
    ts      = payload.get("sender_timestamp", int(time.time()))

    http_post("/admin/ingest_message", {
        "fabric":  "meshcore",
        "room_id": ROOM_ID,
        "src":     src,
        "dst":     f"chan:{chan}",
        "text":    text,
        "meta":    {"channel_idx": chan, "sender_timestamp": ts},
    })
    log.info("chan[%d] from %s: %s", chan, str(src)[:12], text[:60])


async def run_agent(port: str) -> None:
    log.info("connecting to %s", port)
    cx = SerialConnection(port, BAUD_RATE)
    mc = MeshCore(cx, only_error=False, default_timeout=10)

    await mc.connect()
    log.info("connected")

    # connect() already calls send_appstart() which triggers SELF_INFO event;
    # the library populates mc.self_info via its internal subscription.
    self_info = mc.self_info or {}
    if not self_info:
        evt = await mc.wait_for_event(EventType.SELF_INFO, timeout=5)
        self_info = (evt.payload if evt else mc.self_info) or {}

    if self_info:
        register_gateway(self_info, port)
    else:
        log.warning("no SELF_INFO received — proceeding without gateway registration")

    # Subscribe to inbound messages
    mc.subscribe(EventType.CONTACT_MSG_RECV, lambda evt: asyncio.ensure_future(ingest_dm(mc, evt.payload)))
    mc.subscribe(EventType.CHANNEL_MSG_RECV, lambda evt: asyncio.ensure_future(ingest_chan_msg(evt.payload)))

    # Fetch initial contacts
    try:
        await mc.commands.get_contacts()
        log.info("contacts loaded: %d", len(mc.contacts))
    except Exception as exc:
        log.warning("get_contacts error: %r", exc)

    log.info("starting main loop")

    dir_last = tel_last = hb_last = port_check_last = 0.0
    HEARTBEAT_EVERY = 30.0

    while True:
        now = time.time()

        if now - dir_last >= DIR_EVERY:
            push_contacts(mc)
            dir_last = now

        if now - tel_last >= TEL_EVERY:
            try:
                await poll_telemetry(mc, self_info)
            except Exception as exc:
                log.warning("telemetry error: %r", exc)
            tel_last = now

        if now - hb_last >= HEARTBEAT_EVERY:
            ok = http_post("/admin/agent/heartbeat", {"fabric": "meshcore"})
            log.info("heartbeat -> %s", "ok" if ok else "FAILED")
            hb_last = now

        # Reconnect if port assignment changed
        if now - port_check_last >= 30.0:
            expected = pick_port()
            if expected and expected != port:
                log.info("port assignment changed to %s — reconnecting", expected)
                break
            port_check_last = now

        # Drain TX queue
        try:
            await poll_tx(mc)
        except Exception as exc:
            log.warning("TX poll error: %r", exc)

        await asyncio.sleep(2)


async def main() -> None:
    while True:
        port = pick_port()
        if not port:
            log.warning("no serial port found — retry in %ss", RECONNECT_SEC)
            await asyncio.sleep(RECONNECT_SEC)
            continue

        try:
            await run_agent(port)
        except Exception as exc:
            log.error("agent error: %s", exc)
            traceback.print_exc()

        log.info("reconnecting in %ss…", RECONNECT_SEC)
        await asyncio.sleep(RECONNECT_SEC)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("stopped (ctrl-c)")
