#!/usr/bin/env python3
"""Muse PC Terminal Bridge — GUI app for your Windows PC.

You install and authorize this app yourself. It has NO network code.
Muse sends commands clipboard-free through the local queue folder; the
window runs in the background (minimized, no focus steal, child console
programs get no terminal window) and Ctrl+Shift+O shows it again.
Authorization requires your PIN, typed by
him, so Muse cannot authorize itself. The app starts PAUSED every launch,
unless you ticked "keep authorization after restart" while authorizing
and that window has not expired yet.

Usage:
  py -3 bridge.py set-pin    one-time: set the authorization PIN
  pyw -3 bridge.py           run the GUI (no console window)
"""

from __future__ import annotations

import argparse
import getpass
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

import bridge_core as core

# Design system adapted from elenagonci.com: white/#fafafa ground, black
# ink, black/55 muted, iOS-style gradient icon tiles, rounded-2xl soft
# cards (black 3% fill, black 6% border), Bricolage Grotesque type.
BG = "#FFFFFF"
CARD = "#FFFFFF"
INPUT_BG = "#FFFFFF"
BORDER = "#ECECEC"
INK = "#111111"
MUTED = "#737373"
ACCENT = "#2E7CF6"
ACCENT_DARK = "#1E6AE0"
BTN_BG = "#F0F0F0"
BTN_HOVER = "#E5E5E5"
GREEN = "#15803D"
GREEN_BG = "#E7F6EC"
RED = "#D92D20"
RED_BG = "#FDECEA"
AMBER = "#B54708"
AMBER_BG = "#FEF3E2"
# iOS gradient icon tiles (top, bottom)
TILE_BLUE = ("#5FB0FF", "#2E7CF6")
TILE_PURPLE = ("#C489FB", "#8231E8")
TILE_PINK = ("#FF7A93", "#F92D50")
TILE_GREEN = ("#4FDE73", "#1FB84A")
FONT = "Instrument Sans"
HEADING = "Sora"
CARD_TITLE = "Space Grotesk"
BANNER_FONT = "Instrument Sans"
SUB_FONT = "Instrument Sans"
MONO = "Anonymous Pro"


def load_bundled_fonts() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
        for font_file in sorted(fonts_dir.glob("*.ttf")):
            # FR_PRIVATE = 0x10: usable by this process only.
            ctypes.windll.gdi32.AddFontResourceExW(str(font_file), 0x10, 0)
    except Exception:
        pass


def cmd_set_pin(config_path: Path) -> int:
    config = core.load_or_create_config(config_path)
    print("Set the PIN you will type in the GUI to authorize Muse.")
    print("Muse must not know this PIN. Minimum 6 characters.")
    pin = getpass.getpass("New PIN: ")
    if len(pin) < 6:
        print("PIN too short.")
        return 1
    if pin != getpass.getpass("Repeat PIN: "):
        print("PINs do not match.")
        return 1
    config["pin"] = core.hash_pin(pin)
    core.save_config(config_path, config)
    print(f"PIN saved (hashed) in {config_path}")
    print("Now run the GUI:  pyw -3 bridge.py   (or double-click run-bridge.bat)")
    return 0


def _shortcut_bat_text() -> str:
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw if pyw.exists() else exe)
    bridge = Path(__file__).resolve()
    return f'@echo off\r\nstart "" "{runner}" "{bridge}"\r\n'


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

