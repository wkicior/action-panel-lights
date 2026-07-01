import os

from claude_lights import store


def test_aggregate_priority():
    assert store.aggregate(["busy", "waiting"]) == "waiting"
    assert store.aggregate(["busy", "done"]) == "busy"
    assert store.aggregate(["done", "done"]) == "done"
    assert store.aggregate([]) is None
    assert store.aggregate(["bogus"]) is None


def test_set_read_clear_roundtrip(tmp_path):
    store.set_state("sess-A", "busy", os.getpid(), 100, sessions_dir=tmp_path)
    live = store.read_live(sessions_dir=tmp_path)
    assert len(live) == 1 and live[0]["state"] == "busy" and live[0]["pid"] == os.getpid()
    store.clear("sess-A", sessions_dir=tmp_path)
    assert store.read_live(sessions_dir=tmp_path) == []


def test_read_live_prunes_dead_pid(tmp_path):
    store.set_state("alive", "busy", os.getpid(), 1, sessions_dir=tmp_path)
    store.set_state("dead", "waiting", 999999, 1, sessions_dir=tmp_path)  # no such process
    live = store.read_live(sessions_dir=tmp_path)
    states = sorted(e["state"] for e in live)
    assert states == ["busy"]                       # dead one pruned
    assert not (tmp_path / "dead.json").exists()     # its file removed


def test_clear_missing_is_ok(tmp_path):
    store.clear("nope", sessions_dir=tmp_path)  # must not raise
