#!/usr/bin/env python3
"""Core tests (headless). Run: python3 -m unittest discover -s tests -v"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import bridge_core as core  # noqa: E402


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = core.make_default_config()
        self.config["allowed_programs"] = [Path(sys.executable).name, "whoami"]
        self.config["allowed_roots"] = [str(self.root)]
        self.config["max_output_bytes"] = 1024
        self.state = core.BridgeState(self.config, self.root / "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_pin_hash_and_verify(self):
        stored = core.hash_pin("correct horse")
        self.assertTrue(core.verify_pin("correct horse", stored))
        self.assertFalse(core.verify_pin("wrong", stored))
        self.assertFalse(core.verify_pin("correct horse", None))
        self.assertNotIn("correct horse", str(stored))

    def test_paused_denies(self):
        with self.assertRaises(ValueError) as ctx:
            core.execute(self.state, "whoami", str(self.root))
        self.assertIn("PAUSED", str(ctx.exception))

    def test_allowlist_runs(self):
        self.state.authorize("allowlist", 5)
        result = core.execute(
            self.state,
            f"{Path(sys.executable).name} -c \"print('hello-bridge')\"",
            str(self.root),
        )
        self.assertEqual(result["exit_code"], 0)
        self.assertIn("hello-bridge", result["stdout"])
        self.assertTrue((self.root / "last-output.txt").exists())

    def test_allowlist_denies_other_programs_and_paths(self):
        self.state.authorize("allowlist", 5)
        with self.assertRaises(ValueError):
            core.execute(self.state, "curl example.com", str(self.root))
        with self.assertRaises(ValueError):
            core.execute(self.state, "../whoami", str(self.root))

    def test_shell_metachars_are_just_args_in_allowlist_mode(self):
        self.state.authorize("allowlist", 5)
        # No shell: ';' and the rest are arguments to whoami, nothing else runs.
        result = core.execute(self.state, "whoami ; echo pwned", str(self.root))
        self.assertNotIn("pwned", result["stdout"].splitlines()[-1:] or [""])

    def test_cwd_escape_denied(self):
        self.state.authorize("allowlist", 5)
        with self.assertRaises(ValueError):
            core.execute(self.state, "whoami", str(Path.home()))

    def test_terminal_mode_runs_shell(self):
        self.state.authorize("terminal", 5)
        result = core.execute(self.state, "echo hi-terminal", str(self.root))
        self.assertEqual(result["exit_code"], 0)
        self.assertIn("hi-terminal", result["stdout"])

    def test_pause_revokes_and_expiry(self):
        self.state.authorize("terminal", 5)
        self.state.pause()
        self.assertFalse(self.state.status()["authorized"])
        with self.assertRaises(ValueError):
            core.execute(self.state, "echo hi", str(self.root))

    def test_output_cap_and_timeout(self):
        self.state.authorize("allowlist", 5)
        result = core.execute(
            self.state,
            f"{Path(sys.executable).name} -c \"print('x' * 100000)\"",
            str(self.root),
        )
        self.assertTrue(result["stdout_truncated"])
        self.assertLessEqual(len(result["stdout"]), 1024)
        result = core.execute(
            self.state,
            f"{Path(sys.executable).name} -c \"import time; time.sleep(30)\"",
            str(self.root), timeout=1,
        )
        self.assertTrue(result["timed_out"])

    def test_wildcard_allowlist(self):
        self.assertTrue(core.program_allowed("curl", ["*"]))
        self.assertTrue(core.program_allowed("curl.exe", ["*"]))
        self.assertTrue(core.program_allowed("curl", ["curl*"]))
        self.assertTrue(core.program_allowed("git", ["git*", "whoami"]))
        self.assertFalse(core.program_allowed("curl", ["git*", "whoami"]))
        self.state.config["allowed_programs"] = ["*"]
        self.state.authorize("allowlist", 5)
        result = core.execute(self.state, "whoami", str(self.root))
        self.assertEqual(result["exit_code"], 0)
        # Even with "*", program paths stay denied.
        with self.assertRaises(ValueError):
            core.execute(self.state, "../whoami", str(self.root))

    def test_default_folder_migration(self):
        home = self.root / "home"
        home.mkdir()
        work = self.root / "MuseTerminal"
        config = {"allowed_roots": [str(home)]}
        self.assertTrue(core.migrate_allowed_roots(config, home=home, work_folder=work))
        self.assertEqual(config["allowed_roots"], [str(work), str(home)])
        # Custom roots are never touched.
        custom = {"allowed_roots": [str(self.root / "projects")]}
        self.assertFalse(core.migrate_allowed_roots(custom, home=home, work_folder=work))
        self.assertEqual(custom["allowed_roots"], [str(self.root / "projects")])

    def test_persisted_authorization_survives_restart(self):
        config_path = self.root / "config.json"
        core.save_config(config_path, self.config)
        state = core.BridgeState(self.config, config_path)
        state.authorize("allowlist", 30, persist=True)
        # Simulate restart: fresh state from the saved config.
        reloaded = core.load_or_create_config(config_path)
        state2 = core.BridgeState(reloaded, config_path)
        self.assertTrue(state2.status()["authorized"])
        self.assertEqual(state2.status()["mode"], "allowlist")
        # Pause clears persistence.
        state2.pause()
        reloaded2 = core.load_or_create_config(config_path)
        state3 = core.BridgeState(reloaded2, config_path)
        self.assertFalse(state3.status()["authorized"])
        # Non-persisted authorization does not survive.
        state3.authorize("allowlist", 30, persist=False)
        reloaded3 = core.load_or_create_config(config_path)
        state4 = core.BridgeState(reloaded3, config_path)
        self.assertFalse(state4.status()["authorized"])

    def test_chat_authorization_and_long_window(self):
        self.assertEqual(core.DEFAULT_AUTHORIZE_MINUTES, 180)
        config_path = self.root / "config.json"
        core.save_config(config_path, self.config)
        state = core.BridgeState(self.config, config_path)
        state.authorize("allowlist", 180, persist=True, via="chat")
        self.assertTrue(state.status()["authorized"])
        self.assertGreater(state.status()["seconds_remaining"], 179 * 60)
        # Config cap is respected and can be raised in config.
        state.pause()
        self.config["max_authorize_minutes"] = 60
        state.authorize("allowlist", 180, via="chat")
        self.assertLessEqual(state.status()["seconds_remaining"], 60 * 60)
        # Chat route can be disabled in config; PIN route still works.
        state.pause()
        self.config["allow_chat_authorization"] = False
        with self.assertRaises(ValueError):
            state.authorize("allowlist", 60, via="chat")
        state.authorize("allowlist", 60, via="pin")
        self.assertTrue(state.status()["authorized"])

    def test_queue_claim_complete_and_pause_gate(self):
        import json as _json, time as _time
        state = self.state
        state.queue_dir.mkdir(parents=True, exist_ok=True)
        (state.queue_dir / "t1.json").write_text(_json.dumps({
            "id": "t1", "command": "whoami",
            "created_epoch": _time.time()}), encoding="utf-8")
        # Paused: nothing claimed.
        self.assertIsNone(core.claim_next_queue_item(state))
        state.authorize("allowlist", 5)
        item = core.claim_next_queue_item(state)
        self.assertEqual(item["command"], "whoami")
        # Claimed file is renamed, not re-claimable.
        self.assertIsNone(core.claim_next_queue_item(state))
        out = core.complete_queue_item(state, item, "ok", "STATUS: DONE")
        saved = _json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "ok")
        self.assertFalse(list(state.queue_dir.glob("*.json")))

    def test_background_mode_defaults_and_hidden_children(self):
        self.assertTrue(core.make_default_config()["run_in_background"])
        # Windows: child console programs get CREATE_NO_WINDOW so no
        # temporary terminal window flashes or steals focus.
        win = core.hidden_subprocess_kwargs(os_name="nt")
        self.assertEqual(win["creationflags"], 0x08000000)
        self.assertEqual(core.hidden_subprocess_kwargs(os_name="posix"), {})

    def test_audit_log_written(self):
        self.state.authorize("allowlist", 5)
        core.execute(self.state, "whoami", str(self.root))
        audit = (self.root / "audit.log").read_text(encoding="utf-8")
        self.assertIn("authorized_via_pin", audit)
        self.assertIn("exec_done", audit)


class UiSmokeTest(unittest.TestCase):
    def test_app_builds(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception:
            self.skipTest("no display")
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
        import bridge
        with tempfile.TemporaryDirectory() as td:
            app = bridge.BridgeApp(root, Path(td) / "config.json",
                                   start_background=True)
            root.update_idletasks()
            self.assertTrue(app.background_var.get())
            self.assertIn(f"v{core.VERSION}", app.version_label.cget("text"))
            # Xvfb has no window manager, so record iconify/deiconify
            # calls instead of asserting window state.
            calls = []
            root.iconify = lambda: calls.append("iconify")
            root.deiconify = lambda: calls.append("deiconify")
            # Relaunch signal shows the window again (Ctrl+Shift+O).
            (Path(td) / "focus.signal").write_text("show", encoding="utf-8")
            app.poll_signal()
            self.assertIn("deiconify", calls)
            # Background signal hides it without quitting.
            calls.clear()
            (Path(td) / "focus.signal").write_text(
                "background", encoding="utf-8")
            app.poll_signal()
            self.assertEqual(calls, ["iconify"])
            app.btn_run.config(state="disabled")
            app.btn_run.config(state="normal")
        root.destroy()


if __name__ == "__main__":
    unittest.main()
