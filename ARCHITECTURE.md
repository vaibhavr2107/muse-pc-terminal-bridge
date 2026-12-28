# Architecture — Muse PC Terminal Bridge

## Purpose
Give Muse terminal access on your Windows PC through a
local GUI app you authorize, with **no network code, no server, no
port**. Muse's device control cannot use terminals/shells, so this app is
the authorized bridge.

## Layout (repo = installed project, same tree)
Installed at `D:\Muse\projects\muse-pc-terminal-bridge\` on your PC;


```
muse-pc-terminal-bridge/
  README.md            user guide
  ARCHITECTURE.md      this file
  CHANGELOG.md         version history
  src/
    bridge.py          Tkinter GUI, authorization UI, queue polling
    bridge_core.py     auth state, allowlist, execution, queue, audit
  assets/fonts/        bundled Google Fonts (loaded privately, no install)
  scripts/
    run-bridge.bat/.vbs launch GUI (vbs = hidden, no console flash)
    setup-pin.bat      one-time PIN setup (owner only)
  tests/test_bridge.py core tests, headless
  docs/                extra notes
  installer/ Install.bat  install.py + Inno Setup .iss -> dist/*-Setup-*.exe
  # runtime only, never shipped:
  data/config.json     PIN hash, allowlist, roots, persisted authorization
  cmd/queue/           Muse drops <id>.json command files here
  cmd/results/         app writes <id>.json result files here
  logs/audit.log       append-only audit of every auth/exec event
  logs/last-output.txt exact latest execution result
  workspace/           default working folder for commands/task scripts
```

Legacy installs (flat folder, config in
`%LOCALAPPDATA%\MuseTerminalBridge`) still work: paths fall back to the
flat layout when the project folder is not named
`muse-pc-terminal-bridge` with `src/` inside.

## Command flow (clipboard-free, default)
1. You authorize a time-boxed window: PIN in app, or chat instruction
   -> Muse clicks Authorize via Chat. Modes: Allowlist (program+args, no
   shell, wildcard allowlist, folder inside allowed roots) or Terminal
   (full PowerShell as your normal user).
2. Muse writes `cmd/queue/<id>.json`
   `{"id","command","folder","created_epoch"}` via device file write.
3. GUI polls every 500 ms, claims one file by rename **only while
   authorized**, records it in the window (which stays minimized in
   background mode and never takes focus), runs `bridge_core.execute()`.
   Children are spawned with CREATE_NO_WINDOW + SW_HIDE on Windows, so
   console programs never flash a temporary terminal window. A second
   launch signals the running instance via `data/focus.signal`:
   normal/Ctrl+Shift+O = show, `--background` = hide, `--quit` = exit.
4. Result -> `cmd/results/<id>.json`, `logs/last-output.txt`,
   `logs/audit.log`. Muse reads the result file to verify.
5. Pause Now / expiry = hard stop; queued files sit unclaimed. Queue items
   older than 1 hour are denied as stale. Paste + Run remains as fallback.

## Security model
- Starts PAUSED; persisted authorization only if you ticked keep-after-
  restart, until expiry; Pause revokes immediately.
- PIN stored only as salted PBKDF2 hash in `data/config.json`; Muse must
  never know, ask for, or record the PIN or hash.
- Allowlist edited manually by you in `data/config.json`; restart app
  after editing. `"*"` = any plain program (terminal-level), paths denied.
- No admin, no interactive/streaming programs, one command at a time,
  per-command timeout (default 30 min, max 2 h), output capped.
- Secrets in commands are visible in window, audit log, queue/result files.

## Maintenance rules
- Every change: bump `VERSION` in `src/bridge_core.py`, add CHANGELOG
  entry, run `python3 -m unittest discover -s tests`, rebuild zip + Setup.exe via ISCC on Windows
  (code+docs+assets+scripts+tests only, never `data/ cmd/ logs/ workspace/`
  contents), update installed files, restart app, verify with
  a queued command, update memory topic playbook same turn.
- Task scripts Muse runs on the PC go in `workspace/<task>/`, not loose
  in project root. Future Muse projects go in
  `D:\Muse\projects\<project-name>\` with the same src/tests/docs shape.
