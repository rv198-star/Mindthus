import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "skills/orca-dispatch/scripts/runtime_trace.py"


def load_trace():
    spec = importlib.util.spec_from_file_location("runtime_trace", TRACE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RuntimeTraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run_id = "trace-test-run"
        self.run_dir = self.root / self.run_id
        self.run_dir.mkdir(mode=0o700)
        self.key = self.run_dir / "fingerprint.key"
        self.key.write_bytes(b"k" * 32)
        self.hook = self.root / "hook.py"
        self.hook.write_text("import json,sys\ne=json.load(sys.stdin)\nprint(json.dumps(e.get('response', {})))\nsys.exit(e.get('exit', 0))\n")
        self.argv = ["runtime_trace.py", "--run-id", self.run_id, "--run-dir", str(self.run_dir),
                     "--hook", str(self.hook), "--runtime", "pi"]

    def run_trace(self, payload, *, trace_path=None):
        module = load_trace()
        source = json.dumps(payload).encode()
        output = bytearray(); errors = bytearray()
        class In:
            buffer = type("Buffer", (), {"read": lambda _self: source})()
        class Out:
            buffer = type("Buffer", (), {"write": lambda _self, value: output.extend(value)})()
        class Err:
            write = lambda _self, value: errors.extend(value.encode() if isinstance(value, str) else value)
        with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin", In()), \
             patch.object(sys, "stdout", Out()), patch.object(sys, "stderr", Err()), \
             patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID": "raw-orca"}, clear=False):
            result = module.main()
        return result, bytes(output), bytes(errors)

    def test_forwards_native_stdin_stdout_and_child_exit(self):
        response = {"decision": "deny", "reason": "fixture"}
        code, output, errors = self.run_trace({"session_id": "raw-native", "response": response, "exit": 7})
        self.assertEqual(code, 7)
        self.assertEqual(json.loads(output), response)
        self.assertEqual(errors, b"")
        record = json.loads((self.run_dir / "events.jsonl").read_text().strip())
        self.assertEqual(record["decision"], "deny")
        self.assertEqual(record["hook_exit"], 7)
        self.assertEqual(record["native_outcome"], "not-captured-by-hook")
        self.assertNotIn(b"raw-orca", (self.run_dir / "events.jsonl").read_bytes())
        self.assertNotIn(b"raw-native", (self.run_dir / "events.jsonl").read_bytes())

    def test_empty_and_malformed_native_event_fail_without_subprocess_or_trace(self):
        module = load_trace()
        for raw in (b"not-json", b"[]"):
            output = bytearray(); errors = bytearray()
            class In:
                buffer = type("Buffer", (), {"read": lambda _self: raw})()
            class Out:
                buffer = type("Buffer", (), {"write": lambda _self, value: output.extend(value)})()
            class Err:
                write = lambda _self, value: errors.extend(value.encode() if isinstance(value, str) else value)
            with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin", In()), \
                 patch.object(sys, "stdout", Out()), patch.object(sys, "stderr", Err()), \
                 patch.object(module.subprocess, "run") as run:
                result = module.main()
            self.assertEqual(result, 1)
            self.assertEqual(run.call_count, 0)
            self.assertTrue(errors)
        self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_malformed_hook_response_returns_error_without_trace(self):
        self.hook.write_text("import sys\nsys.stdin.read()\nprint('not-json')\n")
        code, output, errors = self.run_trace({"session_id": "native"})
        self.assertEqual(code, 1)
        self.assertEqual(output, b"")
        self.assertIn(b"Expecting value", errors)
        self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_trace_write_failure_returns_error_and_does_not_forward_decision(self):
        module = load_trace()
        target = self.run_dir / "events.jsonl"
        target.mkdir()
        output = bytearray(); errors = bytearray(); source = b'{"session_id":"native","response":{"decision":"deny"}}'
        class In:
            buffer = type("Buffer", (), {"read": lambda _self: source})()
        class Out:
            buffer = type("Buffer", (), {"write": lambda _self, value: output.extend(value)})()
        class Err:
            write = lambda _self, value: errors.extend(value.encode() if isinstance(value, str) else value)
        with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin", In()), \
             patch.object(sys, "stdout", Out()), patch.object(sys, "stderr", Err()):
            code = module.main()
        self.assertEqual(code, 1)
        self.assertEqual(output, b"")
        self.assertIn(b"trace write failed", errors)

    def test_key_and_run_identity_fail_closed(self):
        self.key.unlink()
        code, output, errors = self.run_trace({"session_id": "native"})
        self.assertEqual((code, output), (2, b""))
        self.assertIn(b"missing key", errors)


def load_trace_run():
    return "", Path()


if __name__ == "__main__":
    unittest.main()
