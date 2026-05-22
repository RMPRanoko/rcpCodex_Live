#!/usr/bin/env python3
"""
rcpAgent — connects local USB radios to a hosted rcpCodex instance.

Place rcp_agent.env in the same directory and fill in your values:

  RCP_API=https://yourslug.rcp.remappedprotocol.org
  RCP_AGENT_KEY=rcp_xxxxxxxxxxxxxxxx
  RCP_MESH_PORT=COM3        # Meshtastic port. Windows: COM3 / Mac: /dev/cu.usbmodem... / Linux: /dev/ttyACM0
                            # Leave blank to auto-detect (Linux/Mac only)
  RCP_MC_PORT=COM4          # Meshcore port. Leave blank to skip Meshcore.

Then run:  python rcpAgent.py

Both Meshtastic and Meshcore agents run concurrently. Ctrl-C to stop.
"""
import asyncio
import os
import sys
import threading
import time

# Load config from rcp_agent.env before importing agents (they read env vars at module level)
_env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rcp_agent.env")
if os.path.exists(_env_file):
    with open(_env_file) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
else:
    print(f"[rcpAgent] Warning: {_env_file} not found — using environment variables only", flush=True)


def _run_meshtastic() -> None:
    import meshtastic_agent
    try:
        meshtastic_agent.main()
    except Exception as exc:
        print(f"[rcpAgent] meshtastic thread exited: {exc}", flush=True)


def _run_meshcore() -> None:
    import meshcore_agent
    try:
        asyncio.run(meshcore_agent.main())
    except Exception as exc:
        print(f"[rcpAgent] meshcore thread exited: {exc}", flush=True)


if __name__ == "__main__":
    rcp_api = os.environ.get("RCP_API", "")
    agent_key = os.environ.get("RCP_AGENT_KEY", "")

    if not rcp_api:
        print("[rcpAgent] ERROR: RCP_API is not set. Edit rcp_agent.env and set RCP_API=https://yourslug.rcp.remappedprotocol.org", flush=True)
        sys.exit(1)
    if not agent_key:
        print("[rcpAgent] WARNING: RCP_AGENT_KEY is not set — requests may be rejected by the hosted instance.", flush=True)

    print(f"[rcpAgent] Connecting to {rcp_api}", flush=True)

    threads = []

    mesh_t = threading.Thread(target=_run_meshtastic, daemon=True, name="meshtastic")
    mesh_t.start()
    threads.append(mesh_t)
    print("[rcpAgent] Meshtastic agent started", flush=True)

    if os.environ.get("RCP_MC_PORT", "").strip():
        mc_t = threading.Thread(target=_run_meshcore, daemon=True, name="meshcore")
        mc_t.start()
        threads.append(mc_t)
        print("[rcpAgent] Meshcore agent started", flush=True)
    else:
        print("[rcpAgent] Meshcore skipped (RCP_MC_PORT not set)", flush=True)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[rcpAgent] Shutting down.", flush=True)
        sys.exit(0)