def set_hotkey_shortcut(enabled: bool, startup: bool = False) -> None:
    """Create/remove Start Menu shortcuts with hotkeys.

    One hotkey: Ctrl+Shift+O, on Start Menu + Desktop shortcuts
    (Windows only honours shortcut hotkeys in those places, and a
    duplicate shortcut with the same hotkey breaks registration).
    Device control cannot press global hotkeys, so Muse opens the
    .lnk from the Programs folder instead.
    """
    if os.name != "nt":
        return
    appdata = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    programs = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    desktop = _desktop_dir()
    # Normal shortcuts show/focus the window; the Startup shortcut
    # launches straight into background mode (minimized, no focus).
    shortcuts = [
        (programs / "Muse PC Terminal Bridge.lnk", "CTRL+SHIFT+O", ""),
        (desktop / "Muse PC Terminal Bridge.lnk", "CTRL+SHIFT+O", ""),
    ]
    if startup:
        shortcuts.append(
            (programs / "Startup" / "Muse PC Terminal Bridge.lnk",
             "", " --background"))
    # Remove legacy duplicate-hotkey shortcuts that break registration.
    for legacy in (programs / "Muse PC Terminal Bridge (Muse).lnk",
                   programs / "Muse Terminal Bridge.lnk",
                   programs / "Muse Terminal Bridge (Muse).lnk"):
        try:
            legacy.unlink()
        except FileNotFoundError:
            pass
    # Legacy .bat launchers flash a console window; remove them.
    for legacy_bat in (programs / "Muse PC Terminal Bridge.bat",
                       programs / "Startup" / "Muse PC Terminal Bridge.bat"):
        try:
            legacy_bat.unlink()
        except FileNotFoundError:
            pass
    if not enabled:
        for lnk, _hotkey, _extra in shortcuts:
            try:
                lnk.unlink()
            except FileNotFoundError:
                pass
        startup_lnk = (programs / "Startup"
                       / "Muse PC Terminal Bridge.lnk")
        try:
            startup_lnk.unlink()
        except FileNotFoundError:
            pass
        return
    import base64
    import subprocess
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw if pyw.exists() else exe)
    bridge = Path(__file__).resolve()
    parts = []
    for lnk, hotkey, extra in shortcuts:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        parts.append(
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
            f"'{lnk}');"
            f"$s.TargetPath='{runner}';"
            f"$s.Arguments='\"{bridge}\"{extra}';"
            f"$s.WorkingDirectory='{bridge.parent}';"
            f"$s.Hotkey='{hotkey}';"
            f"$s.Description='Muse PC Terminal Bridge ({hotkey})';"
            "$s.Save();"
        )
    script = "".join(parts)
    encoded = base64.b64encode(script.encode("utf-16le")).decode()
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive",
         "-EncodedCommand", encoded],
        check=True, timeout=30, capture_output=True, text=True,
        **core.hidden_subprocess_kwargs(),
    )


def set_start_with_windows(enabled: bool) -> None:
    """Start Menu/Desktop Ctrl+Shift+O shortcuts (show window) plus a
    Startup shortcut that launches minimized in background mode.
    Direct pythonw .lnk targets: no .bat, so no console flash."""
    set_hotkey_shortcut(enabled, startup=enabled)


class RoundedButton(tk.Label):
    """Smooth pill button: pre-rendered anti-aliased PNG per label/state
    (Tk canvas arcs are jagged)."""

    def __init__(self, parent, text, command=None, primary=False,
                 state="normal", width=None):
        self._text, self._command = text, command
        self._primary, self._state = primary, state
        self._images = {}
        super().__init__(parent, bg=CARD, bd=0,
                         cursor="hand2" if state == "normal" else "")
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda _e: self._show("hover"))
        self.bind("<Leave>", lambda _e: self._show())
        self._show()

    def _image(self, state):
        if state not in self._images:
            import re
            slug = re.sub(r"[^a-z0-9]+", "-", self._text.lower()).strip("-")
            path = (Path(__file__).resolve().parent.parent / "assets"
                    / "buttons" / f"{slug}-{state}.png")
            self._images[state] = tk.PhotoImage(file=str(path))
        return self._images[state]

    def _show(self, hover=None):
        state = "disabled" if self._state == "disabled" else (hover or "normal")
        super().config(image=self._image(state))

    def _click(self, _event):
        if self._state != "disabled" and self._command:
            self._command()

    def config(self, **kw):
        if "state" in kw:
            self._state = kw.pop("state")
            kw["cursor"] = "" if self._state == "disabled" else "hand2"
            super().config(**kw)
            self._show()
        elif kw:
            super().config(**kw)


