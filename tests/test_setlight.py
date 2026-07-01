import io
import json
from unittest.mock import patch

import setlight

PERM = json.dumps({"session_id": "S1", "message": "Permission required to execute: Bash command"})
IDLE = json.dumps({"session_id": "S1", "message": "Claude Code is idle."})
BUSY = json.dumps({"session_id": "S1", "message": ""})


def _stdin(s):
    f = io.StringIO(s)
    f.isatty = lambda: False
    return f


def test_busy_writes_state_and_ensures_daemon():
    with patch.object(setlight.sys, "stdin", _stdin(BUSY)), \
         patch.object(setlight, "_session_pid", return_value=999), \
         patch.object(setlight.store, "set_state") as setst, \
         patch.object(setlight, "ensure_daemon") as ensure:
        assert setlight.main(["busy"]) == 0
    args = setst.call_args.args
    assert args[0] == "S1" and args[1] == "busy" and args[2] == 999  # sid, state, stable pid
    ensure.assert_called_once()


def test_notify_permission_writes_waiting():
    with patch.object(setlight.sys, "stdin", _stdin(PERM)), \
         patch.object(setlight, "_session_pid", return_value=999), \
         patch.object(setlight.store, "set_state") as setst, \
         patch.object(setlight, "ensure_daemon"):
        setlight.main(["notify"])
    assert setst.call_args.args[1] == "waiting"


def test_notify_idle_writes_nothing():
    with patch.object(setlight.sys, "stdin", _stdin(IDLE)), \
         patch.object(setlight.store, "set_state") as setst, \
         patch.object(setlight, "ensure_daemon") as ensure:
        setlight.main(["notify"])
    setst.assert_not_called()
    ensure.assert_not_called()


def test_end_clears_session():
    with patch.object(setlight.sys, "stdin", _stdin(BUSY)), \
         patch.object(setlight.store, "clear") as clr:
        setlight.main(["end"])
    clr.assert_called_once_with("S1")


def test_manual_no_stdin_uses_fallback_session_id():
    tty = io.StringIO("")
    tty.isatty = lambda: True
    with patch.object(setlight.sys, "stdin", tty), \
         patch.object(setlight, "_session_pid", return_value=999), \
         patch.object(setlight.store, "set_state") as setst, \
         patch.object(setlight, "ensure_daemon"):
        setlight.main(["busy"])
    assert setst.call_args.args[0].startswith("manual-")


def test_ensure_daemon_spawns_only_when_none_running():
    with patch.object(setlight.daemon, "daemon_alive", return_value=True), \
         patch.object(setlight.subprocess, "Popen") as popen:
        setlight.ensure_daemon()
    popen.assert_not_called()
    with patch.object(setlight.daemon, "daemon_alive", return_value=False), \
         patch.object(setlight.subprocess, "Popen") as popen:
        setlight.ensure_daemon()
    popen.assert_called_once()
    assert popen.call_args.args[0][-1] == str(setlight.LIGHTSD)


def test_no_args_returns_zero():
    assert setlight.main([]) == 0


# --- stable session pid via process-tree walk ---

def test_walk_to_claude_finds_ancestor():
    # tree: setlight(100) -> worker(90) -> claude(50) -> launchd(1)
    tree = {100: (90, "python3.14"), 90: (50, "node"), 50: (1, "claude"), 1: (0, "launchd")}
    assert setlight._walk_to_claude(100, lambda p: tree.get(p)) == 50


def test_walk_to_claude_direct_parent():
    tree = {100: (50, "python3.14"), 50: (1, "claude")}
    assert setlight._walk_to_claude(100, lambda p: tree.get(p)) == 50


def test_walk_to_claude_none_when_no_claude():
    tree = {100: (90, "python3.14"), 90: (1, "zsh"), 1: (0, "launchd")}
    assert setlight._walk_to_claude(100, lambda p: tree.get(p)) is None


def test_walk_to_claude_survives_cycle_and_missing():
    tree = {100: (100, "python")}  # self-parent cycle
    assert setlight._walk_to_claude(100, lambda p: tree.get(p)) is None
    assert setlight._walk_to_claude(7, lambda p: None) is None  # unknown pid


def test_session_pid_falls_back_to_getppid_when_no_claude():
    with patch.object(setlight, "_walk_to_claude", return_value=None), \
         patch.object(setlight.os, "getppid", return_value=4321):
        assert setlight._session_pid() == 4321
