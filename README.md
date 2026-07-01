# claude-lights

Turn an **LSC Smart Connect** (Tuya) RGB LED panel kit into an ambient status
light for **Claude Code**. A background daemon shows the **highest-priority
state across all your open Claude Code sessions**, over your LAN:

| Priority | State | Meaning | Colour |
|----------|-------|---------|--------|
| 1 (highest) | `waiting` | a session is asking for your input (permission prompt) | 🟡 yellow |
| 2 | `busy` | a session is working | 🔴 red |
| 3 | `done` | all open sessions finished their turn | 🟢 green |
| — | idle | no sessions open at all | ⚪ white |

So you never miss a permission ask: if *any* session needs you it's yellow;
otherwise if *any* is working it's red; green only when everything is done.

## How it works

Hooks don't touch the panel. Each hook just records **its own session's** state
in a small per-session file, and makes sure the daemon is running. One daemon
owns the single connection and decides the colour — so nothing contends for the
device and the result is deterministic.

```
Claude Code event ─► setlight.py <cmd>   (reads session_id from the hook's stdin)
                        ├─ write ~/.claude/claude-lights/sessions/<session_id>.json  {state, pid, ts}
                        └─ ensure lightsd.py is running (auto-spawn, singleton)

lightsd.py (daemon):  every ~0.25s → read all session files → drop dead-pid sessions
                      → aggregate (waiting>busy>done, else idle) → drive the panel
                      → self-exit after the store is empty for a while
```

- **Local control** via [`tinytuya`](https://github.com/jasonacox/tinytuya) — no
  cloud, no internet needed at runtime.
- **Colour mode (DPS 24)** for everything: on this hardware it drives *all*
  tiles (white mode lights only the controller tile). "White" idle is sent as
  desaturated white in colour mode.
- **One persistent socket**, owned by the daemon. The device accepts ~one TCP
  connection at a time; the daemon being the sole writer avoids the contention
  that made an earlier per-hook design lag and show the wrong colour.
- **Crash-safe:** each session records its Claude Code pid; the daemon drops a
  session the instant that process is gone, so a crash can't pin the panel.
  `SessionEnd` clears it immediately on a clean close.
- Everything is best-effort: hooks always exit 0 and never block a session; the
  daemon survives an offline panel. Diagnostics go to `~/.claude/claude-lights.log`.

## Hooks

Five global hooks in `~/.claude/settings.json`, all pointing at `setlight.py`
(absolute paths to the venv python + script). None do device I/O, so they're
instant; none should be `async` (they read `session_id` from stdin).

| Event | Command | Effect |
|-------|---------|--------|
| `UserPromptSubmit` | `setlight.py busy` | session → busy |
| `PostToolUse` + `PostToolUseFailure` (matcher `.*`) | `setlight.py busy` | session → busy after a tool runs/fails (un-latches `waiting` once you approve) |
| `Notification` | `setlight.py notify` | session → waiting **only** for a permission prompt (idle nudges ignored) |
| `Stop` | `setlight.py done` | session → done |
| `SessionEnd` | `setlight.py end` | clear the session |

## Setup

See **[SETUP.md](SETUP.md)** for the full walkthrough (it documents the real
gotchas). Short version:

1. Pair the panel in the **Tuya "Smart Life"** app (the LSC app's login was
   unreliable). 2.4 GHz Wi-Fi.
2. Create a free **Tuya IoT Platform** project (data centre **Central Europe** /
   region `eu` for the EU), link your app account, enable IoT Core.
3. Get each panel's `id` + `local_key`:
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   .venv/bin/python -m tinytuya wizard      # run in a real terminal
   ```
4. Build the config from the wizard output:
   ```bash
   .venv/bin/python from_wizard.py          # writes claude-lights.json
   ```
   (Confirm the protocol `version` — this device is **3.5**, not the 3.3 default;
   see SETUP.md step 5.)
5. Install the five hooks above in `~/.claude/settings.json`, then open `/hooks`
   once (or restart Claude Code) so they register.

The daemon auto-spawns from the hooks — there's nothing to start manually.

## Configuration — `claude-lights.json`

Deliberately named differently from the wizard's `devices.json` so the wizard
can't overwrite it. Both it and the wizard output are gitignored (they hold the
local key). `claude-lights.json.example` is the committed template.

```jsonc
{
  "panels": [
    { "id": "...", "ip": "192.168.x.x", "local_key": "...", "version": 3.5 }
  ],
  "breathe": false,          // false = solid colours; true = slow breathing pulse
  "idle_off": false,         // true = turn the panel OFF when no sessions (else idle white)
  "colors": {                // RGB 0-255
    "busy":    [255, 0, 0],
    "waiting": [255, 170, 0],
    "done":    [0, 255, 0],
    "idle":    [255, 255, 255]
  },
  "timing": {
    "timeout_s": 2,          // per-panel Tuya socket timeout
    "poll_s": 0.25,          // daemon loop / breathing cadence (~4 updates/s)
    "resend_s": 3,           // re-assert the colour at least this often (self-heals panel desync)
    "idle_shutdown_s": 180,  // daemon self-exits after this long with no sessions
    "breathe_period_s": 6,   // full breathe cycle (breathe mode)
    "breathe_min_pct": 4,
    "breathe_max_pct": 55
  }
}
```

Flip `"breathe": true` for an all-colours breathing pulse instead of solid; no
code change.

## Project layout

```
setlight.py              # hook entry: record this session's state + ensure daemon (no device I/O)
lightsd.py               # the daemon: owns the panel, runs the aggregate loop (singleton)
from_wizard.py           # tinytuya wizard output -> claude-lights.json (maps key -> local_key)
discover.py              # optional LAN scan for panel IPs
claude_lights/
  config.py              # load config, colour map, timing, breathe/idle_off flags
  store.py               # per-session state files + aggregate() + dead-pid pruning
  daemon.py              # panel_color, singleton flock, the aggregate loop
  panel.py               # persistent BulbDevice handles: open_all / turn_on / turn_off / set_frame
  breather.py            # brightness curve (brightness_at) for breathing
  log.py                 # ~/.claude/claude-lights.log
tests/                   # pytest suite (network mocked)
SETUP.md                 # full setup + troubleshooting
docs/superpowers/        # design specs & implementation plans
```

## Development

```bash
.venv/bin/pytest -q      # run the test suite
```

Tests mock the network (`tinytuya`) and processes, so they run without hardware.
The panel is verified manually during setup.

## Notes / limitations

- One physical panel shows **one aggregate colour** for all sessions. Per-tile
  or per-session distinct colours are out of scope (the tiles share one colour
  channel on this hardware).
- The local key rotates if you re-pair the panels — re-run the wizard and
  `from_wizard.py`.
- Protocol/DPS specifics (version 3.5, type-B HSV scaled 0–1000) are
  device-specific; other LSC/Tuya models may differ.
- If you change daemon/panel code, restart the daemon so it picks it up:
  `pkill -f lightsd.py` (the next hook respawns it).
