import pytest

from claude_lights import log


@pytest.fixture(autouse=True)
def _isolate_log(tmp_path, monkeypatch):
    """Keep tests from writing to the real ~/.claude/claude-lights.log."""
    monkeypatch.setattr(log, "LOG_PATH", tmp_path / "claude-lights.log")
