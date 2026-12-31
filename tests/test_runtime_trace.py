import importlib.util
import json
import os
import signal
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
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class RuntimeTraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.run_id = "trace-test-run"
        self.run_dir = self.root / self.run_id; self.run_dir.mkdir(mode=0o700)
        self.key = self.run_dir / "fingerprint.key"; self.key.write_bytes(b"k" * 32); self.key.chmod(0o600)
        self.hook = self.root / "hook.py"
        self.hook.write_text("import json,sys\ne=json.load(sys.stdin)\nraw=bytes.fromhex(e.get('raw_out_hex','')) if 'raw_out_hex' in e else json.dumps(e.get('response',{})).encode()\nsys.stdout.buffer.write(raw)\nif 'stderr_hex' in e: sys.stderr.buffer.write(bytes.fromhex(e['stderr_hex']))\nsys.exit(e.get('exit',0))\n")
        self.argv = [str(TRACE), "--run-id", self.run_id, "--run-dir", str(self.run_dir),
                     "--hook", str(self.hook), "--runtime", "claude"]

    def cli(self, raw):
        return subprocess.run([sys.executable, *self.argv], input=raw, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=False)

    def test_real_cli_forwards_raw_bytes_stderr_and_exit_status(self):
        out = b'{"hookSpecificOutput":{"permissionDecision":"deny"}}\n'; err = b"native diagnostic\n"
        payload = {"session_id":"private-id", "raw_out_hex":out.hex(), "stderr_hex":err.hex(), "exit":7}
        result = self.cli(json.dumps(payload).encode())
        self.assertEqual((result.returncode, result.stdout), (7, out)); self.assertIn(err, result.stderr)
        record = json.loads((self.run_dir / "events.jsonl").read_text())
        self.assertEqual((record["decision"], record["hook_exit"]), ("deny", 7))
        self.assertNotIn(b"private-id", (self.run_dir / "events.jsonl").read_bytes())

    def test_real_child_signal_is_shell_compatible_and_keeps_deny_reason(self):
        out = b'{"hookSpecificOutput":{"permissionDecision":"deny","permissionDecisionReason":"keep me"}}'
        self.hook.write_text("import json,os,signal,sys\ne=json.load(sys.stdin)\nsys.stdout.buffer.write(bytes.fromhex(e['raw_out_hex']))\nsys.stdout.buffer.flush()\nos.kill(os.getpid(), signal.SIGTERM)\n")
        result = self.cli(json.dumps({"session_id":"s", "raw_out_hex":out.hex()}).encode())
        self.assertEqual(result.returncode, 143)
        self.assertEqual(result.stdout, out)
        self.assertIn(b"keep me", result.stdout)

    def test_empty_stdout_and_empty_object_on_pretool_fail_closed(self):
        self.hook.write_text("import sys\nsys.stdin.read()\nsys.exit(0)\n")
        raw = b'{"hookEventName":"PreToolUse","session_id":"s"}'
        result = self.cli(raw); body = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(body["hookSpecificOutput"]["permissionDecision"], "deny")
        self.hook.write_text("import sys\nsys.stdin.read()\nprint('{}')\n")
        result = self.cli(raw)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_nested_and_nullable_malformed_responses_fail_closed(self):
        cases = (b'{"hookSpecificOutput":null}', b'{"hookSpecificOutput":[]}',
                 b'{"hookSpecificOutput":{"permissionDecision":7}}', b'{"decision":[]}',
                 b'{"decision":"allow"}', b'{"reason":3}')
        for response in cases:
            self.hook.write_text("import sys\\nsys.stdin.buffer.read()\\nsys.stdout.buffer.write(" + repr(response) + ")\\n")
            result = self.cli(b'{"hookEventName":"PreToolUse","session_id":"s"}')
            body = json.loads(result.stdout)
            self.assertEqual((result.returncode, body["hookSpecificOutput"]["permissionDecision"]), (0, "deny"))
            self.assertIn("invalid", body["hookSpecificOutput"]["permissionDecisionReason"].lower())

    def test_malformed_non_pretool_fails_without_forwarding(self):
        self.hook.write_text("import sys\nsys.stdin.read()\nprint('not-json')\n")
        result = self.cli(b'{"hookEventName":"Stop"}')
        self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_bad_event_fails_before_subprocess(self):
        module = load_trace()
        with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin") as stdin, \
             patch.object(sys, "stdout"), patch.object(sys, "stderr"), patch.object(module.subprocess, "run") as run:
            stdin.buffer.read.return_value = b"[]"
            self.assertEqual(module.main(), 1); run.assert_not_called()

    def test_permissions_types_and_symlinks_fail_before_probe(self):
        external = self.root / "external"; external.write_bytes(b"k" * 32)
        self.key.unlink(); self.key.symlink_to(external)
        self.assertEqual(self.cli(b'{"hookEventName":"PreToolUse"}').returncode, 2)
        self.assertFalse((self.run_dir / "events.jsonl").exists())
        self.key.unlink(); self.key.write_bytes(b"short"); self.key.chmod(0o600)
        self.assertEqual(self.cli(b'{"hookEventName":"PreToolUse"}').returncode, 2)
        self.key.write_bytes(b"k" * 32); self.key.chmod(0o644)
        self.assertEqual(self.cli(b'{"hookEventName":"PreToolUse"}').returncode, 2)
        self.key.chmod(0o600); self.run_dir.chmod(0o755)
        self.assertEqual(self.cli(b'{"hookEventName":"PreToolUse"}').returncode, 2)

    def call_main_with_trace_failure(self, event, output):
        module = load_trace(); self.hook.write_text("import sys\nsys.stdin.read()\nsys.stdout.buffer.write(bytes.fromhex(" + repr(output.hex()) + "))\n")
        raw = json.dumps(event).encode(); out = bytearray(); err = bytearray()
        class In: buffer = type("Buffer", (), {"read": lambda _: raw})()
        class Out: buffer = type("Buffer", (), {"write": lambda _, value: out.extend(value)})()
        class Err:
            def write(self, value): err.extend(value.encode() if isinstance(value, str) else value)
            class Buffer:
                def write(self, value): err.extend(value)
            buffer = Buffer()
        with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin", In()), \
             patch.object(sys, "stdout", Out()), patch.object(sys, "stderr", Err()), \
             patch.object(module, "record_trace", side_effect=OSError("synthetic disk failure")):
            code = module.main()
        return code, bytes(out), bytes(err)

    def test_trace_failure_preserves_deny_but_blocks_non_deny_pretool(self):
        deny = b'{"hookSpecificOutput":{"permissionDecision":"deny","permissionDecisionReason":"existing deny"}}'
        code, stdout, _ = self.call_main_with_trace_failure({"hookEventName":"PreToolUse"}, deny)
        self.assertEqual((code, stdout), (0, deny))
        allow = b'{"hookSpecificOutput":{"permissionDecision":"allow"}}'
        code, stdout, _ = self.call_main_with_trace_failure({"hookEventName":"PreToolUse"}, allow)
        body = json.loads(stdout)
        self.assertEqual((code, body["hookSpecificOutput"]["permissionDecision"]), (0, "deny"))
        self.assertIn("Evidence trace unavailable", body["hookSpecificOutput"]["permissionDecisionReason"])

    def test_trace_failure_non_pretool_is_error(self):
        code, stdout, _ = self.call_main_with_trace_failure({"hookEventName":"Stop"}, b'{}')
        self.assertEqual((code, stdout), (1, b""))


if __name__ == "__main__":
    unittest.main()
