#!/usr/bin/env python3
"""One-time helper: scan the LAN for Tuya devices.

local_key values are NOT returned by a scan; get them from the Tuya IoT
Platform (see SETUP.md). Our app config is claude-lights.json (run the tinytuya
wizard, then `python from_wizard.py` to build it).
"""
import tinytuya


def main():
    print("Scanning LAN for Tuya devices (~18s)...\n")
    devices = tinytuya.deviceScan(False, 20)
    if not devices:
        print("No devices found. Ensure the panel is powered, on the same Wi-Fi,")
        print("and that this machine is on the same subnet.")
        return
    for ip, info in devices.items():
        print(f"  ip={ip}  id={info.get('gwId', '?')}  version={info.get('version', '?')}")
    print("\nNow get each device's local_key from the Tuya IoT Platform (SETUP.md),")
    print("run the tinytuya wizard, then `python from_wizard.py` to build claude-lights.json")
    print("(or copy claude-lights.json.example and fill it in by hand).")


if __name__ == "__main__":
    main()
