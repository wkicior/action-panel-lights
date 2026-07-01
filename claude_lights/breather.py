import math


def brightness_at(t: float, period: float, min_pct: float, max_pct: float) -> float:
    # sine ease: min at t=0, max at t=period/2
    phase = 2 * math.pi * (t / period)
    factor = 0.5 - 0.5 * math.cos(phase)
    return min_pct + (max_pct - min_pct) * factor
