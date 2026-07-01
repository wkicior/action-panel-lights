#!/usr/bin/env python3
"""Install (or refresh) the claude-lights hooks in ~/.claude/settings.json.

Self-contained (stdlib only). Run it with the project's venv python so the hook
commands use an interpreter that has tinytuya installed (the daemon needs it):

    .venv/bin/python install_hooks.py            # install / update
    .venv/bin/python install_hooks.py --dry-run  # print result, write nothing
    .venv/bin/python install_hooks.py --remove   # remove claude-lights hooks

Idempotent: re-running replaces THIS project's hook entries and preserves any
other settings and hooks you already have. Absolute paths are derived from this
file's location, so it works on any machine. After running, open `/hooks` in
Claude Code (or restart) for the changes to take effect.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETLIGHT = HERE / "setlight.py"
SETTINGS = Path.home() / ".claude" / "settings.json"

# (event, setlight arg, matcher-or-None)
HOOKS = [
    ("UserPromptSubmit", "busy", None),
    ("PostToolUse", "busy", ".*"),
    ("PostToolUseFailure", "busy", ".*"),
    ("Notification", "notify", None),
    ("Stop", "done", None),
    ("SessionEnd", "end", None),
]


def _python() -> str:
    for cand in (HERE / ".venv/bin/python", HERE / ".venv/Scripts/python.exe"):
        if cand.exists():
            return str(cand)
    return sys.executable


def _command(py: str, arg: str) -> str:
    # quote paths so spaces/usernames in the path don't break the shell command
    return '"%s" "%s" %s' % (py, SETLIGHT, arg)


def _is_ours(group: dict) -> bool:
    return any(str(SETLIGHT) in h.get("command", "") for h in group.get("hooks", []))


def build_entries(py: str) -> dict:
    entries: dict = {}
    for event, arg, matcher in HOOKS:
        group = {"hooks": [{"type": "command", "command": _command(py, arg)}]}
        if matcher is not None:
            group = {"matcher": matcher, **group}
        entries.setdefault(event, []).append(group)
    return entries


def load_settings() -> dict:
    if not SETTINGS.exists():
        return {}
    try:
        return json.loads(SETTINGS.read_text() or "{}")
    except json.JSONDecodeError as e:
        sys.exit("ERROR: %s is not valid JSON (%s). Fix it first; leaving it untouched." % (SETTINGS, e))


def merge(settings: dict, ours: dict, remove: bool = False) -> dict:
    hooks = settings.setdefault("hooks", {})
    for event in set(list(hooks) + list(ours)):
        kept = [g for g in hooks.get(event, []) if not _is_ours(g)]  # keep foreign, drop our old ones
        if not remove:
            kept += ours.get(event, [])
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    if not hooks:
        settings.pop("hooks", None)
    return settings


def main(argv) -> int:
    ap = argparse.ArgumentParser(description="Install claude-lights hooks into ~/.claude/settings.json")
    ap.add_argument("--dry-run", action="store_true", help="print the merged settings, write nothing")
    ap.add_argument("--remove", action="store_true", help="remove the claude-lights hooks")
    args = ap.parse_args(argv)

    if not SETLIGHT.exists():
        sys.exit("ERROR: %s not found — run this from inside the project directory." % SETLIGHT)

    py = _python()
    merged = merge(load_settings(), build_entries(py), remove=args.remove)
    text = json.dumps(merged, indent=2) + "\n"

    if args.dry_run:
        print(text)
        return 0

    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(text)
    print("%s claude-lights hooks in %s" % ("Removed" if args.remove else "Installed/updated", SETTINGS))
    if not args.remove:
        print("  python: %s" % py)
        print("  script: %s" % SETLIGHT)
        if "/.venv/" not in py and "\\.venv\\" not in py:
            print("  NOTE: consider running with the project's .venv python so the daemon can import tinytuya.")
    print("Open /hooks in Claude Code (or restart) for the changes to take effect.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
