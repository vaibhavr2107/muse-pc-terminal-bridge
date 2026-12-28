#!/usr/bin/env python3
"""Core logic for the Muse PC Terminal Bridge GUI app.

No network code at all. After you authorize a time-boxed window
(PIN or chat instruction), Muse sends commands clipboard-free by writing
a JSON file into the local queue folder; the GUI polls it, runs the
command under the same authorization/allowlist checks, and writes a
result JSON. Pasting into the window still works as a fallback.
"""

from __future__ import annotations

import fnmatch
import hashlib
import hmac
import json
import os
import secrets
import shlex
import signal
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

VERSION = "2.14.0"
QUEUE_MAX_AGE_SECONDS = 3600
# Installed layout (see ARCHITECTURE.md):
#   D:\Muse\projects\muse-pc-terminal-bridge\
#     src\ assets\ scripts\ tests\ docs\   (code, shipped)
#     data\config.json                    (your config, never shipped)
#     cmd\queue\ cmd\results\             (clipboard-free command channel)
#     logs\audit.log logs\last-output.txt
#     workspace\                          (default working folder)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
STRUCTURED_INSTALL = PROJECT_ROOT.name in (
    "muse-pc-terminal-bridge", "nightfury-terminal-bridge")  # legacy name
PREFERRED_WORK_FOLDER = (
    PROJECT_ROOT / "workspace" if STRUCTURED_INSTALL
    else Path("D:/MuseTerminal"))
# Default window is 3 hours for queued/long-running tasks; you can
# raise max_authorize_minutes in config.json (hard ceiling 24 hours).
DEFAULT_AUTHORIZE_MINUTES = 180
MAX_AUTHORIZE_MINUTES = 720
HARD_MAX_AUTHORIZE_MINUTES = 1440
MAX_COMMAND_CHARS = 8000

DEFAULT_PROGRAMS_WINDOWS = [
    "whoami.exe", "hostname.exe", "ipconfig.exe",
    "tasklist.exe", "systeminfo.exe", "where.exe",
]
DEFAULT_PROGRAMS_POSIX = ["whoami", "hostname", "id", "uname", "ls", "pwd"]


def default_config_dir() -> Path:
    if STRUCTURED_INSTALL:
        return PROJECT_ROOT / "data"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "MuseTerminalBridge"
    return Path.home() / ".local" / "share" / "muse-terminal-bridge"


def default_config_path() -> Path:
    env = os.environ.get("MTB_CONFIG")
    return Path(env) if env else default_config_dir() / "config.json"


# -- PIN (so Muse, controlling the window, cannot authorize itself) --------

def hash_pin(pin: str, salt_hex: str | None = None) -> dict:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 200_000)
    return {"salt": salt.hex(), "hash": digest.hex(), "iterations": 200_000}


def verify_pin(pin: str, stored: dict | None) -> bool:
    if not stored or not pin:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"),
        bytes.fromhex(stored["salt"]), int(stored.get("iterations", 200_000)),
    )
    return hmac.compare_digest(digest.hex(), stored["hash"])


# -- Config ------------------------------------------------------------------

def default_allowed_roots() -> list[str]:
    """Project workspace first (GUI default folder), home second."""
    home = str(Path.home())
    if STRUCTURED_INSTALL or (os.name == "nt" and Path("D:/").exists()):
        return [str(PREFERRED_WORK_FOLDER), home]
    return [home]


def make_default_config() -> dict:
    return {
        "version": 2,
        "pin": None,
        "allowed_programs": (
            DEFAULT_PROGRAMS_WINDOWS if os.name == "nt" else DEFAULT_PROGRAMS_POSIX
        ),
        "allowed_roots": default_allowed_roots(),
        # Long-running queued tasks: 30 min default per command, up to 2 h.
        "default_timeout_seconds": 1800,
        "max_timeout_seconds": 7200,
        "max_output_bytes": 262144,
        # Only set when you tick "keep authorization after restart"
        # while authorizing with his PIN. Cleared on Pause/close/expiry.
        "persisted_authorization": None,
        "start_with_windows": False,
        "default_authorize_minutes": DEFAULT_AUTHORIZE_MINUTES,
        "max_authorize_minutes": MAX_AUTHORIZE_MINUTES,
        # Both routes stay available: PIN pre-authorization, and chat
        # authorization Muse clicks only after you instruct it.
        "allow_chat_authorization": True,
        # Background mode: window minimizes/hides instead of taking focus,
        # queued commands run without showing the window, and child
        # console programs are created with no console window at all.
        "run_in_background": True,
    }


