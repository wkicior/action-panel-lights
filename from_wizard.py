#!/usr/bin/env python3
"""Convert tinytuya wizard output into this project's claude-lights.json.

The tinytuya wizard writes a flat list (fields: name/id/ip/key/mac/version/...).
This project needs {panels:[{id,ip,local_key,version}], breathe, colors, timing}.
This bridges the two so you never hand-translate the `key` field.

Usage:
    python from_wizard.py [WIZARD_JSON]   # default: ./devices.json

The panels are rebuilt from the wizard data; breathe/colors/timing are taken
from the existing claude-lights.json (or claude-lights.json.example on first
run) and preserved. A panel's protocol version is kept from your existing
config when the wizard doesn't report one (so a probed 3.5 isn't lost).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIZARD_DEFAULT = ROOT / "devices.json"
OUT = ROOT / "claude-lights.json"
EXAMPLE = ROOT / "claude-lights.json.example"


def convert(wizard_devices, base):
    """Map the wizard's flat device list into our config dict.

    `base` is an existing config (or the example); its breathe/colors/timing are
    preserved, and a matching panel's `version` is reused when the wizard omits
    one. The local_key (`key`) and ip are always refreshed from the wizard data.
    """
    base = base or {}
    base_versions = {p.get("id"): p.get("version") for p in base.get("panels", [])}
    panels = []
    for d in wizard_devices:
        if d.get("version") is not None:
            version = float(d["version"])
        elif base_versions.get(d["id"]) is not None:
            version = float(base_versions[d["id"]])
        else:
            version = 3.3
        panels.append({
            "id": d["id"],
            "ip": d.get("ip", ""),
            "local_key": d["key"],
            "version": version,
        })
    out = {"panels": panels}
    for key in ("breathe", "colors", "timing"):
        if key in base:
            out[key] = base[key]
    return out


def main(argv) -> int:
    wizard_path = Path(argv[0]) if argv else WIZARD_DEFAULT
    try:
        wizard_devices = json.loads(wizard_path.read_text())
    except FileNotFoundError:
        print(f"Wizard file not found: {wizard_path}")
        print("Run `python -m tinytuya wizard` first (see SETUP.md), or pass its path.")
        return 1
    base_path = OUT if OUT.exists() else EXAMPLE
    base = json.loads(base_path.read_text()) if base_path.exists() else {}
    cfg = convert(wizard_devices, base)
    OUT.write_text(json.dumps(cfg, indent=2) + "\n")
    print(f"Wrote {OUT.name} with {len(cfg['panels'])} panel(s) "
          f"(breathe/colors/timing from {base_path.name}).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
