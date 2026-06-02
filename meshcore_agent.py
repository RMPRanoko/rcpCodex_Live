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


def pick_port(bad_ports: set | None = None) -> str | None:
    mesh_port = None
    try:
        r = requests.get(f"{RCP_API}/admin/radio_ports", headers=_auth_headers(), timeout=3)
        if r.status_code == 200:
            data = r.json().get("ports", {})
            assigned  = data.get("meshcore",    "").strip()
            mesh_port = data.get("meshtastic",  "").strip() or None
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


def http_delete(path: str) -> bool:
    try:
        r = requests.delete(f"{RCP_API}{path}", headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        return r.status_code == 200
    except Exception as exc:
        log.warning("DELETE %s exception: %r", path, exc)
        return False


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

    meta = {}
    try:
        meta = json.loads(job.get("meta_json") or "{}")
    except Exception:
        pass

    success = False
    try:
        if meta.get("login") and selector.startswith("dest:"):
            # Room server login
            dest_key = selector[5:]
            contact  = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if contact:
                await asyncio.wait_for(mc.commands.send_login(contact, text), timeout=15)
                log.info("TX job %d: room login sent to %s", job_id, dest_key[:8])
                success = True
            else:
                log.warning("TX job %d: room contact not found for %s", job_id, dest_key)
        elif selector.startswith("dest:"):
            dest_key = selector[5:]
            contact  = mc.get_contact_by_key_prefix(dest_key) or mc.get_contact_by_key_prefix(dest_key[:6])
            if contact:
                await asyncio.wait_for(mc.commands.send_msg(contact, text), timeout=15)
                success = True
            else:
                log.warning("TX job %d: contact not found for selector %s", job_id, selector)
        else:
            await asyncio.wait_for(mc.commands.send_chan_msg(CHANNEL, text), timeout=15)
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
                "adv_type":       self_info.get("adv_type", 1),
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

    if "tx_power" in radio:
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
    self_info = mc.self_info or {}
    if not self_info:
        evt = await mc.wait_for_event(EventType.SELF_INFO, timeout=5)
        self_info = (evt.payload if evt else mc.self_info) or {}

    if self_info:
        register_gateway(self_info, port)
    else:
        # No SELF_INFO means this is not a Meshcore device (wrong port — e.g. grabbed Meshtastic radio).
        # Clear the saved port and signal main() to exclude this port from future autodetect.
        log.warning("no SELF_INFO received — %s is not a Meshcore device, releasing port", port)
        try:
            requests.post(f"{RCP_API}/admin/radio_ports",
                          json={"meshcore": ""},
                          headers=_auth_headers(), timeout=3)
        except Exception:
            pass
        try:
            await mc.disconnect()
        except Exception:
            pass
        return "wrong_device"  # signal to main() to add port to bad_ports

    # Push initial radio config and report available ports
    try:
        await _push_mc_radio_config(mc, self_info)
    except Exception as e:
        log.warning("initial mc config push error: %r", e)
    _report_available_ports()

    # Subscribe to inbound messages
    mc.subscribe(EventType.CONTACT_MSG_RECV, lambda evt: asyncio.ensure_future(ingest_dm(mc, evt.payload)))
    mc.subscribe(EventType.CHANNEL_MSG_RECV, lambda evt: asyncio.ensure_future(ingest_chan_msg(evt.payload)))

    def _ingest_contact_as_advert(c: dict):
        """Store a contact (from NEW_CONTACT or ADVERTISEMENT refresh) in the advert feed and mesh node table."""
        try:
            pubkey  = c.get("public_key", "")
            name    = (c.get("adv_name") or pubkey[:8] or "unknown").strip("\x00")
            adv_type = c.get("type")            # field is 'type' not 'adv_type'
            lat     = c.get("adv_lat")
            lon     = c.get("adv_lon")
            last_advert = c.get("last_advert")  # firmware timestamp (seconds since boot)

            # Advert feed entry (shown in MC Chat tab)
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

    # NEW_CONTACT fires when a fresh advert arrives from a node not yet in contacts
    mc.subscribe(EventType.NEW_CONTACT, lambda evt: _ingest_contact_as_advert(evt.payload or {}))

    # ADVERTISEMENT fires when an already-known contact re-advertises; payload only has public_key.
    # Refresh the full contact list and re-ingest so the last_seen time updates.
    def _on_readvert(evt):
        try:
            pubkey = (evt.payload or {}).get("public_key", "")
            c = mc.contacts.get(pubkey) or {}
            if c:
                _ingest_contact_as_advert(c)
        except Exception as exc:
            log.debug("readvert ingest error: %r", exc)

    mc.subscribe(EventType.ADVERTISEMENT, _on_readvert)

    # Fetch initial contacts and immediately populate the advert feed
    try:
        await mc.commands.get_contacts()
        log.info("contacts loaded: %d", len(mc.contacts))
        # Seed the MC Chat advert feed with all already-known contacts
        for c in mc.contacts.values():
            try:
                _ingest_contact_as_advert(c)
            except Exception:
                pass
    except Exception as exc:
        log.warning("get_contacts error: %r", exc)

    log.info("starting main loop")

    dir_last = tel_last = hb_last = port_check_last = 0.0
    cfg_push_last = cfg_poll_last = ports_report_last = 0.0
    HEARTBEAT_EVERY = 30.0
    MC_CFG_PUSH_EVERY = 120.0
    MC_CFG_POLL_EVERY = 10.0
    PORTS_EVERY = 30.0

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

        if now - ports_report_last >= PORTS_EVERY:
            _report_available_ports()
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
                r = http_get("/admin/radio_config/meshcore/pending")
                if r and r.get("pending"):
                    log.info("applying pending meshcore config...")
                    await _apply_mc_radio_config(mc, r["config"], mc.self_info or self_info)
                    http_delete("/admin/radio_config/meshcore/pending")
            except Exception as e:
                log.warning("mc cfg poll error: %r", e)

            # Check for pending one-shot actions (send_advert, etc.)
            try:
                pa = http_get("/admin/mc/pending")
                if pa and pa.get("actions"):
                    if pa["actions"].get("send_advert"):
                        result = await asyncio.wait_for(mc.commands.send_advert(flood=True), timeout=10)
                        log.info("network advert sent (result: %s)", result)
            except Exception as exc:
                log.warning("mc pending actions error: %r", exc)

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
