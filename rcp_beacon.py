import time
import os
import RNS
import cbor2
from collections import deque

APP_NAME = "rcp"
ASPECT  = "peer"
LOCAL_NODE_HEX = os.environ.get("RCP_NODE_HEX") or "4a87a994ab8f9d2352a413504ef61c4a4066e90e1b93dbe2c97aa3ec573b987b"
ANNOUNCE_EVERY_SEC = 20

# Keep the last N peer dest_hashes we heard
HEARD = deque(maxlen=64)

class HeardAnnounceHandler:
    def __init__(self, my_dest_hash: bytes):
        self.aspect_filter = "rcp.peer"
        self.my_dest_hash = my_dest_hash

    def received_announce(self, destination_hash, announced_identity, app_data, *args, **kwargs):
        # Don't record ourselves
        if destination_hash == self.my_dest_hash:
            return
        HEARD.append(destination_hash)

def main():
    RNS.Reticulum()
    ident = RNS.Identity()
    dest = RNS.Destination(ident, RNS.Destination.IN, RNS.Destination.SINGLE, APP_NAME, ASPECT)

    my_dest_hash = dest.hash
    handler = HeardAnnounceHandler(my_dest_hash)
    RNS.Transport.register_announce_handler(handler)

    node_id = bytes.fromhex(LOCAL_NODE_HEX)

    while True:
        # RCP2 = node_id + neighbor dest hashes (best-effort)
        neighbors = list(dict.fromkeys(list(HEARD)))[:32]  # unique, cap 32
        payload = cbor2.dumps({"n": neighbors}, canonical=True)

        app_data = b"RCP2" + node_id + payload

        dest.announce(app_data=app_data)
        time.sleep(ANNOUNCE_EVERY_SEC)

if __name__ == "__main__":
    main()