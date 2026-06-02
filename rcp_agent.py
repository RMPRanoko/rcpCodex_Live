#!/usr/bin/env python3
"""
rcpAgent — RemappedProtocol radio bridge.
Connects USB Meshtastic and Meshcore radios to a hosted rcpCodex instance.

Place rcp_agent.env in the same directory (download from your portal dashboard).
Run:  py -3.11 rcpAgent.py   or double-click install_and_run.bat on Windows.
"""
import asyncio
import logging
import os
import queue
import sys
import threading
import time

# ── Load rcp_agent.env before importing agents (they read env vars at module level)
_env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rcp_agent.env")
if os.path.exists(_env_file):
    with open(_env_file) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

# ── Thread-safe queues — agents put items here; GUI reads on main thread only
_log_queue: queue.Queue = queue.Queue(maxsize=2000)
_status: dict = {"mesh": "waiting", "mc": "waiting"}
_last_hb: dict = {"mesh": 0.0, "mc": 0.0}  # last heartbeat timestamp per fabric


# ── Stdout/stderr redirect — queues text, never touches tkinter directly
class _QueueWriter:
    def __init__(self, real, is_err: bool = False):
        self._real = real
        self._is_err = is_err

    def write(self, text: str):
        if not text:
            return
        try:
            self._real.write(text)
            self._real.flush()
        except Exception:
            pass
        try:
            _log_queue.put_nowait(("err" if self._is_err else "raw", text))
        except queue.Full:
            pass

    def flush(self):
        try:
            self._real.flush()
        except Exception:
            pass

    def isatty(self):
        return False


# ── Logging handler — routes log records into the queue
class _QueueHandler(logging.Handler):
    def emit(self, record: logging.LogRecord):
        try:
            msg = self.format(record)
            tag = "err" if record.levelno >= logging.ERROR else "mc"
            _log_queue.put_nowait((tag, msg + "\n"))
        except Exception:
            pass


def _install_redirects():
    sys.stdout = _QueueWriter(sys.__stdout__)
    sys.stderr = _QueueWriter(sys.__stderr__, is_err=True)
    root_logger = logging.getLogger()
    # Ensure INFO records reach our handler — root defaults to WARNING
    root_logger.setLevel(logging.INFO)
    if not any(isinstance(h, _QueueHandler) for h in root_logger.handlers):
        h = _QueueHandler()
        h.setFormatter(logging.Formatter("%(name)s:%(message)s"))
        root_logger.addHandler(h)


def _update_status_from_line(text: str):
    tl = text.lower()
    now = time.time()

    # ── Meshtastic ─────────────────────────────────────────────────────
    if "[mesh]" in tl:
        if ("gateway registered" in tl or "directory push ok" in tl
                or "radio config report http 200" in tl or "directory push: nodes" in tl):
            _status["mesh"] = "connected"
            _last_hb["mesh"] = now
        elif "connecting to" in tl:
            _status["mesh"] = "connecting"
        elif "disconnected" in tl or "no serial port" in tl or "will retry" in tl:
            _status["mesh"] = "waiting"
        elif "error:" in tl or "serialexception" in tl:
            _status["mesh"] = "error"

    # ── Meshcore — only mc_agent logger lines (not meshcore library noise) ──
    if "mc_agent:" in tl:
        # Positive signals — any of these mean the agent is alive and connected
        if ("heartbeat -> ok" in tl or "mc_agent:connected" in tl
                or "http 200" in tl or "contacts loaded" in tl
                or "pushed" in tl or "config push" in tl):
            _status["mc"] = "connected"
            _last_hb["mc"] = now
        elif "connecting to" in tl:
            _status["mc"] = "connecting"
        # Only clear connected state on explicit disconnect signals
        elif "no serial port found" in tl or "reconnecting in" in tl:
            _status["mc"] = "waiting"
        elif "agent error:" in tl:
            _status["mc"] = "error"


def _run_meshtastic():
    # Delay so Meshcore has time to detect and claim its port first.
    # Without this, both agents race to auto-detect the same COM port.
    time.sleep(5)
    import meshtastic_agent
    try:
        meshtastic_agent.main()
    except Exception as exc:
        print(f"[rcpAgent] meshtastic thread exited: {exc}", flush=True)


