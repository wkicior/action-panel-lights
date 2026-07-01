import json
import os
import re
from pathlib import Path

SESSIONS_DIR = Path.home() / ".claude" / "claude-lights" / "sessions"
PRIORITY = ("waiting", "busy", "done")


def _path(session_id: str, sessions_dir) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", str(session_id)) or "unknown"
    return Path(sessions_dir) / (safe + ".json")


def set_state(session_id, state, pid, ts, sessions_dir=SESSIONS_DIR) -> None:
    d = Path(sessions_dir)
    d.mkdir(parents=True, exist_ok=True)
    p = _path(session_id, d)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"state": state, "pid": int(pid), "ts": ts}))
    os.replace(tmp, p)


def clear(session_id, sessions_dir=SESSIONS_DIR) -> None:
    try:
        _path(session_id, sessions_dir).unlink()
    except FileNotFoundError:
        pass


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def read_live(sessions_dir=SESSIONS_DIR) -> list:
    d = Path(sessions_dir)
    out = []
    if not d.exists():
        return out
    for f in d.glob("*.json"):
        try:
            e = json.loads(f.read_text())
        except Exception:
            continue
        if _alive(int(e.get("pid", -1))):
            out.append(e)
        else:
            try:
                f.unlink()
            except FileNotFoundError:
                pass
    return out


def aggregate(states):
    present = set(states)
    for s in PRIORITY:
        if s in present:
            return s
    return None