def migrate_allowed_roots(config: dict, home: Path | None = None,
                          work_folder: Path | None = None) -> bool:
    """Upgrade the old home-only default to D:\\MuseTerminal + home.

    Only the untouched old default is migrated; custom roots are left
    exactly as you set them. Returns True if config changed.
    """
    home = home or Path.home()
    work_folder = work_folder or PREFERRED_WORK_FOLDER
    roots = config.get("allowed_roots") or []
    if roots == [str(home)] and work_folder.parent.exists():
        config["allowed_roots"] = [str(work_folder), str(home)]
        return True
    # Structured install: put project workspace first, keep existing roots
    # (incl. legacy D:\MuseTerminal) so nothing you set is dropped.
    if (STRUCTURED_INSTALL and work_folder == PREFERRED_WORK_FOLDER
            and str(work_folder) not in roots
            and work_folder.parent.exists()):
        config["allowed_roots"] = [str(work_folder), *roots]
        return True
    return False


def ensure_work_folder(config: dict, config_path: Path | None = None) -> None:
    """Create the project workspace / legacy work folder if missing."""
    for root in config.get("allowed_roots") or []:
        path = Path(root)
        if path in (PREFERRED_WORK_FOLDER, Path("D:/MuseTerminal")) \
                and path.parent.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass
    if (STRUCTURED_INSTALL and config_path is not None
            and config_path.parent == PROJECT_ROOT / "data"):
        for sub in ("data", "cmd/queue", "cmd/results", "logs", "workspace"):
            try:
                (PROJECT_ROOT / sub).mkdir(parents=True, exist_ok=True)
            except OSError:
                pass


