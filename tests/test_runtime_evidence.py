import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/orca-dispatch/scripts/runtime_evidence.py"
SPEC = importlib.util.spec_from_file_location("runtime_evidence", SCRIPT)
E = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(E)


class RuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run_id, self.run = E.create_run(self.root)
        self.state = self.run / "candidate-state"
        self.record = self.run / "preflight.json"
        hook = self.root / E.HOOK_NAME
        shutil.copyfile(SCRIPT.with_name(E.HOOK_NAME), hook)
        pack = self.root / "pack.zip"
        pack.write_bytes(b"synthetic immutable archive bytes")
        manifest = self.root / "manifest.json"
        manifest.write_text('{"version":"test"}')
        expected = self.root / "expected.json"
        observed = self.root / "observed.json"
        self.candidate = {
            "git_sha": "a" * 40, "version": "test", "pack_sha256": E.digest(pack),
            "manifest_sha256": E.digest(manifest), "scripts": {hook.name: E.digest(hook)},
        }
        expected.write_text(json.dumps(self.candidate))
        observed.write_bytes(expected.read_bytes())
        self.args = argparse.Namespace(
            run_id=self.run_id, run_dir=self.run, expected=expected, observed=observed,
            expected_sha256=E.digest(expected), hook=hook, pack=pack, manifest=manifest,
            runtime="pi", session="orca_session_id:task-chat", native="native", role="task-line", item=17,
        )

    def test_unique_private_run_and_keyed_stable_fingerprints(self):
        other_id, other = E.create_run(self.root)
        self.assertNotEqual(self.run_id, other_id)
        self.assertEqual(self.run.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o700)
        self.assertEqual(E.fingerprint(self.run, "native", "session-1"),
                         E.fingerprint(self.run, "native", "session-1"))
        self.assertNotEqual(E.fingerprint(self.run, "native", "session-1"),
                            E.fingerprint(other, "native", "session-1"))
        self.assertNotEqual(E.fingerprint(self.run, "native", "session-1"),
                            E.fingerprint(self.run, "orca", "session-1"))

    def test_preflight_rejects_missing_mismatched_or_unpinned_candidate(self):
        for candidate in ({}, {**self.candidate, "version": "changed"},
                          {**self.candidate, "scripts": {"../outside.py": "b" * 64}},
                          {**self.candidate, "extra": True}):
            with self.subTest(candidate=candidate):
                self.args.observed.write_text(json.dumps(candidate))
                with self.assertRaises(ValueError):
                    E.preflight(self.args)
                self.assertFalse(self.record.exists())
        self.args.observed.write_bytes(self.args.expected.read_bytes())
        self.args.expected_sha256 = "b" * 64
        with self.assertRaisesRegex(ValueError, "pinned"):
            E.preflight(self.args)
        self.assertEqual(list(self.state.iterdir()), [])

    def test_caller_assertion_and_cross_run_replay_fail_before_child(self):
        self.record.write_text('{"matches": true}')
        self.record.chmod(0o600)
        with patch.object(E, "invoke_hook") as child:
            with self.assertRaisesRegex(ValueError, "preflight record"):
                E.bind(self.args)
            child.assert_not_called()
        self.record.unlink()
        E.preflight(self.args)
        other_id, other = E.create_run(self.root)
        shutil.copyfile(self.record, other / E.PREFLIGHT_NAME)
        (other / E.PREFLIGHT_NAME).chmod(0o600)
        args = argparse.Namespace(**{**vars(self.args), "run_id": other_id, "run_dir": other})
        with self.assertRaisesRegex(ValueError, "preflight record"):
            E.bind(args)
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertEqual(list((other / E.STATE_NAME).iterdir()), [])

    def test_measures_pack_manifest_and_hook_again_at_bind(self):
        E.preflight(self.args)
        for path in (self.args.pack, self.args.manifest, self.args.hook):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.assertRaisesRegex(ValueError, "artifact mismatch"):
                    E.bind(self.args)
                path.write_bytes(original)
        self.assertEqual(list(self.state.iterdir()), [])

    def test_both_mutations_refuse_symlink_run_and_state_or_registry(self):
        E.preflight(self.args)
        link_parent = self.root / "aliased-parent"
        link_parent.symlink_to(self.root, target_is_directory=True)
        args = argparse.Namespace(**{**vars(self.args), "run_dir": link_parent / self.run_id})
        for command in (E.bind, E.unbind):
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                command(args)
        self.state.rmdir()
        external = self.root / "outside"
        external.mkdir(mode=0o700)
        self.state.symlink_to(external, target_is_directory=True)
        for command in (E.bind, E.unbind):
            with self.assertRaisesRegex(ValueError, "private directory"):
                command(self.args)
        self.state.unlink()
        self.state.mkdir(mode=0o700)
        target = external / "bindings.json"
        target.write_text("{}")
        target.chmod(0o600)
        link = self.state / target.name
        link.symlink_to(target)
        for command in (E.bind, E.unbind):
            with self.assertRaisesRegex(ValueError, "regular unlinked file"):
                command(self.args)
        link.unlink()
        os.link(target, link)
        for command in (E.bind, E.unbind):
            with self.assertRaisesRegex(ValueError, "regular unlinked file"):
                command(self.args)
        self.assertEqual(target.read_text(), "{}")

    def test_cli_uses_exact_run_and_binding_and_preserves_other_entries(self):
        candidate_flags = [
            "--run-id", self.run_id, "--run-dir", str(self.run),
            "--expected", str(self.args.expected), "--expected-sha256", self.args.expected_sha256,
            "--observed", str(self.args.observed), "--pack", str(self.args.pack),
            "--manifest", str(self.args.manifest), "--hook", str(self.args.hook),
        ]
        foreign = self.root / "external-state"
        env = {**os.environ, "ORCA_DISPATCH_STATE_DIR": str(foreign)}

        def cli(action, *flags):
            return subprocess.run([sys.executable, str(SCRIPT), action, *candidate_flags, *flags],
                                  env=env, capture_output=True, text=True)

        def success(action, *flags):
            result = cli(action, *flags)
            self.assertEqual(result.returncode, 0, result.stderr)

        success("preflight")
        self.assertNotEqual(cli("preflight").returncode, 0)
        target = ("--runtime", "pi", "--session", "orca_session_id:task-chat", "--native", "native")
        other = ("--runtime", "claude", "--session", "other-chat", "--native", "native")
        success("bind", *target, "--role", "task-line", "--item", "17")
        success("bind", *other, "--role", "home")
        registry = self.state / "bindings.json"
        original = json.loads(registry.read_text())
        self.assertEqual(original['["pi","task-chat","native"]']["item_number"], 17)
        wrong = ("--runtime", "pi", "--session", "other-chat", "--native", "native")
        self.assertNotEqual(cli("unbind", *wrong).returncode, 0)
        self.assertEqual(json.loads(registry.read_text()), original)
        success("unbind", *target)
        self.assertEqual(json.loads(registry.read_text()), {
            '["claude","other-chat","native"]': original['["claude","other-chat","native"]'],
        })
        self.assertFalse(foreign.exists())


if __name__ == "__main__":
    unittest.main()
