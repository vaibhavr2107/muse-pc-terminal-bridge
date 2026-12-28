# Changelog

## 2.14.1 — 2026-12-28
- Version shown in the UI: subtitle under the title and footer line
  (`v<version> · local only · no network ...`).

## 2.14.0 — 2026-12-28
- Background mode (default on): queued commands run with the window
  minimized and never take focus; child console programs
  (powershell/cmd/python/curl/git) are created with CREATE_NO_WINDOW +
  hidden startup info, so no temporary terminal window flashes.
  Authorizing auto-minimizes after a moment; close (X) hides to the
  taskbar instead of quitting (uncheck "Run in background" + close to
  quit). Ctrl+Shift+O shows/focuses the window again; `--background`
  launch hides/starts minimized, `--quit` closes the running instance.
  Start-with-Windows now launches minimized via a direct pythonw
  shortcut (no .bat console flash); installer shortcuts use a hidden
  wscript launcher for the same reason.

## 2.13.0 — 2026-12-25
- Single instance: pressing Ctrl+Shift+O again focuses the running
  window instead of opening multiple sessions.

## 2.12.5 — 2026-12-25
- Final refined build: screenshot in README, all assets (fonts, icon
  tiles, smooth buttons), single Ctrl+Shift+O hotkey, allowlist editor.

## 2.12.4 — 2026-12-25
- Smooth anti-aliased PNG buttons and exact-size icon tiles (Tk canvas
  arcs/subsampling were jagged).

## 2.12.3 — 2026-12-25
- Back to owner's Google Fonts set (Sora, Space Grotesk, Instrument Sans,
  Outfit, Urbanist, Anonymous Pro); white bg and PNG icon tiles kept.

## 2.12.2 — 2026-12-25
- Icons rebuilt as anti-aliased PNG gradient tiles (Lucide-style line
  icons), larger; removed leftover cream/terracotta button colors.

## 2.12.1 — 2026-12-25
- Pure white background, Bricolage Grotesque as the only font, Lucide-style
  line icons (key/play/list/terminal) on gradient tiles.

## 2.12.0 — 2026-12-25
- Theme adapted from elenagonci.com design system: Bricolage Grotesque,
  white/#fafafa ground, black ink, iOS gradient icon tiles per section,
  soft rounded cards, blue primary buttons.

## 2.11.1 — 2026-12-25
- Single hotkey Ctrl+Shift+O (Start Menu + Desktop); removed Ctrl+Alt+T
  and duplicate shortcuts that broke hotkey registration.

## 2.11.0 — 2026-12-25
- Allowlist editor in the UI: view/edit/save allowed programs, applies
  immediately without restart, audit-logged, warns on `*`.

## 2.10.0 — 2026-12-25
- UI refresh to match Muse desktop: warm paper theme, pill buttons
  with hover, soft status banner, hairline card borders, flat entries.

## 2.9.1 — 2026-12-25
- Fix release zip build (docs/ placeholder).

## 2.9.0 — 2026-12-25
- Renamed to **Muse PC Terminal Bridge**; public open-source release
  (MIT), CI + tag-driven GitHub Release builds (zip + Setup.exe).

## 2.8.0 — 2026-12-25
- Installer: `Install.bat` + `installer/install.py` (no admin, preserves
  data/cmd/logs/workspace on upgrade, creates shortcuts + startup) and
  proper `dist/MuseTerminalBridge-Setup-2.8.0.exe` (Inno Setup 6,
  wizard + uninstaller, silent install/reinstall/uninstall verified,
  config preserved). Build: `ISCC.exe installer\muse-pc-terminal-bridge.iss`.
- Proper project structure: `src/ tests/ assets/fonts/ scripts/ docs/`,
  README + ARCHITECTURE + CHANGELOG.
- Installed layout `D:\Muse\projects\muse-pc-terminal-bridge\` with
  runtime `data/ cmd/queue/ cmd/results/ logs/ workspace/`; default
  working folder is project `workspace/`. Legacy flat/AppData layout
  still supported as fallback.

## 2.7.0 — 2026-12-25
- Clipboard-free command queue: Muse writes queue JSON, GUI claims only
  while authorized, writes result JSON. Paste+Run kept as fallback.

## 2.6.0 — 2026-12-25
- Start Menu shortcuts: Ctrl+Alt+T (you), Ctrl+Shift+O (Muse .lnk).

## 2.5.0 — 2026-12-25
- Both authorization routes (PIN + chat), 180-minute default window,
  configurable max, 30-minute default command timeout, bundled fonts.

## 2.3.0 — 2026-12-25
- Muse-like UI, keep-authorization-after-restart, Start with Windows.

## 2.2.0 — 2026-12-25
- Default working folder `D:\MuseTerminal`.

## 2.1.0 — 2026-12-25
- Wildcard allowlist entries (`curl*`, `*.exe`, `*`).

## 2.0.0 — 2026-12-25
- GUI Terminal Bridge, no network (supersedes v1 Tailscale agent, do not
  install v1).
