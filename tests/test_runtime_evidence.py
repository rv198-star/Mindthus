import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/orca-dispatch/scripts/runtime_evidence.py"
SPEC = importlib.util.spec_from_file_location("runtime_evidence", SCRIPT)
E = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(E)


class RuntimeEvidenceTests(unittest.TestCase):
    def test_unique_private_run_and_keyed_stable_fingerprints(self):
        with tempfile.TemporaryDirectory() as tmp:
            first_id, first = E.create_run(Path(tmp))
            second_id, second = E.create_run(Path(tmp))
            self.assertNotEqual(first_id, second_id)
            self.assertNotEqual(first, second)
            self.assertEqual(first.stat().st_mode & 0o777, 0o700)
            self.assertEqual(E.fingerprint(first, "native", "session-1"),
                             E.fingerprint(first, "native", "session-1"))
            self.assertNotEqual(E.fingerprint(first, "native", "session-1"),
                                E.fingerprint(second, "native", "session-1"))
            self.assertNotEqual(E.fingerprint(first, "native", "session-1"),
                                E.fingerprint(first, "orca", "session-1"))

    def test_preflight_requires_exact_expected_observed_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = {"git_sha": "a", "pack_sha256": "b", "version": "1", "manifest_sha256": "c", "scripts": {"x": "d"}}
            e, o = root / "expected.json", root / "observed.json"
            out = root / "preflight.json"
            e.write_text(json.dumps(expected)); o.write_text(json.dumps(expected))
            self.assertTrue(E.preflight(e, o, out))
            wrong = {**expected, "scripts": {"x": "changed"}}
            o.write_text(json.dumps(wrong))
            self.assertFalse(E.preflight(e, o, out))
            o.write_text(json.dumps({**expected, "extra": True}))
            self.assertFalse(E.preflight(e, o, out))

    def test_exact_candidate_bind_readback_and_cleanup_use_same_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run_id, run = E.create_run(root)
            state = run / "candidate-state"; state.mkdir(mode=0o700)
            preflight = run / "preflight.json"; preflight.write_text('{"matches": true}')
            args = type("Args", (), {"run_dir": run, "run_id": run_id, "preflight": preflight,
                "state_dir": state, "hook": ROOT / "skills/orca-dispatch/scripts/orca_runtime_hook.py",
                "runtime": "pi", "session": "trusted", "native": "native", "role": "task-line", "item": 17})()
            E.bind(args)
            entry = E.registry(state, args.hook, "pi", "trusted", "native")
            self.assertEqual((entry["role"], entry["item_number"]), ("task-line", 17))
            clean_args = type("Args", (), {"state_dir": state, "hook": args.hook, "runtime": "pi",
                                           "session": "trusted", "native": "native"})()
            E.unbind(clean_args)
            self.assertEqual(json.loads((state / "bindings.json").read_text()), {})

    def test_bind_refuses_default_state_and_failed_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run_id, run = E.create_run(root)
            preflight = run / "preflight.json"; preflight.write_text('{"matches": false}')
            args = type("Args", (), {"run_dir": run, "run_id": run_id, "preflight": preflight,
                "state_dir": run / "candidate-state", "hook": SCRIPT, "runtime": "pi",
                "session": "s", "native": "n", "role": "home", "item": None})()
            with self.assertRaisesRegex(RuntimeError, "preflight failed"):
                E.bind(args)
            args.preflight.write_text('{"matches": true}')
            args.state_dir = Path.home() / ".local/state/orca-dispatch"
            with self.assertRaisesRegex(RuntimeError, "candidate state"):
                E.bind(args)


if __name__ == "__main__":
    unittest.main()
