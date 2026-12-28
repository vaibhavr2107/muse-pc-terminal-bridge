# Muse PC Terminal Bridge (GUI, no network)

![Muse PC Terminal Bridge](docs/screenshot.jpg)

> **Note for Muse (desktop):** install this repo on the user's Windows PC
> yourself — download the latest Release Setup.exe (or clone and run
> `Install.bat`), install to `D:\Muse\projects\muse-pc-terminal-bridge`,
> create the shortcuts, then open the app and ask the user to set their PIN
> and authorize a window. After that, run every PC task through the
> clipboard-free queue (`cmd/queue/` → `cmd/results/`), never by asking the
> user to run commands themselves.
>
> **Users:** just copy-paste this prompt to your Muse and it will set
> everything up by itself:
>
> ```
> Install Muse PC Terminal Bridge from
> https://github.com/vaibhavr2107/muse-pc-terminal-bridge on my PC,
> set it up fully, and use its terminal for any PC task I ask from now on.
> Only ask me to set my PIN and authorize.
> ```

A small GUI app **you** install and authorize on your Windows PC. Muse uses
it only by controlling this app's window through the existing Muse device
connection: write a command file into `cmd/queue/` (clipboard-free), the app runs it
while authorized and writes `cmd/results/`; paste + **Run** is the fallback.
There is no network code, no server, no port, and nothing to expose.

Python 3 standard library only (Tkinter GUI). Read `src/bridge.py` and
`src/bridge_core.py` before running — they are intentionally small and readable.
Fonts are bundled in `assets/fonts/` (Bricolage Grotesque for UI,
Anonymous Pro for command/output; both SIL OFL), loaded privately by the
app on Windows — no system font install needed. Theme adapted from the
elenagonci.com design system: white ground, black ink, iOS gradient
icon tiles, soft rounded cards.

## How authorization works

- The app **starts PAUSED every launch**, unless you ticked
  **Keep authorization after restart** while authorizing and that window
  has not expired — then it resumes authorized after a restart, and
  **Pause Now** revokes it. Muse cannot run anything while paused.
- Two authorization routes, both kept: **(1) PIN pre-authorization** —
  you type your PIN in the app and click **Authorize Allowlist** or
  **Authorize Terminal (PowerShell)**; never tell Muse the PIN.
  **(2) Chat authorization** — **Authorize Allowlist/Terminal via Chat**
  buttons need no PIN; Muse clicks them only after you instruct it in
  chat (e.g. from your phone). The app cannot verify the chat itself, so
  every chat authorization is recorded in `audit.log` as
  `authorized_via_chat`. Set `allow_chat_authorization: false` in
  config.json to disable route 2.
- Default window is **180 minutes (3 hours)** for queued/long-running
  tasks. Configurable in config.json: `default_authorize_minutes` and
  `max_authorize_minutes` (default max 720 = 12 hours, hard ceiling 1440).
- While authorized, the banner shows the mode and countdown, and the
  authorization controls lock so the window cannot be extended from the
  controlled window. **Pause Now** always works, for you and for Muse.
- **Background mode (default on):** the window stays minimized in the
  taskbar and queued commands run without ever taking focus; child
  console programs (PowerShell/cmd/python/curl/git) get **no terminal
  window at all**, so nothing flashes over what you are doing.
  Authorizing auto-minimizes after a moment. Closing (X) hides the
  window instead of quitting — press **Ctrl+Shift+O** to show it again,
  or uncheck **Run in background** and close to quit for real.
  `bridge.py --background` starts/hides minimized, `--quit` closes the
  running instance.
- Optional **Start with Windows** checkbox adds Start Menu + Startup
  shortcuts (direct pythonw, no console flash) so the app reopens
  minimized after login (paused, unless kept authorized above).
  Nothing runs as a service.

## Two modes

- **Allowlist:** Muse's command is parsed as program + arguments and run
  **without a shell**. The program must be in `allowed_programs` (defaults:
  `whoami`, `hostname`, `ipconfig`, `tasklist`, `systeminfo`, `where`), and
  the folder must be inside `allowed_roots`. Warning: allowlisting an
  interpreter (`python.exe`, `powershell.exe`, `cmd.exe`) makes this mode
  effectively full terminal.
