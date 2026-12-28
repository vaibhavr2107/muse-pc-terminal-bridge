#!/usr/bin/env python3
"""Installer for Muse PC Terminal Bridge (Windows, no admin needed).

Copies the project to D:\\Muse\\projects\\muse-pc-terminal-bridge
(or --target), preserving existing data/ cmd/ logs/ workspace/ on
upgrade, creates runtime folders and Start Menu shortcuts
(hotkey Ctrl+Shift+O).
Usage: py -3 installer\\install.py [--target PATH] [--startup]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
DEFAULT_TARGET = Path("D:/Muse/projects/muse-pc-terminal-bridge")
SHIP = ["src", "assets", "scripts", "tests", "docs", "installer"]
DOCS = ["README.md", "ARCHITECTURE.md", "CHANGELOG.md"]
RUNTIME = ["data", "cmd/queue", "cmd/results", "logs", "workspace"]


def install(target: Path, startup: bool = False) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    for name in SHIP:
        src = SOURCE / name
        if src.exists() and src.resolve() != (target / name).resolve():
            shutil.copytree(src, target / name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
    for name in DOCS:
        src = SOURCE / name
        if src.exists() and src.resolve() != (target / name).resolve():
            shutil.copy2(src, target / name)
    for sub in RUNTIME:  # created if missing, never overwritten
        (target / sub).mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        make_shortcuts(target, startup)
    return target


def _desktop_dir() -> Path:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                return Path(winreg.QueryValueEx(k, "Desktop")[0])
        except OSError:
            pass
    return Path.home() / "Desktop"

def make_shortcuts(target: Path, startup: bool) -> None:
    appdata = Path(os.environ.get("APPDATA")
                   or Path.home() / "AppData" / "Roaming")
    programs = appdata / "Microsoft/Windows/Start Menu/Programs"
    programs.mkdir(parents=True, exist_ok=True)
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw if pyw.exists() else exe)
    bridge = target / "src/bridge.py"
    parts = []
    for legacy in (programs / "Muse PC Terminal Bridge (Muse).lnk",
                   programs / "Muse Terminal Bridge.lnk",
                   programs / "Muse Terminal Bridge (Muse).lnk"):
        legacy.unlink(missing_ok=True)
    desktop = _desktop_dir()
    # Direct pythonw shortcuts: no .bat, so no console flash. Normal
    # shortcuts show the window; Startup launches in background mode.
    links = [(programs / "Muse PC Terminal Bridge.lnk",
              "CTRL+SHIFT+O", ""),
             (desktop / "Muse PC Terminal Bridge.lnk",
              "CTRL+SHIFT+O", "")]
    if startup:
        folder = programs / "Startup"
        folder.mkdir(parents=True, exist_ok=True)
        links.append((folder / "Muse PC Terminal Bridge.lnk",
                      "", " --background"))
    for lnk, hotkey, extra in links:
        parts.append(
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
            f"'{lnk}');$s.TargetPath='{runner}';"
            f"$s.Arguments='\"{bridge}\"{extra}';"
            f"$s.WorkingDirectory='{target}';"
            f"$s.Hotkey='{hotkey}';$s.Save();")
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                    "-Command", "".join(parts)], check=True, timeout=30,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW",
                                         0x08000000),
                   startupinfo=startupinfo)
    # Legacy .bat launchers flash a console window; remove them.
    for legacy_bat in (programs / "Muse PC Terminal Bridge.bat",
                       programs / "Startup" / "Muse PC Terminal Bridge.bat"):
        legacy_bat.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
    parser.add_argument("--startup", action="store_true",
                        help="also start with Windows (after login)")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        print("Python 3.10+ required, found", sys.version)
        return 1
    target = install(args.target, startup=args.startup)
    print(f"Installed Muse PC Terminal Bridge to {target}")
    print("Next: run scripts\\setup-pin.bat once (choose your PIN),")
    print("then scripts\\run-bridge.bat or press Ctrl+Shift+O.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
