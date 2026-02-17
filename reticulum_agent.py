import time
import json
import sqlite3
from xml.sax import handler
import RNS
import cbor2

DB_PATH = "mcn.db"
POLL_SEC = 3

LOCAL_NODE_HEX = "2c1dbad27c2a80fac10e29e8f99a9f151b0f19a192b40619dac7fb62e7ff0eb5"

class McnPeerAnnounceHandler:
    def __init__(self, db):
        self.db = db
        self.aspect_filter = "mcn.peer"

    def received_announce(self, destination_hash, announced_identity, app_data, *args, **kwargs):
        try:
            if not app_data or len(app_data) < 4 + 32:
                return

            ver = app_data[:4]
            if ver not in (b"MCN1", b"MCN2"):
                return

            node_id = app_data[4:36]
            now = int(time.time())

            # Route hints (best-effort)
            hops = None
            via_iface = None
            next_hop = None

            try:
                hops = int(RNS.Transport.hops_to(destination_hash))
            except Exception:
                pass

            try:
                iface = RNS.Transport.next_hop_interface(destination_hash)
                if iface is not None:
                    via_iface = getattr(iface, "name", None) or iface.__class__.__name__
            except Exception:
                pass

            try:
                nh = RNS.Transport.next_hop(destination_hash)
                if nh is not None:
                    next_hop = nh
            except Exception:
                pass

            # Always store the binding dest_hash -> node_id
            upsert_peer_mapping(self.db, destination_hash, node_id, now, hops, via_iface, next_hop)
            upsert_mcn_node(self.db, node_id, state="online")

            # Mark transport seen
            upsert_transport(
                self.db, node_id,
                transport="reticulum",
                status="up",
                hop_count=hops,
                meta={"dest": destination_hash.hex(), "via": via_iface},
                source="observed",
            )

            # If MCN2, parse neighbors and write peer-to-peer edges
            if ver == b"MCN2" and len(app_data) > 36:
                try:
                    payload = cbor2.loads(app_data[36:])
                    neigh = payload.get("n") if isinstance(payload, dict) else None
                    if isinstance(neigh, list):
                        # Dedup + cap for safety
                        seen = set()
                        for dh in neigh[:64]:
                            if not isinstance(dh, (bytes, bytearray)):
                                continue
                            dh = bytes(dh)
                            if dh in seen:
                                continue
                            seen.add(dh)

                            # Resolve neighbor dest_hash -> neighbor node_id (if known)
                            nb_node_id = resolve_node_id_by_dest(self.db, dh)
                            if nb_node_id is None:
                                continue
                            if nb_node_id == node_id:
                                continue
                            # Write directed edge node_id -> nb_node_id
                            upsert_rns_adj(self.db, node_id, nb_node_id, now, hops=hops, source="observed")

                            #Mirror edge for undirected topology + easier path reasoning later
                            upsert_rns_adj(self.db, nb_node_id, node_id, now, hops=hops, source="observed")
                except Exception:
                    # ignore malformed payload
                    pass

            print(
                f"[MCN] peer announce: v={ver.decode()} node={node_id.hex()[:8]}.. dest={destination_hash.hex()[:8]}.. hops={hops} via={via_iface}",
                flush=True
            )

        except Exception:
            return

def upsert_transport(db, node_id, transport, status,
                     quality=None, latency_ms=None, hop_count=None, meta=None, source="observed"):
    now = int(time.time())
    try:
        meta_json = "{}" if meta is None else json.dumps(meta, separators=(",", ":"), ensure_ascii=False)
    except Exception:
        meta_json = json.dumps({"meta_error": "non_json_meta"}, separators=(",", ":"), ensure_ascii=False)

    db.execute("""
      INSERT INTO mcn_transport_last
        (node_id, transport, status, quality, latency_ms, hop_count, last_seen_ts, meta_json, source)
      VALUES (?,?,?,?,?,?,?,?,?)
      ON CONFLICT(node_id, transport)
      DO UPDATE SET
        status=excluded.status,
        quality=excluded.quality,
        latency_ms=excluded.latency_ms,
        hop_count=excluded.hop_count,
        last_seen_ts=excluded.last_seen_ts,
        meta_json=excluded.meta_json,
        source=excluded.source
    """, (node_id, transport, status, quality, latency_ms, hop_count, now, meta_json, source))
    db.commit()

def classify_transport(iface_name: str) -> str:
    n = (iface_name or "").lower()
    if "rnode" in n or "lora" in n or "sx" in n:
        return "lora"
    if "serial" in n or "uart" in n:
        return "serial"
    if "tcp" in n or "udp" in n:
        return "wan"
    if "auto" in n or "wifi" in n or "wlan" in n:
        return "wifi_direct"
    return "other"

