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

RCP_API              = os.environ.get("RCP_API", "http://127.0.0.1:8788").rstrip("/")
RCP_AGENT_KEY        = os.environ.get("RCP_AGENT_KEY", "")
# Self-hosted local panel key (RCP_AGENT_KEY takes precedence when both are set)
_LOCAL_API_KEY       = os.environ.get("RCP_API_KEY", "")
RCP_API_SECONDARY    = os.environ.get("RCP_API_SECONDARY", "").rstrip("/")
RCP_AGENT_KEY_2      = os.environ.get("RCP_AGENT_KEY_SECONDARY", "")
ROOM_ID         = os.environ.get("RCP_MC_ROOM_ID", "ops")
CHANNEL         = int(os.environ.get("RCP_MC_CHAN", "0"))
PORT            = os.environ.get("RCP_MC_PORT", "").strip()
RECONNECT_SEC   = float(os.environ.get("RCP_MC_RECONNECT_SEC", "5"))
BAUD_RATE       = int(os.environ.get("RCP_MC_BAUD", "115200"))
DIR_EVERY       = float(os.environ.get("RCP_MC_DIR_EVERY", "30"))
TEL_EVERY       = float(os.environ.get("RCP_MC_TEL_EVERY", "30"))
HTTP_TIMEOUT    = float(os.environ.get("RCP_HTTP_TIMEOUT", "3"))

# Meshcore contact adv_type values
_ADV_TYPE_NAMES = ["NONE", "CLI", "REP", "ROOM", "SENS"]

# Active room sessions: prefix[:12] → {"contact": dict, "password": str, "last_login": float}
# Populated by poll_tx on login, kept alive by run_agent's main loop.
_room_sessions: dict = {}
ROOM_KEEPALIVE_EVERY = 90.0

_advert_last_stored: dict = {}  # pubkey → last ingest_message POST timestamp
_ADVERT_COOLDOWN = 300          # seconds between advert feed entries per contact


def rcp_id_from_mc(node_id_hex: str) -> str:
    src = f"mc:{node_id_hex}"
    return hashlib.sha256(src.encode()).digest().hex()


def _auth_headers() -> dict:
    key = RCP_AGENT_KEY or _LOCAL_API_KEY
    return {"Authorization": f"Bearer {key}"} if key else {}

def _auth_headers_2() -> dict:
    return {"Authorization": f"Bearer {RCP_AGENT_KEY_2}"} if RCP_AGENT_KEY_2 else {}


def _port_valid_for_os(port: str) -> bool:
    import sys
    if sys.platform == "win32":
        return not port.startswith("/dev/")
    return not port.upper().startswith("COM")


def _port_exists(port: str) -> bool:
    """Check that the port actually appears in the OS port list right now."""
    try:
        import serial.tools.list_ports
        available = {p.device.upper() for p in serial.tools.list_ports.comports()}
        if available:
            return port.upper() in available
        # If list_ports returns nothing (Linux glob fallback), let it through
    except Exception:
        pass
    # On Linux fall back to checking /dev glob
    import glob as _glob
    candidates = (sorted(_glob.glob("/dev/ttyUSB*")) +
                  sorted(_glob.glob("/dev/ttyACM*")) +
                  sorted(_glob.glob("/dev/serial/by-id/*")))
    return port in candidates