def _run_meshcore():
    import meshcore_agent
    try:
        asyncio.run(meshcore_agent.main())
    except Exception as exc:
        print(f"[rcpAgent] meshcore thread exited: {exc}", flush=True)


def _start_agents():
    rcp_api = os.environ.get("RCP_API", "")
    if not rcp_api:
        print("[rcpAgent] ERROR: RCP_API not set in rcp_agent.env", flush=True)
        return
    print(f"[rcpAgent] Connecting to {rcp_api}", flush=True)
    threading.Thread(target=_run_meshtastic, daemon=True, name="meshtastic").start()
    print("[rcpAgent] Meshtastic agent started", flush=True)
    threading.Thread(target=_run_meshcore, daemon=True, name="meshcore").start()
    print("[rcpAgent] Meshcore agent started", flush=True)


# ── GUI ──────────────────────────────────────────────────────────────────────

def _launch_gui():
    import tkinter as tk
    from tkinter.scrolledtext import ScrolledText

    BG      = "#0f0f1a"
    BAR_BG  = "#16213e"
    LOG_BG  = "#0a0a14"
    C_WAIT  = "#4a4a6a"
    C_CONN  = "#00cc88"
    C_CONN2 = "#22cc55"
    C_CNCT  = "#f59e0b"
    C_ERR   = "#ef4444"
    C_MESH  = "#60a5fa"
    C_MC    = "#86efac"
    C_SYS   = "#fbbf24"

    root = tk.Tk()
    root.title("rcpAgent — RemappedProtocol")
    root.configure(bg=BG)
    root.minsize(700, 460)
    root.geometry("820x540")

    # Minimize the console window on Windows (not hide — so errors are still accessible)
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
    except Exception:
        pass

    # ── Header
    hdr = tk.Frame(root, bg=BAR_BG, pady=7)
    hdr.pack(fill=tk.X)
    tk.Label(hdr, text="rcpAgent", font=("Consolas", 13, "bold"),
             fg=C_CONN, bg=BAR_BG).pack(side=tk.LEFT, padx=14)
    rcp_api_lbl = os.environ.get("RCP_API", "not configured")
    tk.Label(hdr, text=f"→  {rcp_api_lbl}", font=("Consolas", 9),
             fg="#5577aa", bg=BAR_BG).pack(side=tk.LEFT)

    # ── Status row
    pill_row = tk.Frame(root, bg=BG, pady=8, padx=12)
    pill_row.pack(fill=tk.X)

    def _make_pill(parent, text, bg):
        f = tk.Frame(parent, bg=bg, padx=10, pady=5)
        lbl = tk.Label(f, text=text, font=("Consolas", 10, "bold"), fg=BG, bg=bg)
        lbl.pack()
        f.pack(side=tk.LEFT, padx=(0, 8))
        return f, lbl

    mesh_frame, mesh_lbl = _make_pill(pill_row, "MESHTASTIC  ○  WAITING", C_WAIT)
    mc_frame,   mc_lbl   = _make_pill(pill_row, "MESHCORE  ○  WAITING",   C_WAIT)

    # ── Buttons
    btn_row = tk.Frame(root, bg=BG, padx=12)
    btn_row.pack(fill=tk.X)

    def _restart():
        try:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except Exception as e:
            print(f"[rcpAgent] restart failed: {e}", flush=True)

    def _shutdown():
        root.destroy()
        os._exit(0)

    tk.Button(btn_row, text="↺  Restart", font=("Consolas", 9),
              bg="#223355", fg="#aaccff", relief=tk.FLAT, padx=10, pady=4,
              command=_restart).pack(side=tk.LEFT, padx=(0, 6))
    tk.Button(btn_row, text="✕  Stop",    font=("Consolas", 9),
              bg="#3a1111", fg="#ffaaaa", relief=tk.FLAT, padx=10, pady=4,
              command=_shutdown).pack(side=tk.LEFT)

    # ── Log area
    log_outer = tk.Frame(root, bg=BG, padx=8, pady=4)
    log_outer.pack(fill=tk.BOTH, expand=True)

    log = ScrolledText(log_outer, bg=LOG_BG, fg="#aabbcc",
                       font=("Consolas", 9), wrap=tk.WORD,
                       insertbackground=C_CONN, selectbackground="#223355",
                       relief=tk.FLAT, borderwidth=0, state=tk.DISABLED)
    log.pack(fill=tk.BOTH, expand=True)
    log.tag_config("mesh", foreground=C_MESH)
    log.tag_config("mc",   foreground=C_MC)
    log.tag_config("sys",  foreground=C_SYS)
    log.tag_config("err",  foreground=C_ERR)

    _MAX_LINES = 1000

    def _append(text: str, tag: str | None):
        log.configure(state=tk.NORMAL)
        log.insert(tk.END, text, tag or "")
        # Trim to keep memory bounded
        line_count = int(log.index(tk.END).split(".")[0])
        if line_count > _MAX_LINES + 100:
            log.delete("1.0", f"{line_count - _MAX_LINES}.0")
        log.see(tk.END)
        log.configure(state=tk.DISABLED)

    # ── Queue drain — runs on main thread via root.after
    def _drain():
        processed = 0
        while processed < 50:  # batch up to 50 items per tick
            try:
                tag_hint, text = _log_queue.get_nowait()
            except queue.Empty:
                break
            processed += 1
            _update_status_from_line(text)
            tl = text.lower()
            if "[mesh]" in tl:
                tag = "mesh"
            elif "mc_agent" in tl:
                tag = "mc"
            elif "[rcpagent]" in tl:
                tag = "sys"
            elif tag_hint == "err":
                tag = "err"
            else:
                tag = None
            _append(text, tag)
        root.after(80, _drain)

    # ── Status pill updater
    _STATUS_CFG = {
        "waiting":    (C_WAIT,  "○  WAITING"),
        "connecting": (C_CNCT,  "◌  CONNECTING"),
        "connected":  (C_CONN,  "●  CONNECTED"),
        "error":      (C_ERR,   "✕  ERROR"),
    }

    def _refresh_pills():
        now_p = time.time()
        # If heartbeat seen within 90s, keep showing connected even during quiet gaps
        ms  = _status["mesh"] if (now_p - _last_hb["mesh"] > 90 or _status["mesh"] != "connected") else "connected"
        mcs = _status["mc"]   if (now_p - _last_hb["mc"]   > 90 or _status["mc"]   != "connected") else "connected"
        mc_bg, ms_txt = _STATUS_CFG.get(ms,  (C_WAIT, "○  WAITING"))
        cc_bg, mcs_txt = _STATUS_CFG.get(mcs, (C_WAIT, "○  WAITING"))
        mesh_lbl.config(text=f"MESHTASTIC  {ms_txt}", bg=mc_bg,  fg=BG)
        mesh_frame.config(bg=mc_bg)
        mc_lbl.config(text=f"MESHCORE  {mcs_txt}",   bg=cc_bg, fg=BG)
        mc_frame.config(bg=cc_bg)
        root.after(600, _refresh_pills)

    # ── Install redirects and start agents AFTER mainloop is entering
    def _on_start():
        _install_redirects()
        _start_agents()
        _drain()
        _refresh_pills()

    root.after(100, _on_start)
    root.protocol("WM_DELETE_WINDOW", _shutdown)
    root.mainloop()


def _launch_terminal():
    """Fallback when tkinter is unavailable."""
    if not os.environ.get("RCP_API"):
        print("[rcpAgent] ERROR: RCP_API not set in rcp_agent.env", flush=True)
        sys.exit(1)
    _start_agents()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[rcpAgent] Shutting down.", flush=True)
        sys.exit(0)


if __name__ == "__main__":
    try:
        import tkinter  # noqa — check availability before launching
        _launch_gui()
    except ImportError:
        print("[rcpAgent] tkinter not available — running in terminal mode.", flush=True)
        _launch_terminal()
    except Exception as exc:
        print(f"[rcpAgent] GUI error ({exc}) — running in terminal mode.", flush=True)
        import traceback; traceback.print_exc()
        _launch_terminal()