def iface_is_up(iface) -> bool:
    # Reticulum interfaces vary; try common attributes safely
    for attr in ("online", "connected", "enabled"):
        if hasattr(iface, attr):
            try:
                return bool(getattr(iface, attr))
            except Exception:
                pass
    return False

def upsert_peer_mapping(db, dest_hash, node_id, now_ts, hops, via_iface, next_hop):
    db.execute("""
      INSERT INTO mcn_rns_peer(dest_hash, node_id, last_seen_ts, hops, via_iface, next_hop)
      VALUES(?,?,?,?,?,?)
      ON CONFLICT(dest_hash) DO UPDATE SET
        node_id=excluded.node_id,
        last_seen_ts=excluded.last_seen_ts,
        hops=excluded.hops,
        via_iface=excluded.via_iface,
        next_hop=excluded.next_hop
    """, (dest_hash, node_id, now_ts, hops, via_iface, next_hop))
    db.commit()

def resolve_node_id_by_dest(db, dest_hash: bytes):
    row = db.execute(
        "SELECT node_id FROM mcn_rns_peer WHERE dest_hash=?",
        (dest_hash,),
    ).fetchone()
    return row[0] if row else None

def upsert_rns_adj(db, a_node_id: bytes, b_node_id: bytes, now_ts: int, *, hops=None, quality=None, source="observed"):
    db.execute("""
      INSERT INTO mcn_rns_adj(a_node_id, b_node_id, last_seen_ts, quality, hops, source)
      VALUES(?,?,?,?,?,?)
      ON CONFLICT(a_node_id, b_node_id) DO UPDATE SET
        last_seen_ts=excluded.last_seen_ts,
        quality=excluded.quality,
        hops=excluded.hops,
        source=excluded.source
    """, (a_node_id, b_node_id, now_ts, quality, hops, source))
    db.commit()

def main():
    print("[MCN] Starting Reticulum agent", flush=True)

    RNS.Reticulum()
    print("[MCN] Reticulum initialised", flush=True)

    db = sqlite3.connect(DB_PATH, check_same_thread=False)
    handler = McnPeerAnnounceHandler(db)
    RNS.Transport.register_announce_handler(handler)
    print("[MCN] announce handler registered for mcn.peer", flush=True)
    db.execute("PRAGMA journal_mode=WAL;")
    db.execute("PRAGMA synchronous=NORMAL;")

    local_node_id = bytes.fromhex(LOCAL_NODE_HEX)

    print("[MCN] Entering main loop", flush=True)

    while True:
        try:
            ifaces = list(getattr(RNS.Transport, "interfaces", []) or [])
            upsert_mcn_node(db, local_node_id, state="online")

            print(f"[MCN] tick: interfaces={len(ifaces)}", flush=True)

            if not ifaces:
                upsert_transport(
                    db, local_node_id,
                    transport="other",
                    status="up",
                    meta={"note": "agent_alive_no_interfaces"},
                    source="observed",
                )
            else:
                for iface in ifaces:
                    name = getattr(iface, "name", None) or iface.__class__.__name__
                    transport = classify_transport(name)
                    up = iface_is_up(iface)
                    status = "up" if up else "down"

                    print(f"  - {name} => {transport}:{status}", flush=True)

                    upsert_transport(
                        db, local_node_id,
                        transport=transport,
                        status=status,
                        meta={"iface": name, "class": iface.__class__.__name__},
                        source="observed",
                    )

        except Exception as e:
            try:
                msg = f"{type(e).__name__}: {str(e)}"
            except Exception:
                msg = f"{type(e).__name__}"
            print("[MCN] ERROR:", msg, flush=True)
            import traceback
            traceback.print_exc()
            time.sleep(1)

        time.sleep(POLL_SEC)

def upsert_mcn_node(db, node_id, state="online"):
    now = int(time.time())
    db.execute("""
      INSERT INTO mcn_node(
        node_id, first_seen_ts, last_seen_ts, last_state, updated_ts
      )
      VALUES(?, ?, ?, ?, ?)
      ON CONFLICT(node_id) DO UPDATE SET
        last_seen_ts=excluded.last_seen_ts,
        last_state=excluded.last_state,
        updated_ts=excluded.updated_ts
    """, (node_id, now, now, state, now))
    db.commit()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("[MCN] stopped (ctrl-c)", flush=True)
    except Exception as e:
        print("[MCN] FATAL:", repr(e), flush=True)
        raise
