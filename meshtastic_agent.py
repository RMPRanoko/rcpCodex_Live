#!/usr/bin/env python3
import os
import time
import json
import glob
import traceback
import requests

from pubsub import pub
from meshtastic.serial_interface import SerialInterface

RCP_API       = os.environ.get("RCP_API", "http://127.0.0.1:8788").rstrip("/")
RCP_AGENT_KEY = os.environ.get("RCP_AGENT_KEY", "")
ROOM_ID       = os.environ.get("RCP_ROOM_ID", "ops")
CHANNEL       = int(os.environ.get("RCP_MESH_CHAN", "0"))

def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {RCP_AGENT_KEY}"} if RCP_AGENT_KEY else {}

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

def _port_valid_for_os(port: str) -> bool:
    """Return False if the port path is for a different OS (e.g. Linux path on Windows)."""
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
                print(f"[MESH] Auto-detected Windows port: {ports[0]}", flush=True)
                return ports[0]
        except Exception:
            pass
        return None
    candidates = sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyUSB*"))
    return candidates[0] if candidates else None


def pick_port() -> str | None:
    try:
        r = requests.get(f"{RCP_API}/admin/radio_ports", headers=_auth_headers(), timeout=3)
        if r.status_code == 200:
            assigned = r.json().get("ports", {}).get("meshtastic", "").strip()
            if assigned:
                if _port_valid_for_os(assigned):
                    return assigned
                print(f"[MESH] Skipping API port {assigned!r} (wrong OS format)", flush=True)
    except Exception:
        pass
    if PORT and _port_valid_for_os(PORT):
        return PORT
    return _autodetect_port()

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
        text = decoded.get("text")
        if not text:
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
    """
    try:
        nodes = getattr(iface, "nodes", None) or {}
        if not isinstance(nodes, dict) or not nodes:
            return

        now = int(time.time())

        for node_key, info in list(nodes.items()):
            try:
                # Meshtastic nodes dict keys look like "!849a8800"
                # The real node number is in info["num"]
                nnum = info.get("num")
                if nnum is None:
                    continue
                nnum = int(nnum)
            except Exception:
                continue

            sub_hex = rcp_id_from_mt(nnum)

            user = info.get("user") or {}
            pos  = info.get("position") or {}
            dev  = info.get("deviceMetrics") or {}
            env  = info.get("environmentMetrics") or {}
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

                # position can be either latitude/longitude or latitudeI/longitudeI; you have both in output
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

            # Status heuristic: UP if heard in last 3 minutes, otherwise degraded
            lh = meta.get("lastHeard")
            try:
                age = now - int(lh) if lh else 999999
            except Exception:
                age = 999999

            status = "up" if age <= 180 else "degraded"

            post_transport(sub_hex, status=status, meta=meta)

    except Exception:
        traceback.print_exc()

def main():
    print("[MESH] Starting Meshtastic USB agent", flush=True)
    print(f"[MESH] RCP_API={RCP_API} ROOM_ID={ROOM_ID} CHAN={CHANNEL}", flush=True)

    # subscribe once
    pub.subscribe(on_receive, "meshtastic.receive")

    while True:
        port = pick_port()
        if not port:
            print("[MESH] No serial port found (/dev/ttyACM* or /dev/ttyUSB*). Waiting...", flush=True)
            time.sleep(POLL_RECONNECT_SEC)
            continue

        print(f"[MESH] Connecting to {port} ...", flush=True)
        iface = None
        try:
            iface = SerialInterface(devPath=port)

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

            # keepalive loop; SerialInterface runs reader thread internally
            post_ingest(text=f"[agent] meshtastic agent online on {port}", src="mt:agent", dst=f"chan:{CHANNEL}",
                        meta={"note": "agent_start"})
                        
            last_telemetry = 0
            TELEMETRY_EVERY = float(os.environ.get("RCP_TELEMETRY_EVERY", "15"))

            last_dir = 0.0
            last_tel = 0.0
            last_hb  = 0.0
            DIR_EVERY = float(os.environ.get("RCP_DIR_EVERY", "15"))
            TEL_EVERY = float(os.environ.get("RCP_TELEMETRY_EVERY", "15"))
            HEARTBEAT_EVERY = 30.0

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
            print("[MESH] ERROR:", repr(e), flush=True)
            traceback.print_exc()
            time.sleep(POLL_RECONNECT_SEC)
        finally:
            try:
                if iface is not None:
                    iface.close()
            except Exception:
                pass
            print("[MESH] Disconnected; will retry...", flush=True)
            time.sleep(POLL_RECONNECT_SEC)

if __name__ == "__main__":
    main()
