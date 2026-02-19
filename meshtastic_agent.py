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

def pick_port() -> str | None:
    if PORT:
        return PORT
    # common on Pi: /dev/ttyACM0 for ESP32-S3, sometimes /dev/ttyUSB0
    candidates = []
    candidates += sorted(glob.glob("/dev/ttyACM*"))
    candidates += sorted(glob.glob("/dev/ttyUSB*"))
    return candidates[0] if candidates else None

def post_ingest(text: str, src: str | None = None, dst: str | None = None, meta: dict | None = None):
    payload = {
        "fabric": "meshtastic",
        "room_id": ROOM_ID,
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

        # meta (useful later for signal charts)
        meta = {
            "channel": decoded.get("channel"),
            "portnum": decoded.get("portnum"),
            "rxRssi": packet.get("rxRssi"),
            "rxSnr": packet.get("rxSnr"),
            "hopLimit": packet.get("hopLimit"),
            "wantAck": packet.get("wantAck"),
        }

        post_ingest(text=str(text), src=src, dst=f"chan:{CHANNEL}", meta=meta)
        print(f"[MESH] rx {src}: {text}", flush=True)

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
            # keepalive loop; SerialInterface runs reader thread internally
            post_ingest(text=f"[agent] meshtastic agent online on {port}", src="mt:agent", dst=f"chan:{CHANNEL}",
                        meta={"note": "agent_start"})
            while True:
                # poll for outbound jobs
                try:
                    res = requests.get(f"{MCN_API}/admin/tx/next",
                                       params={"fabric": "meshtastic"},
                                       timeout=HTTP_TIMEOUT).json()
                    job = res.get("job")
                    if job:
                        txt = job.get("text", "")
                        selector = job.get("selector") or f"chan:{CHANNEL}"

                        # parse chan:n
                        ch = CHANNEL
                        if selector.startswith("chan:"):
                            try:
                                ch = int(selector.split(":", 1)[1])
                            except Exception:
                                ch = CHANNEL

                        # send over meshtastic
                        iface.sendText(txt, channelIndex=ch)
                        print(f"[MESH] tx chan:{ch}: {txt}", flush=True)

                        # ack
                        jid = job.get("job_id")
                        requests.post(f"{MCN_API}/admin/tx/{jid}/ack",
                                      json={"ok": True},
                                      timeout=HTTP_TIMEOUT)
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
