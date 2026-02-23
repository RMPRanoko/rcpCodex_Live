#!/usr/bin/env python3
import os
import time
import json
import glob
import traceback
import requests

from pubsub import pub
from meshtastic.serial_interface import SerialInterface

MCN_API = os.environ.get("MCN_API", "http://127.0.0.1:8788").rstrip("/")
ROOM_ID = os.environ.get("MCN_ROOM_ID", "ops")
CHANNEL = int(os.environ.get("MCN_MESH_CHAN", "0"))

# If you know the port, set MCN_MESH_PORT=/dev/ttyACM0 (recommended)
PORT = os.environ.get("MCN_MESH_PORT", "").strip()

POLL_RECONNECT_SEC = float(os.environ.get("MCN_RECONNECT_SEC", "2.5"))
HTTP_TIMEOUT = float(os.environ.get("MCN_HTTP_TIMEOUT", "3.0"))

import hashlib

def mcn_id_from_mt(node_num: int) -> str:
    src = f"mt:{int(node_num)}"
    return hashlib.sha256(src.encode("utf-8")).digest().hex()

def post_transport(sub_hex: str, status: str, meta: dict):
    url = f"{MCN_API}/admin/node/{sub_hex}/transport"
    payload = {
        "transport": "meshtastic",
        "status": status,
        "quality": None,
        "latency_ms": None,
        "hop_count": meta.get("hops"),
        "meta": meta,
    }
    try:
        r = requests.post(url, json=payload, timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            print("[MESH] transport post failed:", r.status_code, r.text[:200], flush=True)
    except Exception as e:
        print("[MESH] transport post exception:", repr(e), flush=True)

def pick_port() -> str | None:
    if PORT:
        return PORT
    # common on Pi: /dev/ttyACM0 for ESP32-S3, sometimes /dev/ttyUSB0
    candidates = []
    candidates += sorted(glob.glob("/dev/ttyACM*"))
    candidates += sorted(glob.glob("/dev/ttyUSB*"))
    return candidates[0] if candidates else None

def post_ingest(text: str, src: str | None = None, dst: str | None = None, meta: dict | None = None, room_id: str | None = None):
    payload = {
        "fabric": "meshtastic",
        "room_id": room_id or ROOM_ID,
        "src": src,
        "dst": dst or f"chan:{CHANNEL}",
        "text": text,
        "meta": meta or {},
    }
    url = f"{MCN_API}/admin/ingest_message"
    try:
        r = requests.post(url, json=payload, timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            print("[MESH] ingest failed:", r.status_code, r.text[:200], flush=True)
    except Exception as e:
        print("[MESH] ingest exception:", repr(e), flush=True)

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
    Poll known nodes from the connected meshtastic radio and push into MCN transport meta.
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

            sub_hex = mcn_id_from_mt(nnum)

            user = info.get("user") or {}
            pos  = info.get("position") or {}
            dev  = info.get("deviceMetrics") or {}
            env  = info.get("environmentMetrics") or {}

            meta = {
                "node_key": node_key,
                "node_num": nnum,

                "shortName": user.get("shortName") or user.get("short_name"),
                "longName": user.get("longName") or user.get("long_name"),
                "hwModel": user.get("hwModel") or user.get("hw_model"),
                "role": user.get("role"),
                "macaddr": user.get("macaddr"),

                "lastHeard": info.get("lastHeard") or info.get("last_heard"),
                "snr": info.get("snr"),
                "rssi": info.get("rssi"),
                "hops": info.get("hopsAway") or info.get("hops_away") or info.get("hops"),

                "batteryLevel": dev.get("batteryLevel") or dev.get("battery_level"),
                "voltage": dev.get("voltage"),
                "channelUtilization": dev.get("channelUtilization") or dev.get("channel_utilization"),
                "airUtilTx": dev.get("airUtilTx") or dev.get("air_util_tx"),
                "uptimeSeconds": dev.get("uptimeSeconds") or dev.get("uptime_seconds"),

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
    print(f"[MESH] MCN_API={MCN_API} ROOM_ID={ROOM_ID} CHAN={CHANNEL}", flush=True)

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
                        f"{MCN_API}/admin/meshtastic/gateway",
                        json={
                            "node_num": local_num,
                            "port": port,
                            "label": "Meshtastic Gateway",
                            "meta": {"chan": CHANNEL},
                        },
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
            TELEMETRY_EVERY = float(os.environ.get("MCN_TELEMETRY_EVERY", "15"))

            while True:
                # --- telemetry tick (non-blocking) ---
                try:
                    if (time.time() - last_telemetry) >= TELEMETRY_EVERY:
                        poll_telemetry(iface)
                        last_telemetry = time.time()
                except Exception as e:
                    print("[MESH] telemetry error:", repr(e), flush=True)

                # poll for outbound jobs
                try:
                    res = requests.get(
                        f"{MCN_API}/admin/tx/next",
                        params={"fabric": "meshtastic"},
                        timeout=HTTP_TIMEOUT
                    ).json()

                    job = res.get("job")
                    if job:
                        txt = job.get("text", "")
                        selector = (job.get("selector") or f"chan:{CHANNEL}").strip().lower()

                        # defaults
                        ch = CHANNEL
                        dest = None  # nodeNum (int) for direct messages

                        if selector.startswith("chan:"):
                            try:
                                ch = int(selector.split(":", 1)[1])
                            except Exception:
                                ch = CHANNEL

                        elif selector.startswith("dm:") or selector.startswith("mt:"):
                            # direct message by nodeNum
                            try:
                                dest = int(selector.split(":", 1)[1])
                            except Exception:
                                dest = None

                        # send over meshtastic
                            if dest is not None:
                                iface.sendText(txt, destinationId=dest, channelIndex=ch)
                                print(f"[MESH] tx dm mt:{dest} (chan:{ch}): {txt}", flush=True)
                            else:
                                selector = (job.get("selector") or f"chan:{CHANNEL}").strip()
                                sel = selector.lower()

                                try:
                                    if sel.startswith("chan:"):
                                        try:
                                            ch = int(sel.split(":", 1)[1])
                                        except Exception:
                                            ch = CHANNEL

                                        # ✅ explicit broadcast
                                        iface.sendText(txt, channelIndex=ch, destinationId=4294967295)
                                        print(f"[MESH] tx broadcast chan:{ch}: {txt}", flush=True)

                                    elif sel.startswith("dm:"):
                                        # DM by nodeNum
                                        try:
                                            nn = int(sel.split(":", 1)[1])
                                        except Exception:
                                            nn = None

                                        if not nn:
                                            raise ValueError(f"bad dm selector: {selector}")

                                        iface.sendText(txt, destinationId=nn, channelIndex=CHANNEL)
                                        print(f"[MESH] tx dm:{nn}: {txt}", flush=True)

                                    else:
                                        # fallback: treat unknown as broadcast on default channel
                                        iface.sendText(txt, channelIndex=CHANNEL, destinationId=4294967295)
                                        print(f"[MESH] tx fallback broadcast {selector}: {txt}", flush=True)

                                except Exception as e:
                                    print("[MESH] tx send failed:", repr(e), "job=", job, flush=True)
                                    raise

                        # ack
                        jid = job.get("job_id")
                        requests.post(
                            f"{MCN_API}/admin/tx/{jid}/ack",
                            json={"ok": True},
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
