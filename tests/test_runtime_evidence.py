import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/orca-dispatch/scripts/runtime_evidence.py"
SPEC = importlib.util.spec_from_file_location("runtime_evidence", SCRIPT)
E = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(E)


@unittest.skipUnless(os.name == "posix", "offline fixtures require POSIX")
class RuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run_id, self.run = E.create_run(self.root)
        self.state = self.run / E.STATE_NAME
        self.registry = self.state / E.REGISTRY_NAME
        self.args = argparse.Namespace(
            action="fixture-bind", run_id=self.run_id, run_dir=self.run,
            runtime="pi", session="orca_session_id:task-chat", native="native", role="task-line", item=17,
        )

    def cli(self, *args, **kwargs):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, **kwargs)

    def binding(self, action, session, runtime="pi", native="native"):
        flags = ["--role", "home"] if action == "fixture-bind" else []
        foreign = self.root / "external-state"
        return self.cli(action, "--run-id", self.run_id, "--run-dir", str(self.run),
                        "--runtime", runtime, "--session", session, "--native", native, *flags,
                        env={**os.environ, "ORCA_DISPATCH_STATE_DIR": str(foreign)})

    def test_unique_private_fixture_runs_and_stable_namespaced_fingerprints(self):
        result = self.cli("init-run", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        other = json.loads(result.stdout)
        self.assertEqual(other["scope"], "untrusted_offline_fixture")
        self.assertNotEqual(other["run_id"], self.run_id)
        self.assertEqual(self.run.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.run / E.LOCK_NAME).stat().st_mode & 0o777, 0o600)
        with E.locked_run(self.run_id, self.run) as (run_fd, _, _):
            first_key = E.fingerprint_key(run_fd)
        with E.locked_run(other["run_id"], Path(other["path"])) as (run_fd, _, _):
            second_key = E.fingerprint_key(run_fd)
        self.assertEqual(E.fingerprint(first_key, "native", "session-1"),
                         E.fingerprint(first_key, "native", "session-1"))
        self.assertNotEqual(E.fingerprint(first_key, "native", "session-1"),
                            E.fingerprint(second_key, "native", "session-1"))
        self.assertNotEqual(E.fingerprint(first_key, "native", "session-1"),
                            E.fingerprint(first_key, "orca", "session-1"))

    def test_caller_metadata_and_preflight_record_never_authorize_a_binding(self):
        fake = self.run / "preflight.json"
        fake.write_text('{"git_sha":"' + "a" * 40 + '"}')
        fake.chmod(0o600)
        marker = self.root / "hook-ran"
        hook = self.root / "hook.py"
        hook.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n")
        for action in ("preflight", "bind", "unbind"):
            with self.subTest(action=action):
                result = self.cli(action, "--expected", str(fake), "--observed", str(fake),
                                  "--expected-sha256", hashlib.sha256(fake.read_bytes()).hexdigest(),
                                  "--hook", str(hook), "--run-dir", str(self.run), "--run-id", self.run_id)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("independent host trust root unavailable", result.stderr)
                self.assertFalse(marker.exists())
                self.assertEqual(list(self.state.iterdir()), [])

    def test_exact_unbind_preserves_unrelated_entries_and_overrides_ambient_state(self):
        E.mutate_fixture(self.args)
        self.assertEqual(self.binding("fixture-bind", "other", "claude").returncode, 0)
        entries = json.loads(self.registry.read_text())
        first = E.binding_key("pi", "task-chat", "native")
        second = E.binding_key("claude", "other", "native")
        self.assertEqual(entries[first]["item_number"], 17)
        self.assertEqual(self.registry.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.binding("fixture-unbind", "other").returncode, 1)
        self.assertEqual(json.loads(self.registry.read_text()), entries)
        self.assertEqual(self.binding("fixture-unbind", "task-chat").returncode, 0)
        self.assertEqual(json.loads(self.registry.read_text()), {second: entries[second]})
        self.assertFalse((self.root / "external-state").exists())

    def test_concurrent_exact_bind_has_one_winner_and_distinct_writes_survive(self):
        sessions = ["duplicate", "duplicate", "one", "two", "three"]
        lock_inode = (self.run / E.LOCK_NAME).stat().st_ino
        with ThreadPoolExecutor(max_workers=len(sessions)) as pool:
            added = list(pool.map(lambda session: self.binding("fixture-bind", session), sessions))
        self.assertEqual(sorted(result.returncode for result in added), [0, 0, 0, 0, 1])
        self.assertEqual({row["orca_session_id"] for row in json.loads(self.registry.read_text()).values()},
                         set(sessions))
        with ThreadPoolExecutor(max_workers=3) as pool:
            removed = list(pool.map(lambda session: self.binding("fixture-unbind", session), sessions[2:]))
        self.assertEqual([result.returncode for result in removed], [0, 0, 0])
        self.assertEqual(list(json.loads(self.registry.read_text())), [E.binding_key("pi", "duplicate", "native")])
        self.assertEqual((self.run / E.LOCK_NAME).stat().st_ino, lock_inode)

    def test_state_or_lock_replacement_after_snapshot_is_rejected(self):
        real_snapshot = E.registry_snapshot
        for path in (self.state, self.run / E.LOCK_NAME):
            with self.subTest(path=path):
                moved = path.with_name(path.name + ".old")

                def replace(state_fd):
                    saved = real_snapshot(state_fd)
                    path.rename(moved)
                    if path == self.state:
                        path.mkdir(mode=0o700)
                    else:
                        path.touch(mode=0o600)
                    return saved

                with patch.object(E, "registry_snapshot", side_effect=replace):
                    with self.assertRaisesRegex(ValueError, "fixture path was replaced"):
                        E.mutate_fixture(self.args)
                self.assertFalse(self.registry.exists())
                if path == self.state:
                    self.assertEqual(list(moved.iterdir()), [])
                else:
                    self.assertEqual(list(self.state.iterdir()), [])
                if path == self.state:
                    path.rmdir()
                moved.rename(path)

    def test_registry_replacement_between_read_and_update_is_rejected(self):
        E.mutate_fixture(self.args)
        snapshot = E.registry_snapshot

        def replace(state_fd):
            before = snapshot(state_fd)
            new = self.state / "replacement.json"
            new.write_text("{}")
            new.chmod(0o600)
            new.replace(self.registry)
            return before

        self.args.action = "fixture-unbind"
        with patch.object(E, "registry_snapshot", side_effect=replace):
            with self.assertRaisesRegex(ValueError, "registry changed"):
                E.mutate_fixture(self.args)
        self.assertEqual(self.registry.read_text(), "{}")
        self.assertEqual(list(self.state.iterdir()), [self.registry])

    def test_failed_replace_keeps_previous_state_and_allows_retry(self):
        E.mutate_fixture(self.args)
        self.args.action = "fixture-unbind"
        before = self.registry.read_bytes()
        with patch.object(E.os, "replace", side_effect=OSError("fixture disk error")):
            with self.assertRaisesRegex(OSError, "fixture disk error"):
                E.mutate_fixture(self.args)
        self.assertEqual(self.registry.read_bytes(), before)
        self.assertEqual(list(self.state.iterdir()), [self.registry])
        E.mutate_fixture(self.args)
        self.assertEqual(json.loads(self.registry.read_text()), {})

    def test_failed_readback_reports_possible_commit_and_state_can_be_recovered(self):
        real_read = E.read_private

        def fail_readback(name, fd):
            if self.registry.exists():
                raise OSError("fixture readback failure")
            return real_read(name, fd)

        with patch.object(E, "read_private", side_effect=fail_readback):
            inv = [str(SCRIPT), "fixture-bind", "--run-id", self.run_id, "--run-dir", str(self.run),
                   "--runtime", "pi", "--session", "task-chat", "--native", "native", "--role", "home"]
            with patch.object(sys, "argv", inv), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                self.assertEqual(E.main(), 3)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("may have changed", err.getvalue())
        self.assertIn(E.binding_key("pi", "task-chat", "native"), json.loads(self.registry.read_text()))
        self.assertEqual(self.binding("fixture-unbind", "task-chat").returncode, 0)
        self.assertEqual(json.loads(self.registry.read_text()), {})

    def test_symlink_hardlink_open_permissions_and_corrupt_registry_are_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.run, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            with E.locked_run(alias.name, alias):
                self.fail("accepted a symlink run")
        outside = self.root / "outside"
        outside.write_text("{}")
        outside.chmod(0o600)
        fixtures = (
            lambda: self.registry.symlink_to(outside),
            lambda: os.link(outside, self.registry),
            lambda: self.registry.write_text("{}"),
            lambda: os.mkfifo(self.registry, 0o600),
        )
        for create in fixtures:
            with self.subTest(create=create):
                create()
                if not self.registry.is_symlink() and self.registry.is_file() and self.registry.stat().st_nlink == 1:
                    self.registry.chmod(0o644)
                self.assertEqual(self.binding("fixture-bind", "s").returncode, 1)
                self.registry.unlink()
        self.registry.write_text('{"duplicate":{},"duplicate":{}}')
        self.registry.chmod(0o600)
        result = self.binding("fixture-bind", "s")
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate JSON key", result.stderr)
        self.assertEqual(outside.read_text(), "{}")


if __name__ == "__main__":
    unittest.main()
