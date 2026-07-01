#!/usr/bin/env python3
"""Singleton daemon: owns the panel and shows the cross-session aggregate state."""
import os
import sys
import time

from claude_lights import config, panel, store, daemon
from claude_lights.log import log


def main() -> int:
    lock = daemon.acquire_singleton()
    if lock is None:
        return 0  # another daemon already owns the panel
    try:
        daemon.PIDFILE.write_text(str(os.getpid()))
        cfg = config.load_config()
        bulbs = panel.open_all(cfg)
        panel.turn_on(bulbs)
        log("lightsd start pid=%d opened=%d panel(s)" % (os.getpid(), len(bulbs)))

        def set_color(rgb, pct=100):
            if rgb is None:
                panel.turn_off(bulbs)
            else:
                panel.set_frame(bulbs, rgb, pct)

        daemon.run(
            cfg,
            read_states=lambda: [e["state"] for e in store.read_live()],
            set_color=set_color,
            now=time.time,
            sleep=time.sleep,
            should_stop=lambda: False,
        )
    except Exception as e:
        log("lightsd ERROR: %r" % (e,))
    finally:
        try:
            daemon.PIDFILE.unlink()
        except FileNotFoundError:
            pass
        log("lightsd exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