def save_config(path: Path, config: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(tmp, 0o600)
    tmp.replace(path)
    if os.name != "nt":
        os.chmod(path, 0o600)


def load_or_create_config(path: Path) -> dict:
    if path.exists():
        config = json.loads(path.read_text(encoding="utf-8"))
        merged = {**make_default_config(), **config}
        changed = migrate_allowed_roots(merged)
        # Upgrade untouched old timeout defaults for long-running tasks.
        if (merged.get("default_timeout_seconds") == 30
                and merged.get("max_timeout_seconds") == 120):
            merged["default_timeout_seconds"] = 1800
            merged["max_timeout_seconds"] = 7200
            changed = True
        if changed:
            save_config(path, merged)
        ensure_work_folder(merged, path)
        return merged
    config = make_default_config()
    ensure_work_folder(config, path)
    save_config(path, config)
    return config


# -- Authorization state -----------------------------------------------------

class BridgeState:
    """mode: None (paused) | 'allowlist' | 'terminal'"""

    def __init__(self, config: dict, config_path: Path):
        self.config = config
        self.config_path = config_path
        if config_path.parent.name == "data":
            root = config_path.parent.parent
            self.audit_path = root / "logs" / "audit.log"
            self.last_output_path = root / "logs" / "last-output.txt"
            self.queue_dir = root / "cmd" / "queue"
            self.results_dir = root / "cmd" / "results"
        else:  # legacy flat layout (AppData)
            self.audit_path = config_path.parent / "audit.log"
            self.last_output_path = config_path.parent / "last-output.txt"
            self.queue_dir = config_path.parent / "queue"
            self.results_dir = config_path.parent / "results"
        self.lock = threading.Lock()
        self.mode: str | None = None
        self.until = 0.0
        self.current_proc: subprocess.Popen | None = None
        self._restore_persisted()

    def _restore_persisted(self) -> None:
        persisted = self.config.get("persisted_authorization") or {}
        mode = persisted.get("mode")
        until_epoch = float(persisted.get("until_epoch") or 0)
        remaining = until_epoch - time.time()
        if mode in ("allowlist", "terminal") and remaining > 0:
            self.mode = mode
            self.until = time.monotonic() + remaining
            self.audit({"event": "authorization_restored_after_restart",
                        "mode": mode, "seconds_remaining": int(remaining)})
        elif persisted:
            self.config["persisted_authorization"] = None
            try:
                save_config(self.config_path, self.config)
            except OSError:
                pass

    def authorize(self, mode: str, minutes: float, persist: bool = False,
                  via: str = "pin") -> None:
        if mode not in ("allowlist", "terminal"):
            raise ValueError(mode)
        if via not in ("pin", "chat"):
            raise ValueError(via)
        if via == "chat" and not self.config.get("allow_chat_authorization", True):
            raise ValueError("chat authorization disabled in config")
        cap = min(float(self.config.get("max_authorize_minutes")
                        or MAX_AUTHORIZE_MINUTES), HARD_MAX_AUTHORIZE_MINUTES)
        minutes = max(1.0, min(float(minutes), cap))
        with self.lock:
            self.mode = mode
            self.until = time.monotonic() + minutes * 60
        self.config["persisted_authorization"] = (
            {"mode": mode, "until_epoch": time.time() + minutes * 60}
            if persist else None
        )
        try:
            save_config(self.config_path, self.config)
        except OSError:
            pass
        self.audit({"event": f"authorized_via_{via}", "mode": mode,
                    "minutes": minutes, "persist_across_restart": persist})

    def pause(self, reason: str = "paused_local") -> None:
        with self.lock:
            self.mode = None
            self.until = 0.0
        if self.config.get("persisted_authorization"):
            self.config["persisted_authorization"] = None
            try:
                save_config(self.config_path, self.config)
            except OSError:
                pass
        self.audit({"event": reason})

    def status(self) -> dict:
        now = time.monotonic()
        with self.lock:
            left = max(0, int(self.until - now))
            mode = self.mode if left > 0 else None
            if left == 0:
                self.mode = None
        return {"mode": mode, "authorized": mode is not None,
                "seconds_remaining": left}

    def audit(self, event: dict) -> None:
        record = {"ts": datetime.now(timezone.utc).isoformat(), **event}
        try:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.audit_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass


# -- Execution ---------------------------------------------------------------

def normalize_program(name: str) -> str:
    base = name.strip().lower()
    if os.name == "nt" and not base.endswith(".exe") and "*" not in base and "?" not in base:
        base += ".exe"
    return base


def program_allowed(program: str, allowed_programs: list) -> bool:
    """Allowlist match with wildcard support.

    Entries may be exact names ("curl.exe", "curl"), patterns
    ("curl*", "git*", "*.exe"), or "*" to allow any plain program name.
    Paths are rejected by the caller before this is checked, so even "*"
    cannot run a program by path, and no shell is involved.
    """
    normalized = normalize_program(program)
    for entry in allowed_programs or []:
        pattern = str(entry).strip().lower()
        if not pattern:
            continue
        if pattern == "*":
            return True
        # Compare against both the raw name and the .exe-normalized name,
        # and normalize a bare pattern the same way as a program name.
        candidates = {program.strip().lower(), normalized}
        patterns = {pattern, normalize_program(pattern)}
        if any(fnmatch.fnmatchcase(candidate, pat)
               for candidate in candidates for pat in patterns):
            return True
    return False


def resolve_cwd(config: dict, requested: str | None) -> Path:
    roots = [Path(r).expanduser().resolve() for r in config["allowed_roots"]]
    cwd = Path(requested).expanduser().resolve() if requested else roots[0]
    if not cwd.is_dir():
        raise ValueError(f"Folder does not exist: {cwd}")
    for root in roots:
        if cwd == root or root in cwd.parents:
            return cwd
    raise ValueError(f"Folder {cwd} is outside allowed_roots {roots}")


def scrubbed_env() -> dict:
    markers = ("TOKEN", "SECRET", "PASSWORD", "API_KEY", "PRIVATE_KEY")
    return {k: v for k, v in os.environ.items()
            if not any(m in k.upper() for m in markers)}


def hidden_subprocess_kwargs(os_name: str | None = None) -> dict:
    """Windows flags so a child never flashes a console / steals focus.

    CREATE_NO_WINDOW stops console programs (powershell, cmd, python.exe,
    curl, git...) from allocating a temporary terminal window, and
    STARTUPINFO/SW_HIDE keeps a GUI child's first window hidden too.
    Output still arrives through the pipes. No-op off Windows.
    """
    if (os_name or os.name) != "nt":
        return {}
    kwargs = {"creationflags": getattr(
        subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    if hasattr(subprocess, "STARTUPINFO"):  # Windows only
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        kwargs["startupinfo"] = startupinfo
    return kwargs


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, **hidden_subprocess_kwargs())
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_capped(state: BridgeState, argv: list[str], cwd: Path,
               timeout: float, max_output: int) -> dict:
    started = time.monotonic()
    env = scrubbed_env()
    env["MUSE_BRIDGE_BACKGROUND"] = "1"
    kwargs: dict = dict(cwd=str(cwd), env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        **hidden_subprocess_kwargs())
    if os.name != "nt":
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(argv, shell=False, **kwargs)
    with state.lock:
        state.current_proc = proc

    buffers = {"stdout": {"data": bytearray(), "truncated": False},
               "stderr": {"data": bytearray(), "truncated": False}}

    def reader(stream, key):
        buf = buffers[key]
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            room = max_output - len(buf["data"])
            if room > 0:
                buf["data"].extend(chunk[:room])
                if len(chunk) > room:
                    buf["truncated"] = True
            else:
                buf["truncated"] = True

    threads = [threading.Thread(target=reader, args=(proc.stdout, "stdout"), daemon=True),
               threading.Thread(target=reader, args=(proc.stderr, "stderr"), daemon=True)]
    for t in threads:
        t.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(proc)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    for t in threads:
        t.join(timeout=5)
    for stream in (proc.stdout, proc.stderr):
        try:
            stream.close()
        except Exception:
            pass
    with state.lock:
        state.current_proc = None
    return {
        "exit_code": proc.returncode,
        "timed_out": timed_out,
        "duration_seconds": round(time.monotonic() - started, 3),
        "stdout": bytes(buffers["stdout"]["data"]).decode("utf-8", errors="replace"),
        "stderr": bytes(buffers["stderr"]["data"]).decode("utf-8", errors="replace"),
        "stdout_truncated": buffers["stdout"]["truncated"],
        "stderr_truncated": buffers["stderr"]["truncated"],
    }


def execute(state: BridgeState, command: str, cwd_text: str | None,
            timeout: float | None = None) -> dict:
    """Run one command according to the currently authorized mode.

    Returns a result dict; raises ValueError with a user-facing message
    for denials (paused, not allowlisted, bad folder, ...).
    """
    config = state.config
    status = state.status()
    command = (command or "").strip()
    if not command:
        raise ValueError("Command is empty.")
    if len(command) > MAX_COMMAND_CHARS:
        raise ValueError(f"Command too long (max {MAX_COMMAND_CHARS} chars).")
    if not status["authorized"]:
        state.audit({"event": "exec_denied", "reason": "paused", "command": command})
        raise ValueError("PAUSED: you must authorize a window first (PIN + Authorize).")
    cwd = resolve_cwd(config, cwd_text)
    if timeout is None:
        timeout = float(config.get("default_timeout_seconds", 30))
    timeout = max(1.0, min(float(timeout), float(config.get("max_timeout_seconds", 120))))
    max_output = int(config.get("max_output_bytes", 262144))
    mode = status["mode"]

    if mode == "allowlist":
        try:
            parts = shlex.split(command)
        except ValueError as exc:
            raise ValueError(f"Could not parse command: {exc}")
        if not parts:
            raise ValueError("Command is empty.")
        program, args = parts[0], parts[1:]
        if any(sep in program for sep in ("/", "\\")):
            state.audit({"event": "exec_denied", "reason": "program path",
                         "command": command})
            raise ValueError("Program must be a plain name from the allowlist, not a path.")
        allowed = config.get("allowed_programs", [])
        if not program_allowed(program, allowed):
            state.audit({"event": "exec_denied", "reason": "not allowlisted",
                         "command": command})
            raise ValueError(
                f"{program} is not in allowed_programs {allowed}. "
                "edit config.json, or authorize Terminal mode."
            )
        argv = [program, *args]
    else:  # terminal
        argv = (["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command]
                if os.name == "nt" else ["/bin/sh", "-c", command])

    state.audit({"event": "exec_start", "mode": mode, "command": command, "cwd": str(cwd)})
    try:
        result = run_capped(state, argv, cwd, timeout, max_output)
    except FileNotFoundError as exc:
        state.audit({"event": "exec_error", "mode": mode, "command": command,
                     "error": str(exc)})
        raise ValueError(f"Program not found: {exc.filename or argv[0]}")
    result = {"mode": mode, "command": command, "cwd": str(cwd), **result}
    state.audit({"event": "exec_done", "mode": mode, "command": command,
                 "cwd": str(cwd), "exit_code": result["exit_code"],
                 "timed_out": result["timed_out"],
                 "duration_seconds": result["duration_seconds"]})
    # Exact copy for reliable reading (GUI text can be hard to read back).
    try:
        state.last_output_path.parent.mkdir(parents=True, exist_ok=True)
        state.last_output_path.write_text(format_result(result), encoding="utf-8")
    except OSError:
        pass
    return result


def format_result(result: dict) -> str:
    lines = [
        f"STATUS: {'TIMEOUT' if result['timed_out'] else 'DONE'} "
        f"exit_code={result['exit_code']} mode={result['mode']} "
        f"duration={result['duration_seconds']}s",
        f"COMMAND: {result['command']}",
        f"FOLDER: {result['cwd']}",
        "--- STDOUT ---",
        result["stdout"] or "(empty)",
    ]
    if result["stdout_truncated"]:
        lines.append("[stdout truncated]")
    lines += ["--- STDERR ---", result["stderr"] or "(empty)"]
    if result["stderr_truncated"]:
        lines.append("[stderr truncated]")
    return "\n".join(lines) + "\n"


def stop_current(state: BridgeState) -> bool:
    with state.lock:
        proc = state.current_proc
    if proc is None:
        return False
    kill_tree(proc)
    state.audit({"event": "exec_killed_local"})
    return True


# -- Clipboard-free command queue --------------------------------------------
# Muse writes <id>.json {"id", "command", "folder"?, "created_epoch"?} into
# queue_dir (via device file write, no clipboard, no window paste). The GUI
# polls, claims one file at a time by renaming it, runs it through the same
# execute() checks, and writes results_dir/<id>.json. Nothing is claimed
# while paused/expired, so Pause is a hard stop for queued work too.

def claim_next_queue_item(state: BridgeState) -> dict | None:
    if not state.status()["authorized"]:
        return None
    try:
        state.queue_dir.mkdir(parents=True, exist_ok=True)
        candidates = sorted(
            p for p in state.queue_dir.glob("*.json")
            if not p.name.endswith(".running.json"))
    except OSError:
        return None
    for path in candidates:
        claimed = path.with_name(path.stem + ".running.json")
        try:
            path.rename(claimed)  # atomic claim; loser of a race errors
        except OSError:
            continue
        try:
            item = json.loads(claimed.read_text(encoding="utf-8"))
            command = str(item.get("command") or "").strip()
            item_id = str(item.get("id") or path.stem)
            if not command or len(command) > MAX_COMMAND_CHARS:
                raise ValueError("empty or oversized command")
            created = float(item.get("created_epoch") or 0)
            if created and time.time() - created > QUEUE_MAX_AGE_SECONDS:
                raise ValueError("stale queue item")
        except Exception as exc:
            complete_queue_item(state, {"id": path.stem, "_claimed": str(claimed)},
                                "denied", f"DENIED: bad queue item: {exc}")
            continue
        item["id"] = item_id
        item["command"] = command
        item["_claimed"] = str(claimed)
        state.audit({"event": "queue_claimed", "id": item_id,
                     "command": command})
        return item
    return None


def complete_queue_item(state: BridgeState, item: dict, status: str,
                        result_text: str) -> Path | None:
    item_id = str(item.get("id") or "unknown")
    safe_id = "".join(c for c in item_id if c.isalnum() or c in "-_") or "unknown"
    out = None
    try:
        state.results_dir.mkdir(parents=True, exist_ok=True)
        out = state.results_dir / f"{safe_id}.json"
        out.write_text(json.dumps({
            "id": item_id, "status": status, "result": result_text,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        out = None
    claimed = item.get("_claimed")
    if claimed:
        try:
            Path(claimed).unlink()
        except OSError:
            pass
    state.audit({"event": "queue_completed", "id": item_id, "status": status})
    return out