def _list_all_serial_ports() -> list:
    import sys
    result = []
    try:
        import serial.tools.list_ports
        for p in serial.tools.list_ports.comports():
            result.append({"port": p.device, "desc": p.description or p.device})
        return result
    except Exception:
        pass
    if sys.platform != "win32":
        for pat in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/serial/by-id/*"):
            for g in sorted(glob.glob(pat)):
                result.append({"port": g, "desc": g})
    return result


def _report_available_ports() -> None:
    ports = _list_all_serial_ports()
    try:
        requests.post(
            f"{RCP_API}/admin/agent/ports_report",
            json={"ports": ports},
            headers=_auth_headers(),
            timeout=HTTP_TIMEOUT,
        )
    except Exception:
        pass


def _autodetect_port(exclude: str | None = None,
                     bad_ports: set | None = None) -> str | None:
    """Find the first available serial port, skipping claimed or confirmed-bad ports."""
    import sys
    bad = {p.upper() for p in (bad_ports or set())}
    if sys.platform == "win32":
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                if exclude and p.device.upper() == exclude.upper():
                    log.info("skipping %s (in use by meshtastic agent)", p.device)
                    continue
                if p.device.upper() in bad:
                    log.info("skipping %s (confirmed not a Meshcore device)", p.device)
                    continue
                log.info("auto-detected Windows port: %s", p.device)
                return p.device
        except Exception:
            pass
        return None
    candidates = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*"))
    for c in candidates:
        if exclude and c == exclude:
            continue
        if c.upper() in bad:
            continue
        return c
    return None


_mc_device_type: int = 1  # set by pick_port() from API; used in config push to force adv_type


def pick_port(bad_ports: set | None = None) -> str | None:
    global _mc_device_type
    mesh_port = None
    try:
        r = requests.get(f"{RCP_API}/admin/radio_ports", headers=_auth_headers(), timeout=3)
        if r.status_code == 200:
            data = r.json().get("ports", {})
            assigned  = data.get("meshcore",    "").strip()
            mesh_port = data.get("meshtastic",  "").strip() or None
            _mc_device_type = int(data.get("meshcore_type", 1) or 1)
            if assigned:
                if _port_valid_for_os(assigned):
                    if _port_exists(assigned):
                        return assigned
                    # Port is valid for this OS but not currently present — device unplugged or stale save.
                    log.info("API port %r not found in system — clearing and falling to autodetect.", assigned)
                    try:
                        requests.post(f"{RCP_API}/admin/radio_ports",
                                      json={"meshcore": ""},
                                      headers=_auth_headers(), timeout=3)
                    except Exception:
                        pass
                else:
                    # API has a path for a different OS — fall through to env var / autodetect
                    log.info("API port %r not valid on this OS — using env var or autodetect.", assigned)
    except Exception:
        pass
    if PORT and _port_valid_for_os(PORT):
        return PORT
    # No explicit assignment — auto-detect but skip whatever meshtastic is using and any bad ports
    return _autodetect_port(exclude=mesh_port, bad_ports=bad_ports)


def http_post(path: str, payload: dict) -> bool:
    try:
        r = requests.post(f"{RCP_API}{path}", json=payload, headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            log.warning("POST %s -> %d %s", path, r.status_code, r.text[:120])
            ok = False
        else:
            ok = True
    except Exception as exc:
        log.warning("POST %s exception: %r", path, exc)
        ok = False
    if RCP_API_SECONDARY:
        try:
            requests.post(f"{RCP_API_SECONDARY}{path}", json=payload,
                          headers=_auth_headers_2(), timeout=HTTP_TIMEOUT)
        except Exception:
            pass
    return ok


def http_get(path: str) -> dict | None:
    try:
        r = requests.get(f"{RCP_API}{path}", headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None


def http_delete(path: str) -> bool:
    try:
        r = requests.delete(f"{RCP_API}{path}", headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        return r.status_code == 200
    except Exception as exc:
        log.warning("DELETE %s exception: %r", path, exc)
        return False


def register_gateway(self_info: dict, port: str) -> None:
    pub_hex  = self_info.get("public_key", "")
    name     = self_info.get("name", "meshcore")
    adv_type = self_info.get("adv_type") if self_info.get("adv_type") is not None else self_info.get("type", 1)
    type_name = _ADV_TYPE_NAMES[adv_type] if adv_type is not None and adv_type < len(_ADV_TYPE_NAMES) else "UNKNOWN"
    log.info("device type: %s (adv_type=%s)", type_name, adv_type)
    http_post("/admin/meshtastic/gateway", {
        "fabric":    "meshcore",
        "node_num":  0,
        "port":      port,
        "label":     name,
        "meta": {
            "public_key": pub_hex,
            "adv_type":   self_info.get("adv_type") if self_info.get("adv_type") is not None else self_info.get("type"),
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
        # Contact dict uses 'type' field (not 'adv_type') from the wire protocol
        adv_type  = c.get("type") if c.get("type") is not None else c.get("adv_type", 1)
        type_name = _ADV_TYPE_NAMES[adv_type] if adv_type is not None and adv_type < len(_ADV_TYPE_NAMES) else "NONE"

        # Map Meshcore type to RCP role
        role = "ROUTER" if adv_type in (2, 3) else "CLIENT"

        lat = c.get("adv_lat")
        lon = c.get("adv_lon")

        nodes.append({
            "node_num":      int(pub_hex[:8], 16) if len(pub_hex) >= 8 else 0,
            "node_id":       pub_hex,
            "short_name":    (c.get("adv_name") or pub_hex[:8]).strip("\x00"),
            "long_name":     (c.get("adv_name") or "").strip("\x00"),
            "hw_model":      f"meshcore/{type_name}",
            "role":          role,
            "last_heard_ts": c.get("last_advert") or c.get("last_heard_ts") or int(time.time()),
            "hops_away":     c.get("hops_away"),
            "snr":           None,
            "rssi":          None,
            "lat":           lat if lat and lat != 0.0 else None,
            "lon":           lon if lon and lon != 0.0 else None,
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

    _tl = asyncio.get_running_loop()
    await _tl.run_in_executor(None, http_post, f"/admin/node/{rcp_id}/transport", {
        "transport": "meshcore",
        "status":    "up",
        "quality":   None,
        "latency_ms": None,
        "hop_count": None,
        "meta":      meta,
    })


async def poll_tx(mc: MeshCore) -> None:
    _tloop = asyncio.get_running_loop()
    data = await _tloop.run_in_executor(None, http_get, f"/admin/tx/next?fabric=meshcore")
    if not data or not data.get("ok") or not data.get("job"):
        return

    job     = data["job"]
    job_id  = job["job_id"]
    selector = job.get("selector") or ""
    text    = job.get("text") or ""

    # API returns meta as already-parsed dict under key "meta" (not "meta_json")
    meta = job.get("meta") or {}

    success = False
    try:
        if meta.get("login") and selector.startswith("dest:"):
            # Room server login — refresh contacts first so mc.contacts is up-to-date
            dest_key = selector[5:]
            contact  = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if not contact:
                log.info("TX job %d: contact not in mc.contacts (%d contacts), refreshing...",
                         job_id, len(mc.contacts))
                try:
                    await asyncio.wait_for(mc.commands.get_contacts(), timeout=10)
                except Exception:
                    pass
                contact = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if contact:
                _path_len = contact.get("out_path_len", "?")
                _path_hex = contact.get("out_path", "")[:8]
                log.info("TX job %d: sending room login to %s (contact: %s, path_len=%s, path=%s)",
                         job_id, dest_key[:8], contact.get("adv_name", "?"), _path_len, _path_hex)
                # Advertise ourselves so the room server can discover our return path
                try:
                    await asyncio.wait_for(mc.commands.send_advert(flood=True), timeout=8)
                    log.info("TX job %d: pre-login advert sent", job_id)
                except Exception as _adv_e:
                    log.debug("TX job %d: pre-advert: %r (likely still sent)", job_id, _adv_e)
                await asyncio.sleep(0.5)
                login_evt = await asyncio.wait_for(
                    mc.commands.send_login_sync(contact, text, min_timeout=5), timeout=25
                )
                _login_prefix = (login_evt.payload or {}).get("pubkey_prefix", "") if login_evt else ""
                _prefix_match = _login_prefix[:12] == dest_key[:12] if _login_prefix else False
                if login_evt and _prefix_match:
                    log.info("TX job %d: LOGIN_SUCCESS confirmed from %s (prefix matched)", job_id, dest_key[:8])
                elif login_evt and not _prefix_match:
                    log.warning("TX job %d: LOGIN_SUCCESS received but prefix mismatch: got %s expected %s",
                                job_id, _login_prefix[:12], dest_key[:12])
                else:
                    log.warning("TX job %d: room login sent but no LOGIN_SUCCESS — room server may be out of RF range", job_id)
                _room_sessions[dest_key[:12]] = {
                    "contact": contact, "password": text, "last_login": time.time(),
                    "confirmed": bool(login_evt and _prefix_match),
                }
                log.info("room session saved for keepalive: %s (confirmed=%s)", dest_key[:8], bool(login_evt and _prefix_match))
                success = True
            else:
                log.warning("TX job %d: room contact '%s...' not found — mc.contacts has %d entries: %s",
                            job_id, dest_key[:8], len(mc.contacts), list(mc.contacts.keys())[:3])
        elif selector.startswith("dest:"):
            dest_key = selector[5:]
            contact  = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if not contact:
                log.info("TX job %d: contact not in mc.contacts, refreshing...", job_id)
                try:
                    await asyncio.wait_for(mc.commands.get_contacts(), timeout=10)
                except Exception:
                    pass
                contact = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if contact:
                try:
                    await asyncio.wait_for(mc.commands.send_msg_with_retry(contact, text), timeout=30)
                except Exception:
                    await asyncio.wait_for(mc.commands.send_msg(contact, text), timeout=15)
                log.info("TX job %d: msg sent to %s", job_id, dest_key[:8])
                success = True
            else:
                log.warning("TX job %d: contact not found after refresh — mc.contacts has %d entries: %s",
                            job_id, len(mc.contacts), list(mc.contacts.keys())[:3])
        elif selector.startswith("chan:"):
            chan_idx = int(selector.split(":")[-1]) if selector.split(":")[-1].isdigit() else CHANNEL
            await asyncio.wait_for(mc.commands.send_chan_msg(chan_idx, text), timeout=15)
            log.info("TX job %d: chan[%d] sent", job_id, chan_idx)
            success = True
        else:
            await asyncio.wait_for(mc.commands.send_chan_msg(CHANNEL, text), timeout=15)
            log.info("TX job %d: chan[%d] sent (fallback)", job_id, CHANNEL)
            success = True
    except Exception as exc:
        log.warning("TX job %d send error: %r", job_id, exc)

    status = "done" if success else "error"
    await _tloop.run_in_executor(None, http_post, f"/admin/tx/{job_id}/ack", {"status": status})
    log.info("TX job %d %s", job_id, status)


def make_dm_room_name(pub_hex: str, mc: MeshCore) -> str:
    contact = mc.get_contact_by_key_prefix(pub_hex[:12])
    name    = contact.get("adv_name", pub_hex[:8]) if contact else pub_hex[:8]
    return f"dm_mc_{pub_hex[:12]}"


def ingest_dm(mc: MeshCore, payload: dict) -> None:
    try:
        pubkey_prefix = payload.get("pubkey_prefix", "")
        text          = payload.get("text", "")
        ts            = payload.get("sender_timestamp", int(time.time()))
        log.info("incoming DM from prefix=%s: %s", pubkey_prefix[:8] if pubkey_prefix else "?", text[:60])

        contact = mc.get_contact_by_key_prefix(pubkey_prefix)
        full_key = contact.get("public_key", pubkey_prefix) if contact else pubkey_prefix

        room_id = f"dm_mc_{full_key[:12]}"
        body = {
            "fabric":  "meshcore",
            "room_id": room_id,
            "src":     full_key,
            "dst":     "local",
            "text":    text,
            "meta":    {"sender_timestamp": ts, "pubkey_prefix": pubkey_prefix},
        }
        for attempt in range(3):
            if http_post("/admin/ingest_message", body):
                break
            if attempt < 2:
                time.sleep(1)
        log.info("DM from %s: %s", full_key[:12], text[:60])
    except Exception as exc:
        log.warning("ingest_dm exception: %r", exc)


def ingest_chan_msg(payload: dict) -> None:
    try:
        text    = payload.get("text", "")
        chan    = payload.get("channel_idx", CHANNEL)
        src     = payload.get("pubkey_prefix") or payload.get("src", "unknown")
        ts      = payload.get("sender_timestamp", int(time.time()))

        # Always route to the dedicated public channel room so it shows in its own tab.
        room_id = f"chan_mc_{chan}"

        body = {
            "fabric":  "meshcore",
            "room_id": room_id,
            "src":     src,
            "dst":     f"chan:{chan}",
            "text":    text,
            "meta":    {"channel_idx": chan, "sender_timestamp": ts},
        }
        for attempt in range(3):
            if http_post("/admin/ingest_message", body):
                break
            if attempt < 2:
                time.sleep(1)
        log.info("chan[%d] from %s → %s: %s", chan, str(src)[:12], room_id, text[:60])
    except Exception as exc:
        log.warning("ingest_chan_msg exception: %r", exc)


async def _push_mc_radio_config(mc, self_info: dict) -> None:
    """Read Meshcore config and push to rcpCodex API."""
    try:
        config = {
            "identity": {
                "name":           self_info.get("name", ""),
                "public_key":     self_info.get("public_key", ""),
                "lat":            self_info.get("adv_lat"),
                "lon":            self_info.get("adv_lon"),
                "adv_loc_policy": self_info.get("adv_loc_policy", 0),
                # Use manually-assigned device type if SELF_INFO didn't provide one
                "adv_type":       _mc_device_type if _mc_device_type != 1
                                  else (self_info.get("adv_type") if self_info.get("adv_type") is not None
                                        else self_info.get("type", 1)),
            },
            "radio": {
                "freq":         self_info.get("radio_freq"),
                "bw":           self_info.get("radio_bw"),
                "sf":           self_info.get("radio_sf"),
                "cr":           self_info.get("radio_cr"),
                "tx_power":     self_info.get("tx_power"),
                "max_tx_power": self_info.get("max_tx_power"),
            },
            "advanced": {
                "multi_acks":           self_info.get("multi_acks", 0),
                "manual_add_contacts":  self_info.get("manual_add_contacts", False),
                "telemetry_mode_base":  self_info.get("telemetry_mode_base", 0),
                "telemetry_mode_loc":   self_info.get("telemetry_mode_loc", 0),
                "telemetry_mode_env":   self_info.get("telemetry_mode_env", 0),
            },
        }
        try:
            phm = await asyncio.wait_for(mc.commands.get_path_hash_mode(), timeout=5)
            config["advanced"]["path_hash_mode"] = phm
        except Exception:
            pass
        try:
            tun = await asyncio.wait_for(mc.commands.get_tuning(), timeout=5)
            if tun and not tun.type.name == "ERROR" and tun.payload:
                config["advanced"]["rx_delay"] = tun.payload.get("rx_delay", 0)
                config["advanced"]["airtime_factor"] = tun.payload.get("airtime_factor", 0)
        except Exception:
            pass
        try:
            cv = await asyncio.wait_for(mc.commands.get_custom_vars(), timeout=5)
            if cv and hasattr(cv, "payload") and cv.payload:
                config["cli_vars"] = dict(cv.payload)
                log.info("CLI vars received: %s", list(cv.payload.keys()))
                # Detect device type from CLI vars when SELF_INFO was unavailable
                cur_adv_type = config["identity"].get("adv_type", 1)
                if cur_adv_type == 1:
                    cli_keys = set(cv.payload.keys())
                    if "dutycycle" in cli_keys or "loop.detect" in cli_keys:
                        config["identity"]["adv_type"] = 2  # Repeater
                        log.info("detected REPEATER from CLI vars")
                    elif "room.password" in cli_keys or "allow.read.only" in cli_keys:
                        config["identity"]["adv_type"] = 3  # Room Server
                        log.info("detected ROOM SERVER from CLI vars")
        except Exception:
            pass
        r = requests.post(
            f"{RCP_API}/admin/radio_config/report",
            json={"fabric": "meshcore", "config": config},
            headers=_auth_headers(),
            timeout=HTTP_TIMEOUT,
        )
        log.info("meshcore config push HTTP %d", r.status_code)
    except Exception as e:
        log.warning("meshcore config push error: %r", e)


async def _apply_mc_radio_config(mc, config: dict, cur_info: dict) -> None:
    """Apply a pending Meshcore config dict from the UI to the radio."""
    # Repeater and Room Server firmware don't support CLI config write commands
    if _mc_device_type not in (0, 1):
        log.info("config apply skipped — device type %d (repeater/room) does not support write commands", _mc_device_type)
        return

    identity = config.get("identity", {})
    radio    = config.get("radio", {})
    advanced = config.get("advanced", {})

    if "name" in identity and identity["name"]:
        try:
            await asyncio.wait_for(mc.commands.set_name(str(identity["name"])), timeout=10)
            log.info("mc name written: %s", identity["name"])
        except Exception as e:
            log.warning("mc set_name error: %r", e)

    if "lat" in identity and "lon" in identity:
        try:
            await asyncio.wait_for(
                mc.commands.set_coords(float(identity["lat"] or 0), float(identity["lon"] or 0)),
                timeout=10
            )
            log.info("mc coords written")
        except Exception as e:
            log.warning("mc set_coords error: %r", e)

    need_other = any(k in advanced for k in (
        "multi_acks", "manual_add_contacts",
        "telemetry_mode_base", "telemetry_mode_loc", "telemetry_mode_env"
    )) or "adv_loc_policy" in identity
    if need_other:
        try:
            infos = dict(cur_info)
            if "adv_loc_policy" in identity:
                infos["adv_loc_policy"] = int(identity["adv_loc_policy"])
            for k in ("multi_acks", "telemetry_mode_base", "telemetry_mode_loc", "telemetry_mode_env"):
                if k in advanced:
                    infos[k] = int(advanced[k])
            if "manual_add_contacts" in advanced:
                infos["manual_add_contacts"] = bool(advanced["manual_add_contacts"])
            await asyncio.wait_for(mc.commands.set_other_params_from_infos(infos), timeout=10)
            log.info("mc other_params written")
        except Exception as e:
            log.warning("mc set_other_params error: %r", e)

    if any(k in radio for k in ("freq", "bw", "sf", "cr", "repeat")):
        try:
            freq   = float(radio.get("freq")  or cur_info.get("radio_freq", 915.0))
            bw     = float(radio.get("bw")    or cur_info.get("radio_bw", 250.0))
            sf     = int(radio.get("sf")      or cur_info.get("radio_sf", 7))
            cr     = int(radio.get("cr")      or cur_info.get("radio_cr", 5))
            repeat = radio.get("repeat")
            rval   = None if repeat is None else (1 if repeat else 0)
            await asyncio.wait_for(mc.commands.set_radio(freq, bw, sf, cr, rval), timeout=10)
            log.info("mc radio written: %.3fMHz bw=%.1f sf=%d cr=%d repeat=%s", freq, bw, sf, cr, rval)
        except Exception as e:
            log.warning("mc set_radio error: %r", e)

    if "tx_power" in radio and radio.get("tx_power") is not None:
        try:
            await asyncio.wait_for(mc.commands.set_tx_power(int(radio["tx_power"])), timeout=10)
            log.info("mc tx_power written: %d", radio["tx_power"])
        except Exception as e:
            log.warning("mc set_tx_power error: %r", e)

    if "path_hash_mode" in advanced:
        try:
            await asyncio.wait_for(mc.commands.set_path_hash_mode(int(advanced["path_hash_mode"])), timeout=10)
            log.info("mc path_hash_mode written: %d", advanced["path_hash_mode"])
        except Exception as e:
            log.warning("mc set_path_hash_mode error: %r", e)

    # CLI config vars (loop.detect, txdelay, dutycycle, flood.max, etc.)
    cli_vars = config.get("cli_vars", {})
    for key, val in cli_vars.items():
        if val is None:
            continue
        try:
            await asyncio.wait_for(mc.commands.set_custom_var(str(key), str(val)), timeout=5)
            log.info("mc cli_var %s = %s", key, val)
        except Exception as e:
            log.warning("mc set_custom_var %s error: %r", key, e)

    await asyncio.sleep(1)
    try:
        res = await asyncio.wait_for(mc.commands.send_appstart(), timeout=10)
        if res and hasattr(res, "payload") and res.payload:
            await _push_mc_radio_config(mc, res.payload)
    except Exception as e:
        log.warning("mc re-read after apply failed: %r", e)


async def run_agent(port: str) -> None:
    log.info("connecting to %s", port)
    cx = SerialConnection(port, BAUD_RATE)
    mc = MeshCore(cx, only_error=False, default_timeout=10)

    await mc.connect()
    log.info("connected")

    # connect() already calls send_appstart() which triggers SELF_INFO event;
    # the library populates mc.self_info via its internal subscription.
    # Repeater/Room Server firmware can take longer to respond — wait up to 20s.
    self_info = mc.self_info or {}
    if not self_info:
        evt = await mc.wait_for_event(EventType.SELF_INFO, timeout=20)
        self_info = (evt.payload if evt else mc.self_info) or {}

    # If still no SELF_INFO, try sending appstart once more and wait again
    if not self_info:
        log.info("no SELF_INFO yet — retrying appstart on %s (may be repeater/room firmware)...", port)
        try:
            retry_evt = await asyncio.wait_for(mc.commands.send_appstart(), timeout=20)
            if retry_evt and hasattr(retry_evt, "payload") and retry_evt.payload:
                payload = retry_evt.payload
                # Filter out library-level timeout markers — not real device data
                if isinstance(payload, dict) and payload.get("reason") == "no_event_received":
                    payload = {}
                self_info = payload or {}
            if not self_info:
                self_info = mc.self_info or {}
        except Exception:
            self_info = mc.self_info or {}

    # Repeater/Room Server firmware may not send SELF_INFO — that's ok, connection is working.
    # We proceed regardless; device type will be detected from CLI vars in _push_mc_radio_config().
    if not self_info:
        log.info("no SELF_INFO from %s — proceeding as Meshcore device (type TBD from CLI vars)", port)

    if self_info:
        register_gateway(self_info, port)

    # Push initial radio config and report available ports
    try:
        await _push_mc_radio_config(mc, self_info)
    except Exception as e:
        log.warning("initial mc config push error: %r", e)
    _report_available_ports()

    # Receive incoming messages using background wait_for_event() tasks.
    # subscribe() callbacks are never called by meshcore-py for runtime unsolicited events;
    # wait_for_event() is the only pattern confirmed to work (used for SELF_INFO above).
    _loop = asyncio.get_running_loop()

    async def _dm_recv_loop():
        while True:
            try:
                evt = await asyncio.wait_for(
                    mc.wait_for_event(EventType.CONTACT_MSG_RECV), timeout=60.0)
                if evt:
                    log.info("CONTACT_MSG_RECV: prefix=%s",
                             (evt.payload or {}).get("pubkey_prefix", "?")[:8])
                    fut = _loop.run_in_executor(None, ingest_dm, mc, evt.payload or {})
                    fut.add_done_callback(
                        lambda f: log.warning("ingest_dm error: %r", f.exception())
                        if not f.cancelled() and f.exception() else None)
            except asyncio.TimeoutError:
                pass
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.warning("DM recv loop error: %r", e)
                await asyncio.sleep(1)

    async def _chan_recv_loop():
        while True:
            try:
                evt = await asyncio.wait_for(
                    mc.wait_for_event(EventType.CHANNEL_MSG_RECV), timeout=60.0)
                if evt:
                    log.info("CHANNEL_MSG_RECV: chan=%s",
                             (evt.payload or {}).get("channel_idx", "?"))
                    fut = _loop.run_in_executor(None, ingest_chan_msg, evt.payload or {})
                    fut.add_done_callback(
                        lambda f: log.warning("ingest_chan_msg error: %r", f.exception())
                        if not f.cancelled() and f.exception() else None)
            except asyncio.TimeoutError:
                pass
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.warning("Chan recv loop error: %r", e)
                await asyncio.sleep(1)

    _dm_task  = asyncio.create_task(_dm_recv_loop())
    _chan_task = asyncio.create_task(_chan_recv_loop())
    log.info("started DM + channel recv tasks")

    # Debug catch-all: log any subscribe-dispatched event that looks like a message,
    # plus always log MESSAGES_WAITING / NO_MORE_MSGS so we can confirm the pump fires.
    _ALWAYS_LOG_EVENTS = {"MESSAGES_WAITING", "NO_MORE_MSGS", "LOGIN_SUCCESS", "LOGIN_FAILED"}
    def _dbg_evt(name):
        def _h(evt):
            p = getattr(evt, "payload", None) or {}
            if name in _ALWAYS_LOG_EVENTS or \
               (isinstance(p, dict) and ("text" in p or "pubkey_prefix" in p)):
                log.info("DBG_EVENT %s payload=%s", name, str(p)[:120])
        return _h
    for _et in EventType:
        if _et not in (EventType.NEW_CONTACT, EventType.ADVERTISEMENT, EventType.SELF_INFO):
            try:
                mc.subscribe(_et, _dbg_evt(_et.name))
            except Exception:
                pass

    def _ingest_contact_as_advert(c: dict):
        """Store a contact (from NEW_CONTACT or ADVERTISEMENT refresh) in the advert feed and mesh node table."""
        try:
            pubkey  = c.get("public_key", "")
            name    = (c.get("adv_name") or pubkey[:8] or "unknown").strip("\x00")
            adv_type = c.get("type")            # field is 'type' not 'adv_type'
            lat     = c.get("adv_lat")
            lon     = c.get("adv_lon")
            last_advert = c.get("last_advert")  # firmware timestamp (seconds since boot)

            # Advert feed entry: rate-limited to prevent ops spam when a contact
            # re-advertises frequently (e.g. every few seconds through a room server).
            now = time.time()
            if now - _advert_last_stored.get(pubkey, 0) >= _ADVERT_COOLDOWN:
                http_post("/admin/ingest_message", {
                    "fabric": "meshcore",
                    "room_id": ROOM_ID,
                    "src": pubkey,
                    "kind": "advert",
                    "text": name,
                    "meta": {
                        "adv_type": adv_type,
                        "lat": lat,
                        "lon": lon,
                    },
                })
                _advert_last_stored[pubkey] = now

            # Also upsert into the mesh node table so it shows on the map
            node_num = int(pubkey[:8], 16) if len(pubkey) >= 8 else 0
            http_post("/admin/meshtastic/nodes_upsert", {
                "nodes": [{
                    "node_id":    pubkey,
                    "node_num":   node_num,
                    "short_name": name[:4],
                    "long_name":  name,
                    "hw_model":   f"MC-type{adv_type}" if adv_type is not None else "Meshcore",
                    "lat":        lat if lat and lat != 0.0 else None,
                    "lon":        lon if lon and lon != 0.0 else None,
                }],
                "fabric": "meshcore",
            })
        except Exception as exc:
            log.warning("contact advert ingest error: %r", exc)

    # NEW_CONTACT fires when a fresh advert arrives from a node not yet in contacts.
    # Use run_in_executor so the blocking HTTP call doesn't starve the RF receive loop.
    mc.subscribe(EventType.NEW_CONTACT,
                 lambda evt: _loop.run_in_executor(None, _ingest_contact_as_advert, evt.payload or {}))

    # ADVERTISEMENT fires when an already-known contact re-advertises.
    def _on_readvert(evt):
        try:
            pubkey = (evt.payload or {}).get("public_key", "")
            c = mc.contacts.get(pubkey) or {}
            if c:
                _loop.run_in_executor(None, _ingest_contact_as_advert, c)
        except Exception as exc:
            log.debug("readvert ingest error: %r", exc)

    mc.subscribe(EventType.ADVERTISEMENT, _on_readvert)

    # Fetch initial contacts and immediately populate the advert feed
    try:
        await mc.commands.get_contacts()
        log.info("contacts loaded: %d", len(mc.contacts))
        # Seed the MC Chat advert feed with all already-known contacts (non-blocking)
        for c in list(mc.contacts.values()):
            _loop.run_in_executor(None, _ingest_contact_as_advert, c)
    except Exception as exc:
        log.warning("get_contacts error: %r", exc)

    # Start the message pump: library subscribes to MESSAGES_WAITING and
    # calls get_msg() automatically, which causes CONTACT_MSG_RECV /
    # CHANNEL_MSG_RECV to be dispatched so our recv tasks below can catch them.
    try:
        await mc.start_auto_message_fetching()
        log.info("auto message fetching started")
    except Exception as e:
        log.warning("start_auto_message_fetching error: %r", e)

    log.info("starting main loop")

    _room_sessions.clear()  # reset sessions on each agent run (fresh connection)

    dir_last = tel_last = hb_last = port_check_last = 0.0
    cfg_push_last = cfg_poll_last = ports_report_last = 0.0
    contacts_refresh_last = 0.0
    get_msg_last = 0.0
    HEARTBEAT_EVERY = 30.0
    MC_CFG_PUSH_EVERY = 120.0
    MC_CFG_POLL_EVERY = 10.0
    PORTS_EVERY = 30.0
    CONTACTS_REFRESH_EVERY = 60.0
    GET_MSG_EVERY = 20.0

    while True:
        now = time.time()

        if now - dir_last >= DIR_EVERY:
            _loop.run_in_executor(None, push_contacts, mc)
            dir_last = now

        # Periodically refresh mc.contacts from the radio so newly-seen nodes
        # (e.g. a radio that sent us a DM but was not in contacts at startup)
        # become reachable for outbound DMs.
        # Poll get_msg() periodically so buffered messages are fetched even if
        # MESSAGES_WAITING doesn't fire (firmware v1.16+ behavior change).
        if now - get_msg_last >= GET_MSG_EVERY:
            try:
                await asyncio.wait_for(mc.commands.get_msg(), timeout=8)
            except Exception:
                pass
            get_msg_last = now

        if now - contacts_refresh_last >= CONTACTS_REFRESH_EVERY:
            try:
                before = len(mc.contacts)
                await asyncio.wait_for(mc.commands.get_contacts(), timeout=10)
                after = len(mc.contacts)
                if after != before:
                    log.info("contacts refreshed: %d → %d", before, after)
                    _loop.run_in_executor(None, push_contacts, mc)
            except Exception as exc:
                log.warning("contacts refresh error: %r", exc)
            contacts_refresh_last = now

        if now - tel_last >= TEL_EVERY:
            try:
                await poll_telemetry(mc, self_info)
            except Exception as exc:
                log.warning("telemetry error: %r", exc)
            tel_last = now

        if now - hb_last >= HEARTBEAT_EVERY:
            _loop.run_in_executor(None, http_post, "/admin/agent/heartbeat", {"fabric": "meshcore"})
            log.info("heartbeat queued")
            hb_last = now

        if now - ports_report_last >= PORTS_EVERY:
            _loop.run_in_executor(None, _report_available_ports)
            ports_report_last = now

        if now - cfg_push_last >= MC_CFG_PUSH_EVERY:
            try:
                await _push_mc_radio_config(mc, mc.self_info or self_info)
            except Exception as e:
                log.warning("mc cfg push error: %r", e)
            cfg_push_last = now

        if now - cfg_poll_last >= MC_CFG_POLL_EVERY:
            cfg_poll_last = now
            try:
                r = await _loop.run_in_executor(None, http_get, "/admin/radio_config/meshcore/pending")
                if r and r.get("pending"):
                    log.info("applying pending meshcore config...")
                    await _apply_mc_radio_config(mc, r["config"], mc.self_info or self_info)
                    await _loop.run_in_executor(None, http_delete, "/admin/radio_config/meshcore/pending")
            except Exception as e:
                log.warning("mc cfg poll error: %r", e)

            # Check for pending one-shot actions (send_advert, etc.)
            try:
                pa = await _loop.run_in_executor(None, http_get, "/admin/mc/pending")
                if pa and pa.get("actions"):
                    if pa["actions"].get("send_advert"):
                        result = await asyncio.wait_for(mc.commands.send_advert(flood=True), timeout=10)
                        log.info("network advert sent (result: %s)", result)
            except Exception as exc:
                log.warning("mc pending actions error: %r", exc)

        # Reconnect if port assignment changed — check API directly, don't call
        # pick_port() which would run _port_exists() on the held-open port
        if now - port_check_last >= 30.0:
            try:
                _pr = requests.get(f"{RCP_API}/admin/radio_ports",
                                   headers=_auth_headers(), timeout=3)
                if _pr.status_code == 200:
                    _expected = _pr.json().get("ports", {}).get("meshcore", "").strip()
                    if _expected and _expected.upper() != port.upper():
                        log.info("port assignment changed to %s — reconnecting", _expected)
                        _dm_task.cancel()
                        _chan_task.cancel()
                        break
            except Exception:
                pass
            port_check_last = now

        # Room session keepalive — re-login to any active room sessions before they expire.
        # Room server firmware drops idle clients; re-login every ROOM_KEEPALIVE_EVERY seconds.
        # If the session was never confirmed (initial login failed), retry quickly (15s).
        for _prefix, _sess in list(_room_sessions.items()):
            _ka_interval = 15.0 if not _sess.get("confirmed") else ROOM_KEEPALIVE_EVERY
            if now - _sess["last_login"] >= _ka_interval:
                # Refresh contact from mc.contacts to get latest path/routing info
                _ka_contact = mc.get_contact_by_key_prefix(_prefix) or _sess["contact"]
                _sess["contact"] = _ka_contact
                _ka_path = _ka_contact.get("out_path_len", "?")

                # Advertise ourselves first so the room server has our return path.
                # Some room server firmware only responds to logins from discovered nodes.
                # Timeout on send_advert is expected (radio doesn't always ACK in time);
                # the advert is still broadcast over RF even if the library times out.
                try:
                    await asyncio.wait_for(mc.commands.send_advert(flood=True), timeout=8)
                    log.info("room keepalive: pre-login advert sent for %s", _prefix[:8])
                except Exception as _adv_exc:
                    log.debug("room keepalive: pre-advert %s: %r (likely still sent)", _prefix[:8], _adv_exc)
                await asyncio.sleep(0.5)

                async def _do_login(contact, password, timeout=25):
                    try:
                        return await asyncio.wait_for(
                            mc.commands.send_login_sync(contact, password, min_timeout=5),
                            timeout=timeout,
                        )
                    except asyncio.TimeoutError:
                        log.warning("room keepalive: login timed out for %s (path_len=%s)", _prefix[:8], _ka_path)
                        return None
                    except Exception as exc:
                        log.warning("room keepalive: login error for %s: %r", _prefix[:8], exc)
                        return None

                _ka_evt = await _do_login(_ka_contact, _sess["password"])
                _sess["last_login"] = time.time()

                # If primary password failed and it wasn't empty, try empty-string fallback.
                # Some room server firmware builds use "" as the default password.
                if _ka_evt is None and _sess["password"] != "":
                    log.info("room keepalive: trying empty-password fallback for %s", _prefix[:8])
                    _ka_evt = await _do_login(_ka_contact, "", timeout=15)
                    if _ka_evt:
                        log.info("room keepalive: empty password worked for %s — updating session", _prefix[:8])
                        _sess["password"] = ""

                _ka_prefix = (_ka_evt.payload or {}).get("pubkey_prefix", "") if _ka_evt else ""
                _ka_match  = _ka_prefix[:12] == _prefix[:12] if _ka_prefix else False
                if _ka_evt and _ka_match:
                    _sess["confirmed"] = True
                    log.info("room keepalive LOGIN_SUCCESS confirmed: %s (path_len=%s)", _prefix[:8], _ka_path)
                elif _ka_evt and not _ka_match:
                    log.warning("room keepalive LOGIN_SUCCESS prefix mismatch: got %s expected %s (path_len=%s)",
                                _ka_prefix[:12], _prefix[:12], _ka_path)
                else:
                    log.warning("room keepalive: no LOGIN_SUCCESS from %s (path_len=%s, pwd=%r) — "
                                "room server not responding; check password or firmware version",
                                _prefix[:8], _ka_path, _sess["password"])

        # Drain TX queue
        try:
            await poll_tx(mc)
        except Exception as exc:
            log.warning("TX poll error: %r", exc)

        await asyncio.sleep(2)

    # Cancel recv tasks whenever run_agent exits (port change or exception propagation)
    _dm_task.cancel()
    _chan_task.cancel()


async def main() -> None:
    last_ports_report_idle = 0.0
    # Ports confirmed not to be Meshcore devices this session — excluded from autodetect
    _bad_ports: set = set()

    while True:
        port = pick_port(bad_ports=_bad_ports)
        if not port:
            log.warning("no serial port found — retry in %ss", RECONNECT_SEC)
            now_idle = time.time()
            if now_idle - last_ports_report_idle >= 30.0:
                _report_available_ports()
                last_ports_report_idle = now_idle
            await asyncio.sleep(RECONNECT_SEC)
            continue

        # Claim the port in the API so other agents exclude it from autodetect
        try:
            requests.post(f"{RCP_API}/admin/radio_ports",
                          json={"meshcore": port},
                          headers=_auth_headers(), timeout=3)
        except Exception:
            pass

        try:
            result = await run_agent(port)
            if result == "wrong_device":
                log.info("adding %s to bad-port exclusion list for this session", port)
                _bad_ports.add(port.upper())
                continue  # skip the reconnect sleep — try next port immediately
        except PermissionError as exc:
            log.warning("port %s access denied — is another app using it? Clearing saved port.", port)
            try:
                requests.post(f"{RCP_API}/admin/radio_ports",
                              json={"meshcore": ""},
                              headers=_auth_headers(), timeout=3)
            except Exception:
                pass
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
