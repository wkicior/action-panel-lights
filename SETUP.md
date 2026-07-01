# claude-lights — one-time setup

The LSC Smart Connect is a Tuya white-label device. Local control needs each
panel's `id` + `local_key`. Get them once; they only change if you re-pair.

> The steps below include the snags hit during the real setup (QR expiry, data
> centre, capability quirks). If you get stuck, jump to **Troubleshooting**.

## 1. Put the panel on your Wi-Fi
Pair it in the **Tuya "Smart Life"** app. It joins your **2.4 GHz** network.

> In practice the **LSC Smart Connect app failed at login** and could not be
> used. Smart Life (by Tuya) controls the same hardware, links cleanly to the
> IoT platform, and is the recommended app for this whole setup. If your panels
> are currently paired only in the LSC app, re-pair them in Smart Life.

## 2. Create a Tuya IoT Platform developer account (free)
1. https://iot.tuya.com/ → sign up.
2. **Cloud → Development → Create Cloud Project**. Pick the data centre that
   matches where your app account is registered. **For Poland / most of the EU
   this is "Central Europe"** (region code `eu`). *Not* Western Europe — that's
   a different server and your devices won't appear there.
3. Enable the **IoT Core** and **Smart Home** (Authorization) API products for
   the project.
4. **Devices → Link Tuya App Account → Add App Account** → scan the QR with the
   app (**Me / Profile → the scan icon, top-right** — the general scanner, *not*
   the "add device" one). Confirm/authorise in the app. Your panels then appear
   under **Devices → All Devices**.

   ⚠️ The QR expires fast. If you get **"QR code has expired"**: open the app's
   scanner *first*, then regenerate the QR on the portal and scan within ~20s.
   Check your phone clock is set to automatic. See Troubleshooting.

## 3. Get id + local_key with the tinytuya wizard
**Run this in a normal terminal**, not inside Claude Code or any non-interactive
shell — it prompts for input and will throw `EOFError` if stdin isn't a real
terminal.

```bash
.venv/bin/python -m tinytuya wizard
```
It asks for:
- **API Key** and **API Secret** — these are your Cloud project's
  **Access ID / Client ID** and **Access Secret / Client Secret**, found on the
  project's **Overview** page under "Authorization Key" (click the eye to reveal
  the secret). They are *not* in the app.
