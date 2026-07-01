from unittest.mock import MagicMock, patch

from claude_lights import panel

CFG = {
    "panels": [
        {"id": "a", "ip": "1.1.1.1", "local_key": "k1", "version": 3.5},
        {"id": "b", "ip": "2.2.2.2", "local_key": "k2", "version": 3.5},
    ],
    "timing": {"timeout_s": 2},
}


def test_hsv_hex_v_red_and_white_scaled_and_clamped():
    assert panel._hsv_hex_v((255, 0, 0), 100) == "000003e803e8"      # red full
    assert panel._hsv_hex_v((255, 0, 0), 40) == "000003e80190"       # red v=400
    assert panel._hsv_hex_v((255, 255, 255), 100) == "0000000003e8"  # white full
    assert panel._hsv_hex_v((255, 255, 255), 40) == "000000000190"   # white v=400
    assert panel._hsv_hex_v((255, 0, 0), 150) == "000003e803e8"      # clamped to 1000


def test_set_frame_sets_colour_payload_on_each_bulb():
    bulbs = [MagicMock(), MagicMock()]
    panel.set_frame(bulbs, (255, 0, 0), 40)
    for b in bulbs:
        b.set_multiple_values.assert_called_once_with({"21": "colour", "24": "000003e80190"})


def test_set_frame_swallows_errors():
    good = MagicMock()
    bad = MagicMock()
    bad.set_multiple_values.side_effect = RuntimeError("unreachable")
    panel.set_frame([bad, good], (0, 255, 0), 100)  # must not raise
    good.set_multiple_values.assert_called_once_with({"21": "colour", "24": "007803e803e8"})


def test_turn_on_calls_each_and_swallows_errors():
    good = MagicMock()
    bad = MagicMock()
    bad.turn_on.side_effect = RuntimeError("offline")
    panel.turn_on([bad, good])  # must not raise
    good.turn_on.assert_called_once()


def test_turn_off_calls_each_and_swallows_errors():
    good = MagicMock()
    bad = MagicMock()
    bad.turn_off.side_effect = RuntimeError("offline")
    panel.turn_off([bad, good])  # must not raise
    good.turn_off.assert_called_once()


def test_open_all_opens_persistent_handles_and_skips_failures():
    ok = MagicMock()
    with patch.object(panel.tinytuya, "BulbDevice", side_effect=[ok, RuntimeError("nope")]) as ctor:
        bulbs = panel.open_all(CFG)
    assert ctor.call_count == 2
    assert bulbs == [ok]  # the failing panel is skipped
    ok.set_version.assert_called_once_with(3.5)
    ok.set_socketPersistent.assert_called_once_with(True)
    ok.set_socketTimeout.assert_called_once_with(2)
