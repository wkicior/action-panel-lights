import json
from claude_lights import config


def _write(tmp_path, data):
    p = tmp_path / "devices.json"
    p.write_text(json.dumps(data))
    return p


def test_color_for_known_states(tmp_path):
    p = _write(tmp_path, {"colors": {"busy": [255, 0, 0], "waiting": [255, 170, 0], "done": [0, 255, 0]}})
    cfg = config.load_config(p)
    assert config.color_for_state(cfg, "busy") == (255, 0, 0)
    assert config.color_for_state(cfg, "waiting") == (255, 170, 0)
    assert config.color_for_state(cfg, "done") == (0, 255, 0)


def test_color_for_unknown_state_falls_back_to_white(tmp_path):
    p = _write(tmp_path, {"colors": {"busy": [255, 0, 0]}})
    cfg = config.load_config(p)
    assert config.color_for_state(cfg, "garbage") == (255, 255, 255)


def test_panels_returns_list(tmp_path):
    p = _write(tmp_path, {"panels": [{"id": "x", "ip": "1.2.3.4", "local_key": "k", "version": 3.3}]})
    cfg = config.load_config(p)
    assert config.panels(cfg) == [{"id": "x", "ip": "1.2.3.4", "local_key": "k", "version": 3.3}]


def test_timing_merges_defaults(tmp_path):
    p = _write(tmp_path, {"timing": {"timeout_s": 5}})
    cfg = config.load_config(p)
    t = config.timing(cfg)
    assert t["timeout_s"] == 5
    assert t["green_flash_s"] == 3


def test_breathing_enabled_true(tmp_path):
    p = _write(tmp_path, {"breathe": True})
    assert config.breathing_enabled(config.load_config(p)) is True


def test_breathing_enabled_false(tmp_path):
    p = _write(tmp_path, {"breathe": False})
    assert config.breathing_enabled(config.load_config(p)) is False


def test_breathing_enabled_defaults_false(tmp_path):
    p = _write(tmp_path, {})  # missing key -> solid
    assert config.breathing_enabled(config.load_config(p)) is False


def test_default_breathe_step_is_quarter_second(tmp_path):
    p = _write(tmp_path, {})
    assert config.timing(config.load_config(p))["breathe_step_s"] == 0.25


def test_default_poll_and_idle_shutdown(tmp_path):
    t = config.timing(config.load_config(_write(tmp_path, {})))
    assert t["poll_s"] == 0.25
    assert t["idle_shutdown_s"] == 180
    assert t["resend_s"] == 3


def test_idle_off_flag(tmp_path):
    assert config.idle_off(config.load_config(_write(tmp_path, {}))) is False
    assert config.idle_off(config.load_config(_write(tmp_path, {"idle_off": True}))) is True


def test_default_config_path_is_claude_lights_json():
    # Our config has its own name so the tinytuya wizard's devices.json can't
    # collide with / overwrite it.
    assert config.DEFAULT_CONFIG_PATH.name == "claude-lights.json"