- **A Device ID** — copy any one panel's Device ID from **Devices → All Devices**.
- **Region** — type `eu` for Central Europe (must match step 2's data centre).

On success it writes `devices.json` (tinytuya's own format) and prints a table.
**The local key is the field named `key`** in that file (our project calls the
same value `local_key` — `from_wizard.py` in step 6 does that mapping for you).
If `key` is empty or the file is `[]`, the account link or region is wrong —
see Troubleshooting.

## 4. Find each panel's LAN IP
You likely already know it from your router. `discover.py` can scan for it, but
**discovery is optional and often fails** (see Troubleshooting) — control uses a
direct connection to the IP, which doesn't need discovery to work.

```bash
.venv/bin/python discover.py    # optional
```

## 5. Find the protocol version (don't assume 3.3)
LSC panels are often **3.4 or 3.5**, not the 3.3 default. Probe it — substitute
your real id/ip/key (the wizard's `devices.json` has them):

```bash
.venv/bin/python -c "
import json, tinytuya
d0 = json.load(open('devices.json'))[0]   # tinytuya wizard format: id/ip/key
for v in (3.3, 3.4, 3.5):
    d = tinytuya.BulbDevice(d0['id'], d0['ip'], d0['key']); d.set_version(v); d.set_socketTimeout(3)
    st = d.status()
    print(v, 'OK' if isinstance(st, dict) and 'dps' in st else st)
"
```
The version that returns a `dps` dict is the one to use. (This device: **3.5**.)

## 6. Build this project's config: `claude-lights.json`
Our app config is **`claude-lights.json`** — deliberately a *different name and
shape* from the wizard's `devices.json` (a flat list), so the wizard can never
overwrite your config. Build it with the bridge instead of hand-editing:

```bash
.venv/bin/python from_wizard.py        # reads the wizard's devices.json
```
This maps the wizard's `key` → our `local_key`, keeps `id`/`ip`/`version`, and
seeds `colors`/`timing`/`breathe` (from `claude-lights.json.example` on first
run, or preserves yours on re-runs — including a probed `version`). Pass a path
if your wizard file is elsewhere: `from_wizard.py tuya-wizard-devices.json`.

Prefer by hand? Copy `claude-lights.json.example` to `claude-lights.json` and
fill each panel's `id`, `ip`, `local_key` (= the wizard's `key`), `version`
(step 5). Keep `breathe: false` for now (solid colours). Minimal panel entry:

```json
{ "id": "bf...", "ip": "192.168.1.50", "local_key": "xxxxxxxxxxxxxxxx", "version": 3.5 }
```

`claude-lights.json` (your config) and all tinytuya wizard output
(`devices.json`, `tinytuya.json`, `tuya-raw.json`, `snapshot.json`) are
gitignored — they hold secrets, never commit them. Only
`claude-lights.json.example` is committed.

## 7. Install the hooks
Run `install_hooks.py` with the project's venv python — it writes the hook
entries into `~/.claude/settings.json` for you (absolute paths to the venv
python + `setlight.py`), preserving any other settings and hooks you already
have. Re-running is idempotent.

```bash
.venv/bin/python install_hooks.py            # install / update
.venv/bin/python install_hooks.py --dry-run  # print result, write nothing
.venv/bin/python install_hooks.py --remove   # remove claude-lights hooks
```

After running, open **`/hooks`** once (or restart Claude Code) so they register.

Prefer by hand? Add these hooks to `~/.claude/settings.json` (absolute paths to
the venv python + `setlight.py`). None should be `async` — they read
`session_id` from stdin.

| Event | `setlight.py` arg | Effect |
|-------|-------------------|--------|
| `UserPromptSubmit` | `busy` | session → busy |
| `PostToolUse` + `PostToolUseFailure` (matcher `.*`) | `busy` | back to busy after a tool runs or fails (un-latches `waiting` once you approve) |
| `Notification` | `notify` | → waiting **only** for a permission prompt; idle nudges ignored |
| `Stop` | `done` | session → done |
| `SessionEnd` | `end` | clear the session |

The daemon (`lightsd.py`) auto-spawns from the hooks — nothing to start by hand.

## 8. Test
The daemon renders the panel from **live-session** state, so a bare
`setlight.py busy` only flashes briefly (its state is pruned the moment the
invoking shell exits). Two ways to verify:

- **Real test:** open Claude Code and use it — a working turn → 🔴, a permission
  prompt → 🟡, turn done → 🟢, all sessions closed → ⚪/off.
- **Quick manual smoke** (holds a live pid so the daemon keeps showing it):
  ```bash
  .venv/bin/python -c "import os,time; from claude_lights import store; \
    store.set_state('smoke','busy',os.getpid(),0); print('red for 15s'); time.sleep(15)"
  ```
  The auto-spawned daemon shows red for 15s, then prunes the session → idle.
  Try `'waiting'` (yellow) or `'done'` (green) in place of `'busy'`.

With `breathe: true`, the colours breathe (slow pulse) instead of solid.

---

## Troubleshooting (things that actually went wrong)

**"QR code has expired" when linking the app account.**
The portal QR has a ~60s life and people burn it by opening the app afterwards.
Fix: open the app scanner first (**Me → scan icon**, the *general* one), then
regenerate the QR and scan within ~20s; tap Confirm in the app. Also: set the
phone clock to automatic (a skewed clock invalidates it instantly). If it still
fails, install the official **Smart Life** app and link that account — its QR
linking is more reliable than the LSC app's.

**Wizard shows no devices / empty `key`.**
Usually the **data centre / region is wrong** (you linked under Central Europe
but ran the wizard with a different region, or vice-versa). Confirm your panels
appear under **Devices → All Devices** in the project, and that the wizard's
region matches. Also confirm **IoT Core** is authorised on the project.

**`discover.py` prints "No devices found" even though you can `ping` the panel.**
Broadcast discovery is separate from control and commonly blocked by:
- **macOS Local Network permission** — grant Terminal/Python access under
  System Settings → Privacy & Security → Local Network.
- **Router/Wi-Fi isolation** — guest networks or different subnets (e.g. a
  Fritz!Box `192.168.178.x` range) drop UDP broadcasts; `ping` still works.
- **An active VPN** hijacking the broadcast interface.
You don't need discovery — control connects directly to the IP (unicast), which
your successful `ping` already proves works. Just use the known IP.

**`{'Err': '914', 'Error': 'Check device key or version'}`.**
Either you literally left a placeholder like `PASTE_LOCAL_KEY` in the command,
the `local_key` is stale (re-pairing rotates it — re-run the wizard), or the
protocol `version` is wrong (do step 5).

**`{'Err': '907', '... does not support color'}` from `set_colour`.**
tinytuya's high-level `set_colour`/`set_white` mis-detect this device. That's
why this project sets DPS directly (colour mode, dp 24). You shouldn't hit this
through the project's scripts.

**Only one tile lights / breathes, the rest stay off.**
This device drives **all tiles only in colour mode** (dp 24). White mode (dp 22)
lights just the controller tile. The project breathes desaturated white *in
colour mode* for this reason — if you craft raw commands, do the same.

**Lights lag or the Wi-Fi feels sluggish.**
The panel accepts roughly **one TCP connection at a time**. The single daemon
(`lightsd.py`) is the only writer and holds one persistent socket at ~4
updates/s, which avoids the contention that an earlier per-hook design caused.
If two daemons somehow run, kill both (`pkill -f lightsd.py`) — the next hook
respawns exactly one (an flock enforces the singleton).

**The colour is wrong / stuck / doesn't change.**
The daemon shows the **highest-priority state across all open sessions**
(waiting > busy > done), so yellow may come from *another* session waiting on a
permission prompt — that's by design. Otherwise: (a) make sure the hooks are
loaded — a newly added hook (`PostToolUse`, `SessionEnd`) needs `/hooks` or a
restart; (b) check the daemon is alive: `pgrep -f lightsd.py`; (c) inspect
`~/.claude/claude-lights/sessions/` and `~/.claude/claude-lights.log`. A crashed
session is pruned automatically by pid-liveness on the next tick.

**Yellow stays on while a session is actually working.**
Ensure the `PostToolUse` → `busy` hook is installed and loaded. It flips a
session back to busy after you approve a permission prompt; without it, a
permission `waiting` latches yellow for the rest of the turn.

**`EOFError` from the wizard.**
You ran it where stdin isn't a real terminal (e.g. through Claude Code's `!` or
a pipe). Run `python -m tinytuya wizard` in a normal interactive terminal.
