import colorsys
import time

import tinytuya

from .config import panels, timing
from .log import log

# Colour mode reaches all tiles; type-B HSV scaled 0-1000. We set DPS directly
# because tinytuya's high-level helpers mis-detect this device's capabilities.
DP_WORK_MODE = "21"
DP_COLOUR = "24"
V_MAX = 1000


def _hsv_hex_v(rgb, brightness_pct: float) -> str:
    """RGB 0-255 -> Tuya type-B colour_data hex, value overridden by percent."""
    r, g, b = rgb
    h, s, _ = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    v = max(0, min(V_MAX, round(brightness_pct / 100 * V_MAX)))
    return "{:04x}{:04x}{:04x}".format(round(h * 360), round(s * V_MAX), v)


def open_all(config: dict) -> list:
    """Open one persistent BulbDevice per panel; skip any that fail to open."""
    t = timing(config)
    bulbs = []
    for p in panels(config):
        try:
            d = tinytuya.BulbDevice(p["id"], p["ip"], p["local_key"])
            d.set_version(float(p.get("version", 3.3)))
            d.set_socketTimeout(t["timeout_s"])
            d.set_socketRetryLimit(1)
            d.set_socketPersistent(True)
            bulbs.append(d)
        except Exception as e:
            log("open_all FAILED ip=%s: %r" % (p.get("ip"), e))
    return bulbs


def turn_on(bulbs: list) -> None:
    for b in bulbs:
        try:
            b.turn_on()
        except Exception as e:
            log("turn_on FAILED: %r" % (e,))


def turn_off(bulbs: list) -> None:
    for b in bulbs:
        try:
            b.turn_off()
        except Exception as e:
            log("turn_off FAILED: %r" % (e,))


def set_frame(bulbs: list, rgb, brightness_pct: float) -> None:
    payload = {DP_WORK_MODE: "colour", DP_COLOUR: _hsv_hex_v(rgb, brightness_pct)}
    for b in bulbs:
        try:
            t0 = time.monotonic()
            res = b.set_multiple_values(payload)
            dt = time.monotonic() - t0
            # tinytuya often RETURNS an error dict rather than raising.
            if isinstance(res, dict) and res.get("Error"):
                log("set_frame REJECTED (%.2fs) rgb=%s pct=%s -> %r" % (dt, rgb, brightness_pct, res))
            elif dt > 0.5:
                log("set_frame SLOW %.2fs rgb=%s pct=%s" % (dt, rgb, brightness_pct))
        except Exception as e:
            log("set_frame FAILED: %r" % (e,))