_CARD_ICONS = {
    "Authorization": ("key", TILE_PURPLE),
    "Command": ("play", TILE_GREEN),
    "Output": ("list", TILE_PINK),
}


class BridgeApp:
    def __init__(self, root: tk.Tk, config_path: Path,
                 start_background: bool = False):
        self.root = root
        self.config_path = config_path
        self.config = core.load_or_create_config(config_path)
        self.state = core.BridgeState(self.config, config_path)
        self.results: queue.Queue = queue.Queue()
        self.running = False
        self.start_background = start_background
        self.focus_signal = config_path.parent / "focus.signal"

        root.title("Muse PC Terminal Bridge")
        root.geometry("1160x860")
        root.minsize(1040, 700)
        root.configure(bg=BG)
        self._style()

        main = tk.Frame(root, bg=BG, padx=18, pady=14)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        # Header: iOS-style gradient icon tile + extrabold title.
        header = tk.Frame(main, bg=BG)
        header.grid(row=0, column=0, sticky="ew")
        self._icon_tile(header, "terminal", TILE_BLUE).pack(side="left", padx=(0, 10))
        tk.Label(header, text="Muse PC Terminal Bridge", bg=BG, fg=INK,
                 font=(HEADING, 20, "bold"), anchor="w").pack(side="left")
        self.version_label = tk.Label(
            main,
            text=f"v{core.VERSION}  ·  local only  ·  no network  ·  "
                 "you authorize, Muse runs commands here",
            bg=BG, fg=MUTED, font=(SUB_FONT, 10), anchor="w")
        self.version_label.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        self.banner = tk.Label(main, text="", font=(BANNER_FONT, 12, "bold"),
                               bg=RED_BG, fg=RED, pady=10,
                               highlightbackground=BORDER, highlightthickness=1)
        self.banner.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        # Authorization card
        auth = self._card(
            main, "Authorization — PIN pre-authorize, or Muse chat instruction",
            row=3)
        ttk.Label(auth, text="PIN:").grid(row=0, column=0, padx=8, pady=10)
        self.pin_entry = tk.Entry(auth, show="*", width=12, font=(FONT, 11), relief="flat", bg=INPUT_BG, fg=INK, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        self.pin_entry.grid(row=0, column=1, padx=6, pady=10)
        ttk.Label(auth, text="Minutes:").grid(row=0, column=2, padx=6, pady=10)
        max_minutes = int(self.config.get("max_authorize_minutes")
                          or core.MAX_AUTHORIZE_MINUTES)
        self.minutes = tk.Spinbox(auth, from_=5, to=max_minutes, increment=15,
                                  width=6, font=(FONT, 11), relief="flat", bd=0, bg=INPUT_BG, fg=INK, buttonbackground=BTN_BG, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        self.minutes.delete(0, "end")
        self.minutes.insert(
            0, str(int(self.config.get("default_authorize_minutes")
                       or core.DEFAULT_AUTHORIZE_MINUTES)))
        self.minutes.grid(row=0, column=3, padx=6, pady=10)
        self.btn_allow = RoundedButton(
            auth, text="Authorize Allowlist", primary=True,
            command=lambda: self.authorize("allowlist"))
        self.btn_allow.grid(row=0, column=4, padx=6, pady=10)
        self.btn_term = RoundedButton(
            auth, text="Authorize Terminal (PowerShell)",
            command=lambda: self.authorize("terminal"))
        self.btn_term.grid(row=0, column=5, padx=6, pady=10)
        self.btn_pause = RoundedButton(auth, text="Pause Now", command=self.pause)
        self.btn_pause.grid(row=0, column=6, padx=6, pady=10)

        ttk.Label(auth, text="Via Muse chat (no PIN):").grid(
            row=1, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 8))
        self.btn_chat_allow = RoundedButton(
            auth, text="Authorize Allowlist via Chat",
            command=lambda: self.authorize_chat("allowlist"))
        self.btn_chat_allow.grid(row=1, column=2, columnspan=2, padx=6,
                                 pady=(0, 8))
        self.btn_chat_term = RoundedButton(
            auth, text="Authorize Terminal via Chat",
            command=lambda: self.authorize_chat("terminal"))
        self.btn_chat_term.grid(row=1, column=4, columnspan=2, padx=6,
                                pady=(0, 8))
        ttk.Label(auth, text="Muse clicks these only after your chat instruction",
                  font=(FONT, 9)).grid(row=1, column=6, padx=6, pady=(0, 8))

        self.persist_var = tk.BooleanVar(value=False)
        self.persist_check = tk.Checkbutton(
            auth, text="Keep authorization after restart (until expiry)",
            variable=self.persist_var, bg=CARD, fg=INK, activebackground=CARD, selectcolor="white", font=(FONT, 9), relief="flat", bd=0, highlightthickness=0)
        self.persist_check.grid(row=2, column=0, columnspan=4, sticky="w",
                                padx=8, pady=(0, 10))
        self.startup_var = tk.BooleanVar(
            value=bool(self.config.get("start_with_windows")))
        self.startup_check = tk.Checkbutton(
            auth, text="Start with Windows + Ctrl+Shift+O shortcut",
            variable=self.startup_var, command=self.toggle_startup, bg=CARD, fg=INK, activebackground=CARD, selectcolor="white", font=(FONT, 9), relief="flat", bd=0, highlightthickness=0)
        self.startup_check.grid(row=2, column=4, columnspan=3, sticky="w",
                                padx=8, pady=(0, 10))

        # Allowlist editor: edit + save here, applies immediately.
        auth.columnconfigure(1, weight=1)
        ttk.Label(auth, text="Allowlist:").grid(
            row=3, column=0, sticky="w", padx=8, pady=(0, 10))
        self.allowlist_entry = tk.Entry(
            auth, font=(MONO, 10), relief="flat", bg=INPUT_BG, fg=INK,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT)
        self.allowlist_entry.insert(
            0, ", ".join(self.config.get("allowed_programs") or []))
        self.allowlist_entry.grid(row=3, column=1, columnspan=4, sticky="ew",
                                  padx=6, pady=(0, 10))
        self.btn_save_allowlist = RoundedButton(
            auth, text="Save Allowlist", primary=True,
            command=self.save_allowlist)
        self.btn_save_allowlist.grid(row=3, column=5, padx=6, pady=(0, 10))
        ttk.Label(auth, text="comma separated, * = any program",
                  font=(FONT, 8)).grid(row=3, column=6, padx=6, pady=(0, 10))

        # Background mode: queued commands never show/focus this window,
        # child console programs get no terminal window, close minimizes
        # instead of quitting. Ctrl+Shift+O brings the window back.
        self.background_var = tk.BooleanVar(
            value=bool(self.config.get("run_in_background", True)))
        self.background_check = tk.Checkbutton(
            auth,
            text="Run in background (no focus steal; close hides window, "
                 "Ctrl+Shift+O shows it; uncheck + close to quit)",
            variable=self.background_var, command=self.toggle_background,
            bg=CARD, fg=INK, activebackground=CARD, selectcolor="white",
            font=(FONT, 9), relief="flat", bd=0, highlightthickness=0)
        self.background_check.grid(row=4, column=0, columnspan=7,
                                   sticky="w", padx=8, pady=(0, 10))

        # Command card
        cmd_frame = self._card(
            main, "Command — Muse queues clipboard-free, or paste + Run", row=4)
        cmd_frame.columnconfigure(1, weight=1)
        self.command = tk.Text(cmd_frame, height=4, font=(MONO, 12), wrap="word",
                               bg=INPUT_BG, fg=INK, relief="flat", bd=0,
                               highlightthickness=1, highlightcolor=ACCENT,
                               highlightbackground=BORDER, padx=8, pady=6)
        self.command.grid(row=0, column=0, columnspan=5, sticky="ew", padx=10, pady=10)
        ttk.Label(cmd_frame, text="Folder:").grid(row=1, column=0, sticky="w", padx=10)
        self.cwd = tk.Entry(cmd_frame, font=(FONT, 10), relief="flat", bg=INPUT_BG, fg=INK, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        self.cwd.insert(0, self.config["allowed_roots"][0])
        self.cwd.grid(row=1, column=1, sticky="ew", padx=8, pady=8)
        self.btn_run = RoundedButton(cmd_frame, text="Run", primary=True,
                                     command=self.run_command)
        self.btn_run.grid(row=1, column=2, padx=6, pady=8)
        RoundedButton(cmd_frame, text="Paste Command",
                   command=self.paste_command).grid(row=1, column=3, padx=6, pady=8)
        RoundedButton(cmd_frame, text="Clear",
                   command=lambda: self.command.delete("1.0", "end")).grid(
                       row=1, column=4, padx=6, pady=8)
        self.btn_stop = RoundedButton(cmd_frame, text="Stop Running Command",
                                   command=self.stop_command, state="disabled")
        self.btn_stop.grid(row=2, column=2, columnspan=3, padx=6,
                           pady=(0, 10), sticky="ew")

        # Output card
        out_frame = self._card(main, "Output — Muse reads here", row=5, expand=True)
        main.rowconfigure(5, weight=1)
        out_frame.columnconfigure(0, weight=1)
        out_frame.rowconfigure(0, weight=1)
        self.output = scrolledtext.ScrolledText(
            out_frame, font=(MONO, 11), wrap="word", state="disabled",
            bg=INPUT_BG, fg=INK, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, padx=8, pady=6)
        self.output.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        RoundedButton(out_frame, text="Copy Output",
                   command=self.copy_output).grid(row=1, column=0, padx=10,
                                                  pady=(0, 10))

        tk.Label(
            main,
            text=(f"Muse PC Terminal Bridge v{core.VERSION}   |   "
                  f"Audit log: {self.state.audit_path}   |   "
                  f"Last output: {self.state.last_output_path}"),
            bg=BG, fg=MUTED, font=(FONT, 9), wraplength=960, anchor="w",
        ).grid(row=6, column=0, sticky="ew", pady=(10, 0))

        if not self.config.get("pin"):
            self.show_output(
                "SETUP NEEDED: No PIN is set yet.\n"
                "Close this window, run setup-pin.bat "
                "(or: py -3 bridge.py set-pin), then start the app again.\n"
                "Authorization is disabled until a PIN exists, so Muse "
                "cannot authorize itself."
            )
            self.btn_allow.config(state="disabled")
            self.btn_term.config(state="disabled")
        elif self.state.status()["authorized"]:
            self.show_output(
                "Authorization restored after restart "
                f"({self.state.status()['mode']} mode). "
                "Pause Now revokes it immediately."
            )

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_banner()
        self.root.after(500, self.tick)
        # Start minimized when launched for background use, or when a
        # persisted authorization is already active in background mode:
        # Muse can queue commands without the window ever taking focus.
        # A paused normal launch still shows, so you can authorize.
        if self.start_background or (
                self.background_var.get()
                and self.state.status()["authorized"]):
            # Iconify now and again once mapped: iconifying a still-
            # withdrawn window is lost when mainloop maps it on Windows.
            self.root.iconify()
            self.root.after(150, self.root.iconify)
        else:
            self.root.deiconify()

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=(FONT, 10), background=CARD, foreground=INK)
        style.configure("TLabel", background=CARD, foreground=INK)
        style.configure("TCheckbutton", background=CARD, foreground=INK,
                        font=(FONT, 10))
        style.configure("TButton", font=(FONT, 11), padding=(12, 7),
                        background="#F1E9DF", foreground=INK,
                        bordercolor=BORDER, relief="flat")
        style.map("TButton",
                  background=[("active", "#E8DCCB"), ("disabled", "#EFEAE3")],
                  foreground=[("disabled", MUTED)])
        style.configure("Accent.TButton", font=(FONT, 11, "bold"),
                        background=ACCENT, foreground="white", relief="flat")
        style.map("Accent.TButton",
                  background=[("active", ACCENT_DARK), ("disabled", "#D8C7B8")],
                  foreground=[("disabled", "white")])
        style.configure("TEntry", fieldbackground=INPUT_BG, bordercolor=BORDER,
                        padding=5)

    def _icon_tile(self, parent, glyph, tile, size=44):
        if not hasattr(self, "_icon_cache"):
            self._icon_cache = {}
        key = (glyph, size)
        if key not in self._icon_cache:
            path = Path(__file__).resolve().parent.parent / "assets" / "icons" / f"{glyph}-{size}.png"
            self._icon_cache[key] = tk.PhotoImage(file=str(path))
        return tk.Label(parent, image=self._icon_cache[key],
                        bg=BG if size > 30 else CARD, bd=0)

    def _card(self, parent, title: str, row: int, expand: bool = False):
        outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER,
                         highlightthickness=1, padx=10, pady=8)
        outer.grid(row=row, column=0, sticky="nsew" if expand else "ew",
                   pady=(0, 12))
        outer.columnconfigure(0, weight=1)
        head = tk.Frame(outer, bg=CARD)
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 4))
        glyph, tile = _CARD_ICONS.get(title.split(" —")[0], ("terminal", TILE_BLUE))
        self._icon_tile(head, glyph, tile, size=28).pack(side="left", padx=(0, 7))
        tk.Label(head, text=title, bg=CARD, fg=INK,
                 font=(CARD_TITLE, 10, "bold"), anchor="w").pack(side="left")
        frame = tk.Frame(outer, bg=CARD)
        frame.grid(row=1, column=0, sticky="nsew")
        if expand:
            outer.rowconfigure(1, weight=1)
        return frame

    # -- background / focus --------------------------------------------------
    def show_window(self):
        """Explicit show (Ctrl+Shift+O relaunch): restore + focus."""
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(300, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

    def hide_to_background(self, reason: str = "app_hidden_background"):
        """Minimize to taskbar; queue keeps running, focus stays yours."""
        self.state.audit({"event": reason})
        self.root.iconify()

    def toggle_background(self):
        enabled = bool(self.background_var.get())
        self.config["run_in_background"] = enabled
        try:
            core.save_config(self.config_path, self.config)
        except OSError:
            pass
        self.state.audit({"event": "run_in_background_toggled",
                          "enabled": enabled})
        if enabled:
            self.root.after(400, lambda: self.hide_to_background(
                "app_hidden_background_toggle"))

    def poll_signal(self):
        """Second launch signals: show / background / quit, via file."""
        try:
            if not self.focus_signal.exists():
                return
            action = self.focus_signal.read_text(
                encoding="utf-8").strip().lower()
            self.focus_signal.unlink()
        except OSError:
            return
        if action == "background":
            self.hide_to_background("app_hidden_background_signal")
        elif action == "quit":
            self.state.audit({"event": "app_quit_signal"})
            self.root.destroy()
        else:  # "show" / legacy "focus"
            self.show_window()

    # -- authorization -------------------------------------------------------
    def authorize(self, mode: str):
        pin = self.pin_entry.get()
        self.pin_entry.delete(0, "end")
        if not core.verify_pin(pin, self.config.get("pin")):
            self.state.audit({"event": "authorize_failed_bad_pin", "mode": mode})
            messagebox.showerror("Wrong PIN", "Authorization denied: wrong PIN.")
            return
        minutes = self._minutes_value()
        if mode == "terminal" and not messagebox.askyesno(
            "Authorize Terminal?",
            "Terminal mode lets Muse run full PowerShell commands as your user "
            f"for {int(minutes)} minutes.\n\nAuthorize?",
        ):
            return
        self.state.authorize(mode, minutes, persist=bool(self.persist_var.get()),
                             via="pin")
        self.refresh_banner()
        if self.background_var.get():
            self.root.after(800, lambda: self.hide_to_background(
                "app_hidden_after_authorize"))

    def _minutes_value(self) -> float:
        try:
            return float(self.minutes.get())
        except ValueError:
            return float(self.config.get("default_authorize_minutes")
                         or core.DEFAULT_AUTHORIZE_MINUTES)

    def authorize_chat(self, mode: str):
        """No-PIN route: Muse clicks this only after your chat instruction.

        The app cannot verify the chat itself; the audit log records
        authorized_via_chat so every use is visible afterwards.
        """
        if not self.config.get("allow_chat_authorization", True):
            messagebox.showerror(
                "Chat authorization disabled",
                "allow_chat_authorization is false in config.json.")
            return
        self.state.authorize(mode, self._minutes_value(),
                             persist=bool(self.persist_var.get()), via="chat")
        self.refresh_banner()
        if self.background_var.get():
            self.root.after(800, lambda: self.hide_to_background(
                "app_hidden_after_authorize"))

    def save_allowlist(self):
        programs = [p.strip() for p in
                    self.allowlist_entry.get().replace(";", ",").split(",")
                    if p.strip()]
        if not programs:
            messagebox.showerror("Allowlist empty",
                                 "Add at least one program, e.g. curl.exe, git*")
            return
        if "*" in programs and not messagebox.askyesno(
            "Allow any program?",
            "'*' lets Muse run any plain program name (powershell, python, "
            "cmd included) while authorized. Save anyway?"):
            return
        self.config["allowed_programs"] = programs
        core.save_config(self.config_path, self.config)
        self.state.audit({"event": "allowlist_updated_via_ui",
                          "allowed_programs": programs})
        self.show_output("Allowlist saved and active now (no restart needed):\n"
                         + ", ".join(programs))

    def pause(self):
        self.state.pause()
        self.refresh_banner()

    def toggle_startup(self):
        enabled = bool(self.startup_var.get())
        try:
            set_start_with_windows(enabled)
        except OSError as exc:
            messagebox.showerror("Start with Windows", f"Could not update: {exc}")
            self.startup_var.set(not enabled)
            return
        self.config["start_with_windows"] = enabled
        try:
            core.save_config(self.config_path, self.config)
        except OSError:
            pass
        self.state.audit({"event": "start_with_windows_toggled", "enabled": enabled})

    def refresh_banner(self):
        status = self.state.status()
        if not status["authorized"]:
            text, bg, fg = "PAUSED — Muse cannot run commands", RED_BG, RED
        elif status["mode"] == "allowlist":
            text = (f"AUTHORIZED: ALLOWLIST ONLY — {status['seconds_remaining'] // 60} min "
                    f"{status['seconds_remaining'] % 60:02d}s left")
            bg, fg = GREEN_BG, GREEN
        else:
            text = (f"AUTHORIZED: TERMINAL (full PowerShell) — "
                    f"{status['seconds_remaining'] // 60} min "
                    f"{status['seconds_remaining'] % 60:02d}s left")
            bg, fg = AMBER_BG, AMBER
        self.banner.config(text=text, bg=bg, fg=fg)
        lock = "disabled" if status["authorized"] else "normal"
        if self.config.get("pin"):
            for widget in (self.btn_allow, self.btn_term, self.pin_entry,
                           self.minutes, self.persist_check,
                           self.btn_chat_allow, self.btn_chat_term):
                widget.config(state=lock)

    # -- command execution ---------------------------------------------------
    def paste_command(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            return
        self.command.delete("1.0", "end")
        self.command.insert("1.0", text.strip())

    def run_command(self):
        if self.running:
            return
        command = self.command.get("1.0", "end").strip()
        cwd = self.cwd.get().strip() or None
        self._start(command, cwd, item=None)

    def _start(self, command, cwd, item):
        self.running = True
        self.btn_run.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.show_output(f"RUNNING: {command}\n(wait for STATUS: DONE)")

        def worker():
            try:
                result = core.execute(self.state, command, cwd)
                self.results.put(("ok", core.format_result(result), item))
            except ValueError as exc:
                self.results.put(("denied", f"DENIED: {exc}", item))
            except Exception as exc:
                self.results.put(("error", f"ERROR: {exc!r}", item))

        threading.Thread(target=worker, daemon=True).start()

    def poll_queue(self):
        """Clipboard-free channel: Muse drops JSON in the queue folder."""
        if self.running:
            return
        item = core.claim_next_queue_item(self.state)
        if not item:
            return
        self.command.delete("1.0", "end")
        self.command.insert("1.0", item["command"])
        folder = str(item.get("folder") or "").strip()
        if folder:
            self.cwd.delete(0, "end")
            self.cwd.insert(0, folder)
        self._start(item["command"], folder or self.cwd.get().strip() or None,
                    item=item)

    def stop_command(self):
        if core.stop_current(self.state):
            self.show_output("STOPPED by button. Waiting for process to exit...")

    def copy_output(self):
        text = self.output.get("1.0", "end").strip()
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def show_output(self, text: str):
        self.output.config(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.config(state="disabled")

    def tick(self):
        try:
            while True:
                kind, text, item = self.results.get_nowait()
                self.show_output(text)
                self.running = False
                self.btn_run.config(state="normal")
                self.btn_stop.config(state="disabled")
                if item:
                    core.complete_queue_item(self.state, item, kind, text)
        except queue.Empty:
            pass
        self.poll_signal()
        self.poll_queue()
        self.refresh_banner()
        self.root.after(500, self.tick)

    def on_close(self):
        if self.background_var.get():
            # Background mode: X minimizes, app + queue keep running.
            # Uncheck "Run in background" first to actually quit.
            self.hide_to_background("app_hidden_background_close")
            return
        # Do not clear a persisted authorization here: surviving a restart
        # is its whole point. Pause Now is the explicit revoke.
        if self.config.get("persisted_authorization"):
            self.state.audit({"event": "app_closed_authorization_kept"})
        else:
            self.state.audit({"event": "app_closed"})
        self.root.destroy()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Muse PC Terminal Bridge GUI")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--background", action="store_true",
                        help="start minimized; if already running, hide it")
    parser.add_argument("--quit", action="store_true",
                        help="ask the running instance to quit")
    parser.add_argument("command", nargs="?", choices=["set-pin"], default=None)
    args = parser.parse_args(argv)
    config_path = args.config or core.default_config_path()
    if args.command == "set-pin":
        return cmd_set_pin(config_path)
    # Single instance: a second launch signals the running window
    # instead of opening another session. Ctrl+Shift+O (normal launch)
    # shows/focuses it; --background hides it; --quit closes it.
    lock_path = config_path.parent / "instance.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = open(lock_path, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        action = ("quit" if args.quit else
                  "background" if args.background else "show")
        (config_path.parent / "focus.signal").write_text(
            action, encoding="utf-8")
        return 0
    if args.quit:
        return 0
    load_bundled_fonts()
    root = tk.Tk()
    root.withdraw()  # no focus flash while building; app decides show/hide
    BridgeApp(root, config_path, start_background=args.background)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
