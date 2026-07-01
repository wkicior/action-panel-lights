import math

from claude_lights import breather


def test_brightness_endpoints():
    assert math.isclose(breather.brightness_at(0, 6, 4, 55), 4, abs_tol=1e-6)
    assert math.isclose(breather.brightness_at(3, 6, 4, 55), 55, abs_tol=1e-6)


def test_brightness_within_range():
    vals = [breather.brightness_at(i * 0.5, 6, 4, 55) for i in range(13)]
    assert all(4 - 1e-9 <= v <= 55 + 1e-9 for v in vals)
