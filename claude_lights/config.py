import json
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "claude-lights.json"

DEFAULT_TIMING = {
    "timeout_s": 2,
    "green_flash_s": 3,
    "breathe_period_s": 6,
    "breathe_min_pct": 4,
    "breathe_max_pct": 55,
    "breathe_step_s": 0.25,
    "poll_s": 0.25,
    "idle_shutdown_s": 180,
    "resend_s": 3,
}


def load_config(path=DEFAULT_CONFIG_PATH) -> dict:
    return json.loads(Path(path).read_text())


def panels(config: dict) -> list:
    return list(config.get("panels", []))


def color_for_state(config: dict, state: str):
    colors = config.get("colors", {})
    rgb = colors.get(state)
    if rgb is None:
        return (255, 255, 255)
    return tuple(rgb)


def timing(config: dict) -> dict:
    merged = dict(DEFAULT_TIMING)
    merged.update(config.get("timing", {}))
    return merged


def breathing_enabled(config: dict) -> bool:
    return bool(config.get("breathe", False))


def idle_off(config: dict) -> bool:
    return bool(config.get("idle_off", False))
