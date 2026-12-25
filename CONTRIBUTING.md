# Contributing

Thanks for helping improve Muse PC Terminal Bridge.

## Ground rules
- **No network code.** The app must never open a port, socket, or HTTP
  client. Muse reaches it only through the local GUI and the local
  `cmd/queue/` files.
- **Authorization stays owner-controlled.** Nothing may let an agent
  authorize itself: PIN stays hashed, chat authorization stays explicit
  and audit-logged, Pause always works.
- Python 3.10+ standard library only. No new dependencies.
- Never commit runtime data: `data/`, `cmd/`, `logs/`, `workspace/`,
  `dist/`, config files, PINs, tokens, or audit logs.

## Develop
```
python -m unittest discover -s tests -v
python src/bridge.py            # GUI (Windows)
py -3 installer/install.py      # install to D:\Muse\projects\...
```

## Releases
1. Bump `VERSION` in `src/bridge_core.py` and `MyAppVersion` in
   `installer/muse-pc-terminal-bridge.iss` (keep them equal).
2. Add a `CHANGELOG.md` entry.
3. Tag `vX.Y.Z` and push the tag. The release workflow builds the zip
   and `MusePCTerminalBridge-Setup-X.Y.Z.exe` (Inno Setup on Windows)
   and publishes a GitHub Release.
