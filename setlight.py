#!/usr/bin/env python3
"""Hook entry: record this session's state and ensure the daemon is running.

Usage: setlight.py <busy|done|notify|end>

Reads the hook JSON from stdin for session_id (and the notification message).
Does NO device I/O — the daemon (lightsd.py) owns the panel. Always exits 0.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from claude_lights import store, daemon
from claude_lights.log import log

LIGHTSD = Path(__file__).resolve().parent / "lightsd.py"


def _payload() -> dict:
    try:
        if sys.stdin.isatty():
            return {}
        return json.loads(sys.stdin.read() or "{}")
    except Exception:
        return {}


def _session_id(payload: dict) -> str:
    return payload.get("session_id") or ("manual-%d" % os.getppid())


def _is_permission(message) -> bool:
    return "permission" in (message or "").lower()


def _ps_parent(pid):
    """Return (ppid, command) for pid, or None. Uses ps (macOS/Linux)."""
    try:
        out = subprocess.run(
            ["ps", "-o", "ppid=,comm=", "-p", str(pid)],
            capture_output=True, text=True, timeout=1,
        ).stdout.strip()
        if not out:
            return None
        parts = out.split(None, 1)
        return (int(parts[0]), parts[1] if len(parts) > 1 else "")
    except Exception:
        return None


def _walk_to_claude(start_pid, parent_info):
    """Walk up the process tree from start_pid to the `claude` process pid.

    parent_info(pid) -> (ppid, command) or None. Returns the pid whose command
    contains 'claude', else None. Cycle- and missing-safe.
    """
    pid = start_pid
    seen = set()
    while pid and pid > 1 and pid not in seen:
        seen.add(pid)
        info = parent_info(pid)
        if info is None:
            return None
        ppid, comm = info
        if "claude" in (comm or "").lower():
            return pid
        pid = ppid
    return None


def _session_pid() -> int:
    """The stable Claude Code process pid for this session.

    os.getppid() is the transient hook runner (often a shell/worker that dies
    right after), which makes liveness pruning unreliable. Walk up to the real
    `claude` process instead; fall back to getppid() if not found.
    """
    found = _walk_to_claude(os.getpid(), _ps_parent)
    return found if found is not None else os.getppid()


def ensure_daemon() -> None:
    if daemon.daemon_alive():
        return
    subprocess.Popen(
        [sys.executable, str(LIGHTSD)],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    log("setlight spawned lightsd")


def main(argv) -> int:
    try:
        if not argv:
            return 0
        cmd = argv[0]
        payload = _payload()
        sid = _session_id(payload)

        if cmd == "end":
            store.clear(sid)
            log("setlight end sid=%s" % sid)
            return 0

        if cmd == "notify":
            if not _is_permission(payload.get("message", "")):
                return 0
            state = "waiting"
        elif cmd in ("busy", "done", "waiting"):
            state = cmd
        else:
            return 0

        store.set_state(sid, state, _session_pid(), int(time.time()))
        log("setlight sid=%s state=%s" % (sid, state))
        ensure_daemon()
    except Exception as e:
        log("setlight ERROR: %r" % (e,))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
