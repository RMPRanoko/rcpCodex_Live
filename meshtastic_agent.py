#!/usr/bin/env python3
import os
import sys
import time
import json
import glob
import traceback
import requests

from pubsub import pub
from meshtastic.serial_interface import SerialInterface

RCP_API              = os.environ.get("RCP_API", "http://127.0.0.1:8788").rstrip("/")
RCP_AGENT_KEY        = os.environ.get("RCP_AGENT_KEY", "")
# Self-hosted local panel key (RCP_AGENT_KEY takes precedence when both are set)
_LOCAL_API_KEY       = os.environ.get("RCP_API_KEY", "")
RCP_API_SECONDARY    = os.environ.get("RCP_API_SECONDARY", "").rstrip("/")
RCP_AGENT_KEY_2      = os.environ.get("RCP_AGENT_KEY_SECONDARY", "")
ROOM_ID       = os.environ.get("RCP_ROOM_ID", "ops")
CHANNEL       = int(os.environ.get("RCP_MESH_CHAN", "0"))

def _auth_headers() -> dict:
    key = RCP_AGENT_KEY or _LOCAL_API_KEY
    return {"Authorization": f"Bearer {key}"} if key else {}

def _auth_headers_2() -> dict:
    return {"Authorization": f"Bearer {RCP_AGENT_KEY_2}"} if RCP_AGENT_KEY_2 else {}

def _mirror(path: str, payload: dict) -> None:
    """Fire-and-forget POST to the secondary API endpoint (if configured)."""
    if not RCP_API_SECONDARY:
        return
    try:
        requests.post(f"{RCP_API_SECONDARY}{path}", json=payload,
                      headers=_auth_headers_2(), timeout=HTTP_TIMEOUT)
    except Exception:
        pass

# If you know the port, set RCP_MESH_PORT=/dev/ttyACM0 (recommended)
PORT = os.environ.get("RCP_MESH_PORT", "").strip()

POLL_RECONNECT_SEC = float(os.environ.get("RCP_RECONNECT_SEC", "2.5"))
HTTP_TIMEOUT = float(os.environ.get("RCP_HTTP_TIMEOUT", "10.0"))

import hashlib

def rcp_id_from_mt(node_num: int) -> str:
    src = f"mt:{int(node_num)}"
    return hashlib.sha256(src.encode("utf-8")).digest().hex()