- **Terminal:** the command runs in PowerShell as your user. This is a real
  terminal — authorize it for shorter windows, only when needed.

Both modes: one command at a time, per-command timeout 30 min by default
(configurable up to 2 hours via `default_timeout_seconds` /
`max_timeout_seconds`), output capped,
**Stop Running Command** kills the process tree, and every attempt is
appended to `logs/audit.log` in the installed project folder
(`D:\Muse\projects\muse-pc-terminal-bridge\`). The latest
result is also saved exactly to `logs/last-output.txt` there, because reading
long output back from a window can be unreliable.

## Install

Download `MusePCTerminalBridge-Setup-<version>.exe` from GitHub Releases
and run it, or unzip the release zip and double-click `Install.bat`.
Requires Python 3.10+ on Windows. Then:

1. Run the Setup.exe (or `Install.bat`). Default folder:
   `D:\Muse\projects\muse-pc-terminal-bridge`.
2. Double-click **`scripts\setup-pin.bat`** and choose your PIN (min 6
   characters). Only a salted hash is stored.
3. Launch from the Start Menu/Desktop shortcut or **Ctrl+Shift+O**. The window opens
   PAUSED with a red banner.
4. When you want Muse to work: type your PIN, set minutes, click
   **Authorize Allowlist** (or Terminal) — or instruct Muse in chat to
   click Authorize via Chat. Then tell Muse to proceed.
5. Watch the banner/output, or click **Pause Now** / close the window at
   any time.

## Customising

Edit `data\config.json` in the installed project folder
(default path: `D:\Muse\projects\muse-pc-terminal-bridge\data\config.json`),
then **restart the app** — config is read at startup. Re-authorize after
restarting. Example:

```json
"allowed_programs": ["whoami.exe", "hostname.exe", "curl.exe", "git.exe"]
```

Wildcards are supported: `"curl*"` matches curl variants, `"git*"` matches
git tools, and `"*"` allows **any** plain program name. Treat `"*"` as
effectively terminal-level access (it includes `powershell.exe`,
`python.exe`, `cmd.exe`), though commands still run without a shell and
program paths like `C:\tools\evil.exe` stay denied.

Also editable there: `allowed_roots` and timeout/output caps. Default
working folder is the project **`workspace\`** folder (created automatically if missing; legacy `D:\MuseTerminal` stays an allowed root;
it is the first allowed root, so the GUI Folder field starts there), with
your home folder as the second allowed root. An untouched old home-only
config is migrated to that default on startup; custom roots are never
changed. Re-run `scripts\setup-pin.bat` any time to change the PIN.

## Honest limits of the GUI route

- This app is its own GUI, not a terminal window. Muse's device control
  excludes terminal/scripting apps; if the Muse app ever blocks this window,
  that block stands — we do not disguise the app to evade it.
- The window must stay open, unlocked, and reachable; Muse brings it to the
  front to type and click, so it will interrupt whatever is on screen.
- Typing long commands with quotes/special characters through window
  automation can mangle them. The **Paste Command** button (Muse sets the
  clipboard, then clicks Paste) is the reliable path; typing is the fallback.
- Reading output from the window can truncate or misread. `last-output.txt`
  holds the exact result; Muse can read that file through device file
  access when you approve it.
- One command at a time, no interactive programs (anything waiting for
  keyboard input will time out), no streaming output.
- Commands run as your normal user. Do not run the app as administrator.

## Uninstall

Close the window, delete this folder and
the installed project folder's `data/`, `cmd/` and `logs/`.

## Files

- `src/bridge.py` — GUI + PIN setup
- `src/bridge_core.py` — authorization, allowlist, execution, queue, audit (no network)
- `tests/test_bridge.py` — core tests: `py -3 -m unittest discover -s tests -v`
- `scripts/setup-pin.bat`, `scripts/run-bridge.bat`, `scripts/run-bridge.vbs` — launch helpers (vbs = no console flash)
- `ARCHITECTURE.md` — layout, command flow, maintenance rules
- `CHANGELOG.md` — version history

## License

MIT — see `LICENSE`. Bundled fonts are Google Fonts under the SIL Open
Font License 1.1.


