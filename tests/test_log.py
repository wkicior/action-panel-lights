from claude_lights import log


def test_log_writes_timestamped_line():
    # conftest points LOG_PATH at a tmp file.
    log.log("hello-test")
    text = log.LOG_PATH.read_text()
    assert "hello-test" in text
    assert "pid=" in text


def test_log_never_raises_on_bad_path(monkeypatch, tmp_path):
    # A path whose parent can't be created must not raise.
    monkeypatch.setattr(log, "LOG_PATH", tmp_path / "nope.log" / "x.log")
    log.log("safe")  # must not raise
