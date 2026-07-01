import fcntl
import os
from pathlib import Path

from . import store, config as cfgmod, breather
from .log import log

BASE = Path.home() / ".claude" / "claude-lights"
LOCK_PATH = BASE / "daemon.lock"
PIDFILE = BASE / "daemon.pid"


def panel_color(cfg, states):
    key = store.aggregate(states) or "idle"
    return cfgmod.color_for_state(cfg, key)


def daemon_alive(pidfile=PIDFILE) -> bool:
    try:
        pid = int(Path(pidfile).read_text().strip())
        os.kill(pid, 0)
        return True
    except (FileNotFoundError, ValueError, ProcessLookupError):
        return False
    except PermissionError:
        return True


def acquire_singleton(lock_path=LOCK_PATH):
    Path(lock_path).parent.mkdir(parents=True, exist_ok=True)
    fd = open(lock_path, "w")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fd.close()
        return None
    return fd


def run(cfg, *, read_states, set_color, now, sleep, should_stop) -> None:
    t = cfgmod.timing(cfg)
    breathe_on = cfgmod.breathing_enabled(cfg)
    start = now()
    last_color = None
    last_sent = None
    empty_since = None
    while not should_stop():
        states = read_states()
        color = panel_color(cfg, states)
        if breathe_on:
            # breathing writes every tick, so it self-heals any desync inherently
            pct = breather.brightness_at(
                now() - start, t["breathe_period_s"], t["breathe_min_pct"], t["breathe_max_pct"])
            set_color(color, pct)
        else:
            # re-assert on change, OR periodically (keepalive) to self-heal any
            # drift between the daemon's last_color and the panel's real state.
            changed = color != last_color
            stale = last_sent is None or (now() - last_sent) >= t["resend_s"]
            if changed or stale:
                if changed:
                    log("daemon APPLY color=%s states=%s (was %s)" % (color, states, last_color))
                set_color(color, 100)
                last_color = color
                last_sent = now()
        if states:
            empty_since = None
        else:
            if empty_since is None:
                empty_since = now()
            elif now() - empty_since > t["idle_shutdown_s"]:
                if cfgmod.idle_off(cfg):
                    set_color(None)
                return
        sleep(t["poll_s"])
