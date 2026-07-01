import os
import time
from pathlib import Path

LOG_PATH = Path.home() / ".claude" / "claude-lights.log"


def log(msg: str) -> None:
    """Append a timestamped diagnostic line. Best-effort; never raises."""
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        line = "%s pid=%d %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), os.getpid(), msg)
        with open(LOG_PATH, "a") as f:
            f.write(line)
    except Exception:
        pass