def post_transport(sub_hex: str, status: str, meta: dict):
    url = f"{RCP_API}/admin/node/{sub_hex}/transport"
    payload = {
        "transport": "meshtastic",
        "status": status,
        "quality": None,
        "latency_ms": None,
        "hop_count": meta.get("hops"),
        "meta": meta,
    }
    try:
        r = requests.post(url, json=payload, headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            print("[MESH] transport post failed:", r.status_code, r.text[:200], flush=True)
    except Exception as e:
        print("[MESH] transport post exception:", repr(e), flush=True)
    _mirror(f"/admin/node/{sub_hex}/transport", payload)

def post_transports_bulk(items: list):
    """Post all node transport updates in a single API call."""
    if not items:
        return
    url = f"{RCP_API}/admin/node/transports_bulk"
    try:
        r = requests.post(url, json={"items": items}, headers=_auth_headers(), timeout=max(HTTP_TIMEOUT, 30.0))
        if r.status_code != 200:
            print("[MESH] bulk transport post failed:", r.status_code, r.text[:200], flush=True)
        else:
            print(f"[MESH] bulk transport push OK (count={r.json().get('count', '?')})", flush=True)
    except Exception as e:
        print("[MESH] bulk transport post exception:", repr(e), flush=True)
    _mirror("/admin/node/transports_bulk", {"items": items})

def _port_valid_for_os(port: str) -> bool:
    """Return False if the port path is for a different OS (e.g. Linux path on Windows)."""
    import sys
    if sys.platform == "win32":
        return not port.startswith("/dev/")
    return not port.upper().startswith("COM")


def _port_exists(port: str) -> bool:
    """Return True only if the port is currently present in the OS device list."""
    try:
        import serial.tools.list_ports
        available = {p.device.upper() for p in serial.tools.list_ports.comports()}
        if available:
            return port.upper() in available
    except Exception:
        pass
    import glob as _glob
    candidates = (sorted(_glob.glob("/dev/ttyUSB*")) +
                  sorted(_glob.glob("/dev/ttyACM*")) +
                  sorted(_glob.glob("/dev/serial/by-id/*")))
    return port in candidates


def _autodetect_port(exclude: str | None = None) -> str | None:
    """Find the first available serial port, skipping any port claimed by another agent."""
    import sys
    if sys.platform == "win32":
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                if exclude and p.device.upper() == exclude.upper():
                    print(f"[MESH] Skipping {p.device!r} (in use by meshcore agent)", flush=True)
                    continue
                print(f"[MESH] Auto-detected Windows port: {p.device}", flush=True)
                return p.device
        except Exception:
            pass
        return None
    candidates = sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyUSB*"))
    for c in candidates:
        if exclude and c == exclude:
            continue
        return c
    return None


def _list_all_serial_ports() -> list:
    """Return all available serial ports with descriptions, platform-aware."""
    import sys
    result = []
    try:
        import serial.tools.list_ports
        for p in serial.tools.list_ports.comports():
            result.append({"port": p.device, "desc": p.description or p.device})
        return result
    except Exception:
        pass
    # Linux fallback: glob
    if sys.platform != "win32":
        for pat in ("/dev/ttyACM*", "/dev/ttyUSB*", "/dev/serial/by-id/*"):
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


def pick_port() -> str | None:
    mc_port = None
    try:
        r = requests.get(f"{RCP_API}/admin/radio_ports", headers=_auth_headers(), timeout=3)
        if r.status_code == 200:
            data = r.json().get("ports", {})
            assigned = data.get("meshtastic", "").strip()
            mc_port  = data.get("meshcore",    "").strip() or None
            if assigned:
                if _port_valid_for_os(assigned):
                    if _port_exists(assigned):
                        return assigned
                    print(f"[MESH] API port {assigned!r} not found in system — clearing and falling to autodetect.", flush=True)
                    try:
                        requests.post(f"{RCP_API}/admin/radio_ports",
                                      json={"meshtastic": ""},
                                      headers=_auth_headers(), timeout=3)
                    except Exception:
                        pass
                else:
                    # API has a path for a different OS — fall through to env var / autodetect
                    print(f"[MESH] API port {assigned!r} not valid on this OS — using env var or autodetect.", flush=True)
    except Exception:
        pass
    if PORT and _port_valid_for_os(PORT):
        return PORT
    # No explicit assignment — auto-detect but skip whatever meshcore is using
    return _autodetect_port(exclude=mc_port)

def post_ingest(text: str, src: str | None = None, dst: str | None = None, meta: dict | None = None, room_id: str | None = None):
    payload = {
        "fabric": "meshtastic",
        "room_id": room_id or ROOM_ID,
        "src": src,
        "dst": dst or f"chan:{CHANNEL}",
        "text": text,
        "meta": meta or {},
    }
    url = f"{RCP_API}/admin/ingest_message"
    try:
        r = requests.post(url, json=payload, headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            print("[MESH] ingest failed:", r.status_code, r.text[:200], flush=True)
    except Exception as e:
        print("[MESH] ingest exception:", repr(e), flush=True)
    _mirror("/admin/ingest_message", payload)

def _push_radio_config(iface):
    """Serialize current device config and POST it to the rcpCodex cache."""
    try:
        config_dict = {}

        # localConfig can be None or a falsy-but-non-None empty proto — check both paths
        lc = getattr(iface, "localConfig", None)
        if lc is None:
            ln = getattr(iface, "localNode", None)
            if ln:
                lc = getattr(ln, "localConfig", None)
        print(f"[MESH] localConfig type={type(lc).__name__} "
              f"bool={bool(lc) if lc is not None else 'N/A'}", flush=True)

        if lc is not None:
            try:
                from google.protobuf.json_format import MessageToDict as _mtd
            except ImportError:
                _mtd = None

            if _mtd:
                for section in ("lora", "device", "bluetooth", "display",
                                "network", "position", "power"):
                    sub = getattr(lc, section, None)
                    if sub is None:
                        continue
                    try:
                        # Try with all kwargs; older protobuf doesn't support
                        # including_default_value_fields — fall back without it
                        try:
                            config_dict[section] = _mtd(
                                sub,
                                preserving_proto_field_name=True,
                                including_default_value_fields=True,
                                use_integers_for_enums=False,
                            )
                        except TypeError:
                            config_dict[section] = _mtd(
                                sub,
                                preserving_proto_field_name=True,
                            )
                    except Exception as se:
                        print(f"[MESH] config section '{section}' serialize error: {se}", flush=True)
                print(f"[MESH] config sections serialized: {list(config_dict.keys())}", flush=True)

            # Regardless of MessageToDict, also pull key lora fields directly
            # so we get tx_power / region even if they were zero-default-omitted
            try:
                lo = lc.lora
                direct = {
                    "region":      lo.region,
                    "hop_limit":   getattr(lo, "hop_limit",    getattr(lo, "max_hops", 3)),
                    "use_preset":  lo.use_preset,
                    "modem_preset": lo.modem_preset,
                    "tx_power":    lo.tx_power,
                    "tx_enabled":  getattr(lo, "tx_enabled",   getattr(lo, "transmit_enabled", True)),
                    "ignore_mqtt": lo.ignore_mqtt,
                    "ok_to_mqtt":  lo.ok_to_mqtt,
                }
                # Merge: direct values win over MessageToDict (more reliable for enums)
                config_dict["lora"] = {**config_dict.get("lora", {}), **direct}
            except Exception as fe:
                print(f"[MESH] direct lora access: {fe}", flush=True)

            try:
                dv = lc.device
                direct_dev = {
                    "role":             dv.role,
                    "rebroadcast_mode": dv.rebroadcast_mode,
                }
                config_dict["device"] = {**config_dict.get("device", {}), **direct_dev}
            except Exception as fe:
                print(f"[MESH] direct device access: {fe}", flush=True)

        # Log the lora section so we can verify field names and values
        if "lora" in config_dict:
            print(f"[MESH] lora keys:   {list(config_dict['lora'].keys())}", flush=True)
            print(f"[MESH] lora values: {config_dict['lora']}", flush=True)
        else:
            print("[MESH] lora section missing from config_dict", flush=True)

        # User / owner info from iface.nodes
        try:
            local_num = int(getattr(getattr(iface, "localNode", None), "nodeNum", 0) or 0)
            if local_num:
                own = (iface.nodes or {}).get(f"!{local_num:08x}", {})
                u = own.get("user", {})
                if u:
                    config_dict["user"] = {
                        "long_name":   u.get("longName", ""),
                        "short_name":  u.get("shortName", ""),
                        "is_licensed": u.get("isLicensed", False),
                    }
        except Exception as ue:
            print(f"[MESH] user info error: {ue}", flush=True)

        # Channels — try iface.channels first, fall back to localNode.channels
        raw_channels = getattr(iface, "channels", None) or {}
        if not raw_channels:
            ln = getattr(iface, "localNode", None)
            if ln:
                raw_channels = getattr(ln, "channels", {}) or {}
        print(f"[MESH] channels found: {len(raw_channels)}", flush=True)

        channels_list = []
        if raw_channels:
            # iface.channels may be a list (newer meshtastic-python) or dict (older)
            if isinstance(raw_channels, dict):
                ch_items = sorted(raw_channels.items())
            else:
                ch_items = [(getattr(ch, "index", i), ch) for i, ch in enumerate(raw_channels)]
            for idx, ch in ch_items:
                try:
                    from google.protobuf.json_format import MessageToDict as _mtd
                    try:
                        ch_dict = _mtd(ch,
                                       preserving_proto_field_name=True,
                                       including_default_value_fields=True,
                                       use_integers_for_enums=False)
                    except TypeError:
                        ch_dict = _mtd(ch, preserving_proto_field_name=True)
                except Exception:
                    ch_dict = {
                        "role": getattr(ch, "role", 0),
                        "settings": {
                            "name":              getattr(getattr(ch, "settings", None), "name", ""),
                            "uplink_enabled":    getattr(getattr(ch, "settings", None), "uplink_enabled", False),
                            "downlink_enabled":  getattr(getattr(ch, "settings", None), "downlink_enabled", False),
                        },
                    }
                ch_dict["index"] = idx
                channels_list.append(ch_dict)
        config_dict["channels"] = channels_list
        print(f"[MESH] channels: {len(channels_list)} reported", flush=True)

        r = requests.post(
            f"{RCP_API}/admin/radio_config/report",
            json={"fabric": "meshtastic", "config": config_dict},
            headers=_auth_headers(),
            timeout=HTTP_TIMEOUT,
        )
        print(f"[MESH] radio config report HTTP {r.status_code}", flush=True)
        if r.status_code != 200:
            print(f"[MESH] config report body: {r.text[:300]}", flush=True)
    except Exception as e:
        print(f"[MESH] radio config report error: {e}", flush=True)
        import traceback; traceback.print_exc()


def _write_config_section(iface, section: str) -> None:
    """Write a config section to the radio — handles both meshtastic-python 1.x and 2.x."""
    # 2.x: writeConfig lives on localNode; 1.x: it lives directly on iface
    ln = getattr(iface, "localNode", None)
    if ln and hasattr(ln, "writeConfig"):
        ln.writeConfig(section)
        print(f"[MESH] {section} config written via localNode.writeConfig", flush=True)
    elif hasattr(iface, "writeConfig"):
        iface.writeConfig(section)
        print(f"[MESH] {section} config written via iface.writeConfig", flush=True)
    else:
        raise RuntimeError(f"No writeConfig method found on iface or localNode")


def _apply_radio_config(iface, config: dict):
    """Apply a pending config dict to the connected radio."""
    from google.protobuf.json_format import ParseDict

    # Resolve localConfig — 2.x puts it on localNode, 1.x directly on iface
    lc = getattr(iface, "localConfig", None)
    if lc is None:
        ln = getattr(iface, "localNode", None)
        if ln:
            lc = getattr(ln, "localConfig", None)
    if lc is None:
        print("[MESH] apply: localConfig not accessible — cannot write", flush=True)
        return

    if "lora" in config:
        try:
            lora = dict(config["lora"])
            # Normalize UI field names → proto field names (proto uses hop_limit / tx_enabled)
            if "max_hops" in lora:
                lora.setdefault("hop_limit", lora.pop("max_hops"))
            if "transmit_enabled" in lora:
                lora.setdefault("tx_enabled", lora.pop("transmit_enabled"))
            print(f"[MESH] writing lora: {lora}", flush=True)
            ParseDict(lora, lc.lora, ignore_unknown_fields=True)
            _write_config_section(iface, "lora")
        except Exception as e:
            print(f"[MESH] lora write error: {e}", flush=True)
            import traceback; traceback.print_exc()

    if "device" in config:
        try:
            ParseDict(config["device"], lc.device, ignore_unknown_fields=True)
            _write_config_section(iface, "device")
        except Exception as e:
            print(f"[MESH] device write error: {e}", flush=True)

    if "user" in config:
        try:
            u = config["user"]
            iface.localNode.setOwner(
                long_name=u.get("long_name") or None,
                short_name=u.get("short_name") or None,
                is_licensed=bool(u.get("is_licensed", False)),
            )
            print("[MESH] user config written", flush=True)
        except Exception as e:
            print(f"[MESH] user write error: {e}", flush=True)

    if "channels" in config:
        raw_ch = getattr(iface, "channels", None) or {}
        if not raw_ch:
            ln2 = getattr(iface, "localNode", None)
            if ln2:
                raw_ch = getattr(ln2, "channels", {}) or {}
        for ch_update in config["channels"]:
            idx = ch_update.get("index", 0)
            try:
                # channels may be list or dict
                if isinstance(raw_ch, dict):
                    if idx not in raw_ch:
                        continue
                    ch = raw_ch[idx]
                else:
                    matches = [c for c in raw_ch if getattr(c, "index", None) == idx]
                    if not matches:
                        continue
                    ch = matches[0]
                settings = ch_update.get("settings", {})
                if "name" in settings:
                    ch.settings.name = settings["name"]
                if "uplink_enabled" in settings:
                    ch.settings.uplink_enabled = bool(settings["uplink_enabled"])
                if "downlink_enabled" in settings:
                    ch.settings.downlink_enabled = bool(settings["downlink_enabled"])
                if "role" in ch_update:
                    role_map = {"PRIMARY": 1, "SECONDARY": 2, "DISABLED": 0}
                    rv = ch_update["role"]
                    ch.role = role_map.get(str(rv).upper(), rv) if isinstance(rv, str) else rv
                iface.writeChannel(idx)
                print(f"[MESH] channel {idx} written", flush=True)
            except Exception as e:
                print(f"[MESH] channel {idx} write error: {e}", flush=True)

    time.sleep(2)
    _push_radio_config(iface)


def post_nodes_directory(iface):
    """
    Periodically publish Meshtastic node directory into rcp_mesh_node.
    Uses iface.nodes (dict keyed by '!xxxxxxxx').

    This is best-effort and must never crash the agent.
    """
    try:
        nodes = getattr(iface, "nodes", None)
        if not isinstance(nodes, dict) or not nodes:
            # nodes may take a few seconds after connect
            print("[MESH] directory push: iface.nodes empty/not ready", flush=True)
            return

        out = []
        for k, n in nodes.items():
            if not isinstance(n, dict):
                continue

            num = n.get("num")
            if not isinstance(num, int):
                continue

            user = n.get("user") or {}
            if not isinstance(user, dict):
                user = {}

            pos = n.get("position") or {}
            if not isinstance(pos, dict):
                pos = {}

            # Prefer explicit fields when present
            node_id = user.get("id") or k  # usually '!xxxxxxxx'
            short_name = user.get("shortName")
            long_name  = user.get("longName")
            hw_model   = user.get("hwModel")
            role       = user.get("role")

            last_heard = n.get("lastHeard")
            hops_away  = n.get("hopsAway")
            snr        = n.get("snr")

            # RSSI isn’t always in iface.nodes; keep best-effort
            rssi = n.get("rssi") or n.get("rxRssi")

            lat = pos.get("latitude")
            lon = pos.get("longitude")
            alt = pos.get("altitude")

            # Some firmwares only provide latitudeI/longitudeI, but you showed latitude/longitude are present.
            # If only latitudeI exists, it’s 1e-7 scaled:
            if (lat is None) and isinstance(pos.get("latitudeI"), int):
                lat = pos["latitudeI"] / 1e7
            if (lon is None) and isinstance(pos.get("longitudeI"), int):
                lon = pos["longitudeI"] / 1e7

            # lastHeard can be missing; keep None
            if isinstance(last_heard, (int, float)):
                last_heard = int(last_heard)
            else:
                last_heard = None

            out.append({
                "node_num": num,
                "node_id": str(node_id),
                "short_name": str(short_name) if short_name is not None else None,
                "long_name": str(long_name) if long_name is not None else None,
                "hw_model": str(hw_model) if hw_model is not None else None,
                "role": str(role) if role is not None else None,
                "last_heard_ts": last_heard,
                "hops_away": int(hops_away) if isinstance(hops_away, (int, float)) else None,
                "snr": float(snr) if isinstance(snr, (int, float)) else None,
                "rssi": float(rssi) if isinstance(rssi, (int, float)) else None,
                "lat": float(lat) if isinstance(lat, (int, float)) else None,
                "lon": float(lon) if isinstance(lon, (int, float)) else None,
                "alt": int(alt) if isinstance(alt, (int, float)) else None,
            })

        if not out:
            print("[MESH] directory push: no usable nodes in iface.nodes", flush=True)
            return

        payload = {"fabric": "meshtastic", "nodes": out}
        url = f"{RCP_API}/admin/meshtastic/nodes_upsert"

        print(f"[MESH] directory push: nodes={len(out)}", flush=True)
        r = requests.post(url, json=payload, headers=_auth_headers(), timeout=HTTP_TIMEOUT)
        _mirror("/admin/meshtastic/nodes_upsert", payload)
        if r.status_code != 200:
            print("[MESH] directory push failed:", r.status_code, r.text[:200], flush=True)
            return

        try:
            j = r.json()
        except Exception:
            j = None

        if isinstance(j, dict) and j.get("ok"):
            print(f"[MESH] directory push OK (count={j.get('count')})", flush=True)
        else:
            print("[MESH] directory push bad response:", (r.text or "")[:200], flush=True)

    except Exception as e:
        print("[MESH] directory push exception:", repr(e), flush=True)

def on_receive(packet, interface):  # pubsub signature
    """
    packet is a dict from meshtastic.
    We're interested in decoded text messages (portnum TEXT_MESSAGE_APP).
    """
    try:
        # packet example: {'from': 12345, 'to': 4294967295, 'decoded': {...}, 'rxRssi': -95, ...}
        decoded = packet.get("decoded") or {}
        portnum = decoded.get("portnum", "")
        text = decoded.get("text")
        # Log ALL received packets (not just text) so RF activity is visible
        if not text:
            frm_d = packet.get("from", "?")
            print(f"[MESH] pkt from mt:{frm_d} portnum={portnum} (no text)", flush=True)
            return

        frm = packet.get("from")  # nodeNum (int)
        src = f"mt:{frm}" if frm is not None else "mt:unknown"

        # name lookup
        shortName = None
        longName = None
        try:
            # interface.nodes keys are like '!9e019b00' and contain 'num'
            for k, n in (getattr(interface, "nodes", {}) or {}).items():
                if isinstance(n, dict) and n.get("num") == frm:
                    u = (n.get("user") or {})
                    shortName = u.get("shortName")
                    longName = u.get("longName")
                    break
        except Exception:
            pass

        # meta (useful later for signal charts)
        meta = {
            "channel": decoded.get("channel"),
            "portnum": decoded.get("portnum"),
            "rxRssi": packet.get("rxRssi"),
            "rxSnr": packet.get("rxSnr"),
            "hopLimit": packet.get("hopLimit"),
            "wantAck": packet.get("wantAck"),
            "shortName": shortName,
            "longName": longName,
        }

        to_num = packet.get("to")
        is_broadcast = (to_num == 0xFFFFFFFF or to_num == 4294967295)

        # Put direct messages in a dedicated room per remote sender
        room_id = ROOM_ID
        dst = f"chan:{CHANNEL}"

        if not is_broadcast:
            # Conversation room keyed by the remote sender (frm)
            room_id = f"dm_mt_{frm}" if frm is not None else "dm_mt_unknown"
            dst = f"mt:{to_num}" if to_num is not None else "mt:unknown"
            meta["direct"] = True

        post_ingest(text=str(text), src=src, dst=dst, meta=meta, room_id=room_id)
        print(f"[MESH] rx {src}: {text}", flush=True)

    except Exception:
        traceback.print_exc()

def poll_telemetry(iface):
    """
    Poll known nodes from the connected meshtastic radio and push into RCP transport meta.
    This is best-effort; different firmware versions expose slightly different fields.
    Uses a single bulk API call instead of one-per-node to avoid DB lock contention.
    """
    try:
        nodes = getattr(iface, "nodes", None) or {}
        if not isinstance(nodes, dict) or not nodes:
            return

        now = int(time.time())
        bulk_items = []

        for node_key, info in list(nodes.items()):
            try:
                nnum = info.get("num")
                if nnum is None:
                    continue
                nnum = int(nnum)
            except Exception:
                continue

            sub_hex = rcp_id_from_mt(nnum)

            user  = info.get("user") or {}
            pos   = info.get("position") or {}
            dev   = info.get("deviceMetrics") or {}
            env   = info.get("environmentMetrics") or {}
            local = info.get("localStats") or {}

            meta = {
                "node_key": node_key,
                "node_num": nnum,
                "shortName": user.get("shortName") or user.get("short_name"),
                "longName": user.get("longName") or user.get("long_name"),
                "hwModel": user.get("hwModel") or user.get("hw_model"),
                "role": user.get("role"),
                "macaddr": user.get("macaddr"),
                "lastHeard": info["lastHeard"] if "lastHeard" in info else info.get("last_heard"),
                "snr": info.get("snr"),
                "rssi": info.get("rssi"),
                "hops": (
                    info["hopsAway"] if "hopsAway" in info
                    else info["hops_away"] if "hops_away" in info
                    else info.get("hops")
                ),
                "batteryLevel": dev["batteryLevel"] if "batteryLevel" in dev else dev.get("battery_level"),
                "voltage": dev.get("voltage"),
                "channelUtilization": dev["channelUtilization"] if "channelUtilization" in dev else dev.get("channel_utilization"),
                "airUtilTx": dev["airUtilTx"] if "airUtilTx" in dev else dev.get("air_util_tx"),
                "uptimeSeconds": dev.get("uptimeSeconds") or dev.get("uptime_seconds"),
                "tx_count": local.get("numPacketsTx") if "numPacketsTx" in local else local.get("tx"),
                "rx_count": local.get("numPacketsRx") if "numPacketsRx" in local else local.get("rx"),
                "lat": pos.get("latitude") or pos.get("lat"),
                "lon": pos.get("longitude") or pos.get("lon"),
                "alt": pos.get("altitude") or pos.get("alt"),
                "pos_time": pos.get("time"),
                "locationSource": pos.get("locationSource"),
                "temp": env.get("temperature"),
                "humidity": env.get("relativeHumidity") or env.get("humidity"),
                "pressure": env.get("barometricPressure") or env.get("pressure"),
                "seen_at": now,
            }

            lh = meta.get("lastHeard")
            try:
                age = now - int(lh) if lh else 999999
            except Exception:
                age = 999999

            status = "up" if age <= 180 else "degraded"

            bulk_items.append({
                "sub_hex":    sub_hex,
                "transport":  "meshtastic",
                "status":     status,
                "quality":    None,
                "latency_ms": None,
                "hop_count":  meta.get("hops"),
                "meta":       meta,
            })

        post_transports_bulk(bulk_items)

    except Exception:
        traceback.print_exc()

def main():
    print("[MESH] Starting Meshtastic USB agent", flush=True)
    print(f"[MESH] RCP_API={RCP_API} ROOM_ID={ROOM_ID} CHAN={CHANNEL}", flush=True)

    # subscribe once
    pub.subscribe(on_receive, "meshtastic.receive")

    last_ports_report_idle = 0.0
    _perm_fail_count = 0   # persists across retries — counts consecutive PermissionErrors on same port
    _last_perm_port  = ""  # which port the failures are on; resets counter when port changes

    while True:
        port = pick_port()
        if not port:
            # Report available ports even while waiting so the user can assign one via the dashboard
            now_idle = time.time()
            if now_idle - last_ports_report_idle >= 30.0:
                _report_available_ports()
                last_ports_report_idle = now_idle
            time.sleep(POLL_RECONNECT_SEC)
            continue

        # Claim the port in the API so other agents exclude it from autodetect
        try:
            requests.post(f"{RCP_API}/admin/radio_ports",
                          json={"meshtastic": port},
                          headers=_auth_headers(), timeout=3)
        except Exception:
            pass

        print(f"[MESH] Connecting to {port} ...", flush=True)
        iface = None
        try:
            iface = SerialInterface(devPath=port)
            # Successful open — reset consecutive failure counters
            _perm_fail_count = 0
            _last_perm_port  = ""

                        # --- register gateway (once per connection) ---
            try:
                # nodeNum for the local radio
                local_num = None
                try:
                    local_num = int(getattr(getattr(iface, "localNode", None), "nodeNum", None))
                except Exception:
                    local_num = None

                # fallback: some builds populate myInfo later; keep it best-effort
                if not local_num or local_num < 0:
                    try:
                        mi = getattr(iface, "myInfo", None)
                        local_num = int(getattr(mi, "my_node_num", None))
                    except Exception:
                        pass

                if local_num and local_num > 0:
                    requests.post(
                        f"{RCP_API}/admin/meshtastic/gateway",
                        json={
                            "node_num": local_num,
                            "port": port,
                            "label": "Meshtastic Gateway",
                            "meta": {"chan": CHANNEL},
                        },
                        headers=_auth_headers(),
                        timeout=HTTP_TIMEOUT,
                    )
                    print(f"[MESH] gateway registered: mt:{local_num}", flush=True)
                else:
                    print("[MESH] gateway register skipped: no local nodeNum yet", flush=True)

            except Exception as e:
                print("[MESH] gateway register error:", repr(e), flush=True)

            # Push radio config to rcpCodex cache on connect.
            # Small sleep lets the library finish syncing config from the radio.
            try:
                time.sleep(2)
                _push_radio_config(iface)
            except Exception as e:
                print("[MESH] initial config push error:", repr(e), flush=True)

            # keepalive loop; SerialInterface runs reader thread internally
            post_ingest(text=f"[agent] meshtastic agent online on {port}", src="mt:agent", dst=f"chan:{CHANNEL}",
                        meta={"note": "agent_start"})
                        
            last_telemetry = 0
            TELEMETRY_EVERY = float(os.environ.get("RCP_TELEMETRY_EVERY", "15"))

            last_dir = 0.0
            last_tel = 0.0
            last_hb  = 0.0
            last_cfg_poll = 0.0
            last_cfg_push = 0.0
            last_ports_report = 0.0
            DIR_EVERY = float(os.environ.get("RCP_DIR_EVERY", "15"))
            TEL_EVERY = float(os.environ.get("RCP_TELEMETRY_EVERY", "15"))
            HEARTBEAT_EVERY  = 30.0
            CFG_POLL_EVERY   = 10.0
            CFG_PUSH_EVERY   = 120.0
            PORTS_EVERY      = 30.0
            _report_available_ports()  # report immediately on connect

            while True:
                now_s = time.time()

                # Directory push (names/hops/gps/etc)
                if now_s - last_dir >= DIR_EVERY:
                    last_dir = now_s
                    try:
                        post_nodes_directory(iface)
                    except Exception as e:
                        print("[MESH] directory error:", repr(e), flush=True)

                # Telemetry poll (optional extra stats)
                if now_s - last_tel >= TEL_EVERY:
                    last_tel = now_s
                    try:
                        poll_telemetry(iface)
                    except Exception as e:
                        print("[MESH] telemetry error:", repr(e), flush=True)

                # Agent heartbeat — tells dashboard USB is connected even before mesh traffic
                if now_s - last_hb >= HEARTBEAT_EVERY:
                    last_hb = now_s
                    try:
                        requests.post(
                            f"{RCP_API}/admin/agent/heartbeat",
                            json={"fabric": "meshtastic"},
                            headers=_auth_headers(),
                            timeout=HTTP_TIMEOUT,
                        )
                    except Exception:
                        pass

                # Periodic config push (backup in case initial push was missed)
                if now_s - last_ports_report >= PORTS_EVERY:
                    last_ports_report = now_s
                    _report_available_ports()

                if now_s - last_cfg_push >= CFG_PUSH_EVERY:
                    last_cfg_push = now_s
                    try:
                        _push_radio_config(iface)
                    except Exception as e:
                        print(f"[MESH] periodic config push error: {e}", flush=True)

                # Poll for pending radio config writes from the UI
                if now_s - last_cfg_poll >= CFG_POLL_EVERY:
                    last_cfg_poll = now_s
                    try:
                        r = requests.get(
                            f"{RCP_API}/admin/radio_config/meshtastic/pending",
                            headers=_auth_headers(),
                            timeout=HTTP_TIMEOUT,
                        ).json()
                        if r.get("pending"):
                            print("[MESH] applying pending radio config...", flush=True)
                            _apply_radio_config(iface, r["config"])
                            requests.delete(
                                f"{RCP_API}/admin/radio_config/meshtastic/pending",
                                headers=_auth_headers(),
                                timeout=HTTP_TIMEOUT,
                            )
                    except Exception as e:
                        print(f"[MESH] config poll error: {e}", flush=True)

                # poll for outbound jobs...
                try:
                    res = requests.get(
                        f"{RCP_API}/admin/tx/next",
                        params={"fabric": "meshtastic"},
                        headers=_auth_headers(),
                        timeout=HTTP_TIMEOUT
                    ).json()

                    job = res.get("job")
                    if job:
                        txt = job.get("text", "")
                        # parse selector
                        selector = (job.get("selector") or f"chan:{CHANNEL}").strip().lower()

                        # default channel
                        ch = CHANNEL
                        dest_id = None  # Meshtastic destinationId like "!9e019b00"

                        if selector.startswith("chan:"):
                            try:
                                ch = int(selector.split(":", 1)[1])
                            except Exception:
                                ch = CHANNEL

                        elif selector.startswith("dm:"):
                            # dm:<node_num_int>
                            try:
                                nn = int(selector.split(":", 1)[1])
                                dest_id = f"!{nn:08x}"   # Meshtastic node id format (matches iface.nodes keys)
                            except Exception:
                                dest_id = None

                        # send
                        if dest_id:
                            iface.sendText(txt, destinationId=dest_id, channelIndex=ch)
                            print(f"[MESH] tx dm:{dest_id} ch:{ch}: {txt}", flush=True)
                        else:
                            iface.sendText(txt, channelIndex=ch)
                            print(f"[MESH] tx chan:{ch}: {txt}", flush=True)

                        # ack
                        jid = job.get("job_id")
                        requests.post(
                            f"{RCP_API}/admin/tx/{jid}/ack",
                            json={"ok": True},
                            headers=_auth_headers(),
                            timeout=HTTP_TIMEOUT
                        )
                    else:
                        time.sleep(0.6)

                except Exception as e:
                    print("[MESH] tx poll/send error:", repr(e), flush=True)
                    time.sleep(1.0)

        except KeyboardInterrupt:
            print("[MESH] stopped (ctrl-c)", flush=True)
            return
        except Exception as e:
            err_str = str(e).lower()
            print("[MESH] ERROR:", repr(e), flush=True)
            traceback.print_exc()

            if "timed out" in err_str or "timeout" in err_str:
                # MeshInterfaceError: handshake timed out; port may still be held by OS.
                # Wait generously before retrying — Windows needs ~15s to release it.
                print("[MESH] Handshake timed out — waiting 15s for OS to release port...", flush=True)
                time.sleep(15)
            elif "access is denied" in err_str or "permission" in err_str:
                if port != _last_perm_port:
                    _perm_fail_count = 0
                    _last_perm_port  = port
                _perm_fail_count += 1
                if _perm_fail_count >= 5:
                    # Persistently locked — clear so next pick_port() autodetects a fresh one.
                    print(f"[MESH] {port} denied {_perm_fail_count}x — clearing saved port, will autodetect.", flush=True)
                    _perm_fail_count = 0
                    _last_perm_port  = ""
                    try:
                        requests.post(f"{RCP_API}/admin/radio_ports",
                                      json={"meshtastic": ""},
                                      headers=_auth_headers(), timeout=3)
                    except Exception:
                        pass
                else:
                    wait = 10 if _perm_fail_count < 3 else 20
                    print(f"[MESH] Port denied ({_perm_fail_count}/5) — waiting {wait}s for driver to finish initializing...", flush=True)
                    time.sleep(wait)
            else:
                # Serial disconnect leaves the meshtastic library in a broken
                # state where config reads work but packet callbacks stop firing.
                # Full process restart gives a clean library init on next attempt.
                print("[MESH] Serial disconnect — restarting process for clean reconnect...", flush=True)
                time.sleep(POLL_RECONNECT_SEC)
                try:
                    if iface is not None:
                        iface.close()
                except Exception:
                    pass
                os.execv(sys.executable, [sys.executable] + sys.argv)
        finally:
            try:
                if iface is not None:
                    iface.close()
            except Exception:
                pass
            # If SerialInterface.__init__ failed mid-way (e.g. handshake timeout),
            # iface was never assigned but the serial.Serial fd + flock are still
            # held by background reader threads.  Force-close all live Serial
            # instances so the next reconnect doesn't hit EAGAIN.
            try:
                import gc as _gc, os as _os, stat as _stat
                import serial as _ser_mod
                _gc.collect()
                _n_found = 0
                _n_closed = 0
                for _obj in _gc.get_objects():
                    try:
                        if isinstance(_obj, _ser_mod.Serial):
                            _n_found += 1
                            try:
                                _obj.cancel_read()
                            except Exception:
                                pass
                            try:
                                if _obj.is_open:
                                    _obj.close()
                                    _n_closed += 1
                            except Exception:
                                pass
                    except Exception:
                        pass
                # Also close any char-device fds that match the port directly
                try:
                    _target_rdev = _os.stat(port).st_rdev if port else None
                    print(f"[MESH] cleanup: port={port} target_rdev={_target_rdev}", flush=True)
                    for _fd in range(3, 20):
                        try:
                            _fst = _os.fstat(_fd)
                            print(f"[MESH]   fd{_fd}: mode={oct(_fst.st_mode)} rdev={_fst.st_rdev} target={_target_rdev} chr={_stat.S_ISCHR(_fst.st_mode)}", flush=True)
                            if _stat.S_ISCHR(_fst.st_mode) and _target_rdev and _fst.st_rdev == _target_rdev:
                                print(f"[MESH] force-closing leaked fd {_fd} -> {port}", flush=True)
                                _os.close(_fd)
                        except OSError:
                            pass
                except Exception as _fe:
                    print(f"[MESH] fd-scan error: {_fe}", flush=True)
                _gc.collect()
                if _n_found or _n_closed:
                    print(f"[MESH] serial cleanup: found={_n_found} closed={_n_closed}", flush=True)
            except Exception as _ce:
                print(f"[MESH] serial cleanup error: {_ce}", flush=True)
            print("[MESH] Disconnected; will retry...", flush=True)
            time.sleep(POLL_RECONNECT_SEC)

if __name__ == "__main__":
    main()
