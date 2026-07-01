from claude_lights import daemon

CFG = {
    "breathe": False,
    "colors": {"busy": [255, 0, 0], "waiting": [255, 170, 0], "done": [0, 255, 0], "idle": [255, 255, 255]},
    "timing": {"poll_s": 0, "idle_shutdown_s": 50, "breathe_period_s": 6,
               "breathe_min_pct": 4, "breathe_max_pct": 55},
}


def test_panel_color_priority_and_idle():
    assert daemon.panel_color(CFG, ["busy", "waiting"]) == (255, 170, 0)
    assert daemon.panel_color(CFG, ["busy"]) == (255, 0, 0)
    assert daemon.panel_color(CFG, []) == (255, 255, 255)  # idle white


def test_acquire_singleton_second_caller_gets_none(tmp_path):
    lock = tmp_path / "d.lock"
    first = daemon.acquire_singleton(lock)
    assert first is not None
    assert daemon.acquire_singleton(lock) is None   # already held
    first.close()


def test_run_solid_sets_colour_only_on_change():
    states = iter([["busy"], ["busy"], ["waiting"]])
    stops = iter([False, False, False, True])
    calls = []
    daemon.run(
        CFG,
        read_states=lambda: next(states),
        set_color=lambda rgb, pct=100: calls.append((rgb, pct)),
        now=lambda: 0.0,
        sleep=lambda s: None,
        should_stop=lambda: next(stops),
    )
    assert calls == [((255, 0, 0), 100), ((255, 170, 0), 100)]  # busy once, then waiting


def test_run_solid_reasserts_unchanged_colour_on_keepalive():
    # Same 'busy' every tick; with resend_s=1 and time advancing, the daemon
    # must RE-SEND the identical colour periodically (self-heal desync).
    cfg = dict(CFG)
    cfg["timing"] = dict(CFG["timing"], resend_s=1)
    clock = [0.0]
    stops = iter([False, False, False, False, True])
    calls = []

    def sleep(_):
        clock[0] += 0.5  # 0.5s per tick

    daemon.run(
        cfg,
        read_states=lambda: ["busy"],
        set_color=lambda rgb, pct=100: calls.append(rgb),
        now=lambda: clock[0],
        sleep=sleep,
        should_stop=lambda: next(stops),
    )
    # t=0 send, then re-sends once >=1s elapses (t=1.0, t=2.0) -> at least 2 sends of red
    assert calls.count((255, 0, 0)) >= 2


def test_run_empty_shuts_down_after_idle_timeout():
    clock = [0.0]
    stops = iter([False, False, False, False])
    calls = []

    def sleep(_):
        clock[0] += 30  # each tick advances 30s; idle_shutdown_s=50

    daemon.run(
        CFG,
        read_states=lambda: [],
        set_color=lambda rgb, pct=100: calls.append((rgb, pct)),
        now=lambda: clock[0],
        sleep=sleep,
        should_stop=lambda: next(stops),
    )
    # showed idle white at least once, then returned (did not exhaust stops)
    assert ((255, 255, 255), 100) in calls
