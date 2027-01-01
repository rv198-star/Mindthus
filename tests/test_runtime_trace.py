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
    with patch.object(sys, "path", [str(TRACE.parent), *sys.path]):
        spec.loader.exec_module(module)
    return module


class RuntimeTraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve(); self.run_id = "trace-test-run"
        self.run_dir = self.root / self.run_id; self.run_dir.mkdir(mode=0o700)
        self.state = self.run_dir / "candidate-state"; self.state.mkdir(mode=0o700)
        self.key = self.run_dir / "fingerprint.key"; self.key.write_bytes(b"k" * 32); self.key.chmod(0o600)
        self.hook = self.root / "hook.py"
        self.hook.write_text(
            "import json, sys\n"
            "event = json.load(sys.stdin)\n"
            "if 'raw_out_hex' in event:\n"
            "    sys.stdout.buffer.write(bytes.fromhex(event['raw_out_hex']))\n"
            "else:\n"
            "    sys.stdout.buffer.write(json.dumps(event.get('response', {})).encode())\n"
            "if 'stderr_hex' in event:\n"
            "    sys.stderr.buffer.write(bytes.fromhex(event['stderr_hex']))\n"
            "sys.exit(event.get('exit', 0))\n"
        )
        self.argv = [str(TRACE), "--run-id", self.run_id, "--run-dir", str(self.run_dir),
                     "--hook", str(self.hook), "--runtime", "claude"]

    def cli(self, raw):
        return subprocess.run([sys.executable, *self.argv], input=raw, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=False)

    def test_real_cli_forwards_raw_bytes_stderr_and_exit_status(self):
        out = b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny"}}\n'
        err = b"native diagnostic\n"
        payload = {"hook_event_name": "PreToolUse", "session_id": "private-id",
                   "raw_out_hex": out.hex(), "stderr_hex": err.hex(), "exit": 7}
        result = self.cli(json.dumps(payload).encode())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (7, out, err))
        record = json.loads((self.run_dir / "events.jsonl").read_text())
        self.assertEqual((record["decision"], record["hook_exit"]), ("deny", 7))
        self.assertNotIn(b"private-id", (self.run_dir / "events.jsonl").read_bytes())

    def test_real_child_signal_is_shell_compatible_and_keeps_deny_reason(self):
        out = (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse",'
               b'"permissionDecision":"deny","permissionDecisionReason":"keep me"}}')
        self.hook.write_text("import json,os,signal,sys\ne=json.load(sys.stdin)\nsys.stdout.buffer.write(bytes.fromhex(e['raw_out_hex']))\nsys.stdout.buffer.flush()\nos.kill(os.getpid(), signal.SIGTERM)\n")
        result = self.cli(json.dumps({"hook_event_name": "PreToolUse", "raw_out_hex": out.hex()}).encode())
        self.assertEqual(result.returncode, 143)
        self.assertEqual(result.stdout, out)
        self.assertIn(b"keep me", result.stdout)

    def test_empty_stdout_on_pretool_fails_closed(self):
        self.hook.write_text("import sys\nsys.stdin.read()\nsys.exit(0)\n")
        raw = b'{"hookEventName":"PreToolUse","session_id":"s"}'
        result = self.cli(raw); body = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(body["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("empty stdout", body["hookSpecificOutput"]["permissionDecisionReason"])
    def test_all_four_empty_success_results_are_offline_no_op_not_allow(self):
        self.argv[self.argv.index("--hook") + 1] = str(TRACE.with_name("orca_runtime_hook.py"))
        for runtime in ("codex", "claude", "pi", "antigravity"):
            with self.subTest(runtime=runtime):
                self.argv[-1] = runtime
                event = ({"hook_event_name": "tool_call"} if runtime == "pi"
                         else {"hookEventName": "PreToolUse"})
                result = self.cli(json.dumps(event).encode())
                self.assertEqual((result.returncode, json.loads(result.stdout)), (0, {}))
        entries = [json.loads(line) for line in (self.run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual([row["runtime"] for row in entries], ["codex", "claude", "pi", "antigravity"])
        self.assertTrue(all(row["decision"] is None and row["hook_exit"] == 0 for row in entries))
        self.assertTrue(all(row["native_outcome"] == "not-captured-by-hook" for row in entries))

    def test_replay_overrides_parent_state_and_calls_child_once(self):
        foreign = self.root / "foreign"
        self.hook.write_text(
            "import os, sys\nfrom pathlib import Path\nsys.stdin.read()\n"
            "with (Path(os.environ['ORCA_DISPATCH_STATE_DIR']) / 'invocations').open('a') as out:\n"
            "    out.write('call\\n')\nprint('{}')\n")
        with patch.dict(os.environ, {"ORCA_DISPATCH_STATE_DIR": str(foreign)}):
            result = self.cli(b'{"hookEventName":"Stop"}')
        self.assertEqual((result.returncode, json.loads(result.stdout)), (0, {}))
        self.assertEqual((self.state / "invocations").read_text(), "call\n")
        self.assertFalse(foreign.exists())

    def test_replay_refuses_symlinked_state(self):
        self.state.rmdir()
        foreign = self.root / "foreign"
        foreign.mkdir(mode=0o700)
        self.state.symlink_to(foreign, target_is_directory=True)
        self.assertEqual(self.cli(b'{"hookEventName":"PreToolUse"}').returncode, 2)
        self.assertEqual(list(foreign.iterdir()), [])
        self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_nested_and_nullable_malformed_responses_fail_closed(self):
        cases = (
            (b'{"hookSpecificOutput":null}', "hookSpecificOutput must be an object"),
            (b'{"hookSpecificOutput":[]}', "hookSpecificOutput must be an object"),
            (b'{"hookSpecificOutput":{}}', "hookEventName must match"),
            (b'{"hookSpecificOutput":{"hookEventName":"Stop","permissionDecision":"deny"}}',
             "hookEventName must match"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse"}}', "invalid native permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":null}}',
             "invalid native permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":7}}',
             "invalid native permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"permissionDecisionReason":null}}', "permissionDecisionReason must be a string"),
            (b'{"decision":[]}', "invalid top-level decision"),
            (b'{"decision":null}', "invalid top-level decision"),
            (b'{"decision":"block"}', "invalid top-level decision"),
            (b'{"reason":3}', "reason must be a string"),
        )
        marker = b"fixture emitted response\n"
        for response, error in cases:
            with self.subTest(response=response):
                payload = {"hookEventName": "PreToolUse", "raw_out_hex": response.hex(), "stderr_hex": marker.hex()}
                result = self.cli(json.dumps(payload).encode())
                self.assertEqual(result.stderr, marker)
                specific = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual((result.returncode, specific["permissionDecision"]), (0, "deny"))
                self.assertIn(error, specific["permissionDecisionReason"])
        self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_nested_native_deny_overrides_conflicting_top_level_decision(self):
        specific = {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": "original denial"}
        for top_level in (None, "continue"):
            with self.subTest(top_level=top_level):
                payload = {"hook_event_name": "PreToolUse",
                           "response": {"decision": top_level, "hookSpecificOutput": specific}}
                result = self.cli(json.dumps(payload).encode())
                self.assertEqual((result.returncode, result.stderr), (0, b""))
                self.assertEqual(json.loads(result.stdout), {"hookSpecificOutput": specific})
        records = [json.loads(line) for line in (self.run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual([(r["decision"], r["reason_present"]) for r in records], [("deny", True)] * 2)

    def test_pi_tool_call_uses_pretool_validation(self):
        self.argv[-1] = "pi"
        accepted = self.cli(b'{"hook_event_name":"tool_call","response":{}}')
        self.assertEqual((accepted.returncode, accepted.stdout), (0, b"{}"))
        result = self.cli(b'{"hook_event_name":"tool_call","response":{"decision":null}}')
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        body = json.loads(result.stdout)
        self.assertEqual(body["decision"], "deny")
        self.assertIn("invalid top-level decision", body["reason"])

    def test_stop_empty_stdout_preserves_empty_result_and_signal_status(self):
        self.hook.write_text(
            "import os,signal,sys\nsys.stdin.read()\n"
            "sys.stderr.write('stop diagnostic\\n')\nsys.stderr.flush()\n"
            "os.kill(os.getpid(), signal.SIGTERM)\n"
        )
        result = self.cli(b'{"hook_event_name":"Stop"}')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (143, b"", b"stop diagnostic\n"))
        record = json.loads((self.run_dir / "events.jsonl").read_text())
        self.assertEqual((record["event"], record["decision"], record["hook_exit"]), ("Stop", None, -15))

    def test_stop_accepts_native_noop_and_block(self):
        cases = (
            ("claude", "Stop", {}),
            ("claude", "Stop", {"decision": "block", "reason": "continue work"}),
            ("pi", "agent_before_settle", {"decision": "continue", "reason": "continue work"}),
        )
        for runtime, event, response in cases:
            with self.subTest(runtime=runtime, response=response):
                self.argv[-1] = runtime
                result = self.cli(json.dumps({"hook_event_name": event, "response": response}).encode())
                self.assertEqual((result.returncode, result.stderr), (0, b""))
                self.assertEqual(json.loads(result.stdout), response)

    def test_duplicate_keys_fail_closed_for_pretool_responses(self):
        cases = (
            (b'{"decision":"deny","decision":"allow"}', "duplicate JSON key: decision"),
            (b'{"decision":"allow","decision":"deny"}', "duplicate JSON key: decision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"permissionDecision":"allow"}}', "duplicate JSON key: permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow",'
             b'"permissionDecision":"deny"}}', "duplicate JSON key: permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny"},'
             b'"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}',
             "duplicate JSON key: hookSpecificOutput"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"meta":{"nested":{"decision":"allow","decision":"deny"}}}}',
             "duplicate JSON key: decision"),
        )
        for response, error in cases:
            with self.subTest(response=response):
                result = self.cli(json.dumps({"hookEventName":"PreToolUse", "raw_out_hex":response.hex()}).encode())
                body = json.loads(result.stdout)
                self.assertEqual(body["hookSpecificOutput"]["permissionDecision"], "deny")
                self.assertIn(error, body["hookSpecificOutput"]["permissionDecisionReason"])
                self.assertEqual(result.returncode, 0)
                self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_non_pretool_duplicate_response_keeps_native_failure_semantics(self):
        for runtime, event in (("claude", "Stop"), ("pi", "agent_before_settle")):
            with self.subTest(runtime=runtime):
                self.argv[-1] = runtime
                response = b'{"decision":"block","decision":"continue"}'
                result = self.cli(json.dumps({"hook_event_name":event, "raw_out_hex":response.hex()}).encode())
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"duplicate JSON key: decision", result.stderr)
                self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_duplicate_keys_in_input_event_fail_before_child(self):
        marker = self.root / "duplicate-event-child-ran"
        self.hook.write_text(f"from pathlib import Path\\nPath({str(marker)!r}).touch()\\n")
        result = self.cli(b'{"hookEventName":"PreToolUse","hookEventName":"Stop"}')
        self.assertEqual(result.returncode, 1)
        self.assertFalse(marker.exists())
        self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_non_json_numeric_constants_in_input_fail_before_child(self):
        marker = self.root / "invalid-number-child-ran"
        self.hook.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n")
        for constant in (b"NaN", b"Infinity", b"-Infinity"):
            with self.subTest(constant=constant):
                raw = b'{"hookEventName":"PreToolUse","toolInput":{"values":[' + constant + b']}}'
                result = self.cli(raw)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"invalid JSON constant: " + constant, result.stderr)
                self.assertFalse(marker.exists())
                self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_non_json_numeric_constants_in_allow_response_are_rejected(self):
        for constant in (b"NaN", b"Infinity", b"-Infinity"):
            with self.subTest(constant=constant):
                response = (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse",'
                            b'"permissionDecision":"allow"},"extra":{"values":[' + constant + b']}}')
                payload = {"hookEventName": "PreToolUse", "raw_out_hex": response.hex()}
                result = self.cli(json.dumps(payload).encode())
                self.assertEqual((result.returncode, result.stderr), (0, b""))
                self.assertEqual(json.loads(result.stdout), {"hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": "Hook response invalid: invalid JSON constant: " + constant.decode(),
                }})
                self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_nested_non_deny_conflicting_top_level_decision_rejected(self):
        for decision in ("allow", "ask"):
            with self.subTest(decision=decision):
                response = {"decision": None, "hookEventName":"PreToolUse", "hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "permissionDecision": decision}}
                output = json.dumps(response, separators=(",", ":")).encode()
                result = self.cli(json.dumps({"hook_event_name":"PreToolUse", "raw_out_hex":output.hex()}).encode())
                self.assertEqual((result.returncode, result.stderr), (0, b""))
                body = json.loads(result.stdout)
                self.assertEqual(body["hookSpecificOutput"]["permissionDecision"], "deny")
                self.assertIn("ambiguous", body["hookSpecificOutput"]["permissionDecisionReason"].lower())
                self.assertFalse((self.run_dir / "events.jsonl").exists())

    def test_trace_failure_with_conflicting_nested_deny_still_forwards_deny(self):
        module = load_trace()
        nested = {"hookEventName":"PreToolUse", "permissionDecision":"deny",
                  "permissionDecisionReason":"keep native deny"}
        output = json.dumps({"decision":"continue", "hookSpecificOutput":nested}, separators=(",", ":")).encode()
        raw = json.dumps({"hookEventName":"PreToolUse", "raw_out_hex":output.hex()}).encode()
        stdout = bytearray(); stderr = bytearray()
        class In: buffer = type("Buffer", (), {"read": lambda _: raw})()
        class Out: buffer = type("Buffer", (), {"write": lambda _, data: stdout.extend(data)})()
        class Err:
            def write(self, data): stderr.extend(data.encode() if isinstance(data, str) else data)
            buffer = type("Buffer", (), {"write": lambda _, data: stderr.extend(data)})()
        with patch.object(sys, "argv", self.argv), patch.object(sys, "stdin", In()), \
             patch.object(sys, "stdout", Out()), patch.object(sys, "stderr", Err()), \
             patch.object(module, "record_trace", side_effect=OSError("synthetic disk failure")):
            code = module.main()
        self.assertEqual(code, 0)
        forwarded = json.loads(stdout)
        self.assertEqual(forwarded, {"hookSpecificOutput":nested})
        self.assertIn(b"synthetic disk failure", stderr)

    def test_malformed_non_pretool_fails_without_forwarding(self):
        for raw_out in (b"not-json", b"null"):
            with self.subTest(raw_out=raw_out):
                payload = {"hookEventName": "Stop", "raw_out_hex": raw_out.hex()}
                result = self.cli(json.dumps(payload).encode())
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"Hook response invalid:", result.stderr)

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
        result = self.cli(b'{"hookEventName":"PreToolUse"}')
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"unsafe run directory permissions", result.stderr)

    def test_run_dir_symlink_is_rejected_before_probe(self):
        alias_parent = self.root / "aliases"
        alias_parent.mkdir()
        alias = alias_parent / self.run_id
        alias.symlink_to(self.run_dir, target_is_directory=True)
        self.argv[self.argv.index("--run-dir") + 1] = str(alias)
        marker = self.root / "child-ran"
        self.hook.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n")
        result = self.cli(b'{"hookEventName":"PreToolUse"}')
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"run directory must not be a symlink", result.stderr)
        self.assertFalse(marker.exists())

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
        deny = (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse",'
                b'"permissionDecision":"deny","permissionDecisionReason":"existing deny"}}')
        code, stdout, _ = self.call_main_with_trace_failure({"hookEventName":"PreToolUse"}, deny)
        self.assertEqual((code, stdout), (0, deny))
        allow = b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}'
        code, stdout, _ = self.call_main_with_trace_failure({"hookEventName":"PreToolUse"}, allow)
        body = json.loads(stdout)
        self.assertEqual((code, body["hookSpecificOutput"]["permissionDecision"]), (0, "deny"))
        self.assertIn("Evidence trace unavailable", body["hookSpecificOutput"]["permissionDecisionReason"])

    def test_trace_failure_non_pretool_is_error(self):
        code, stdout, stderr = self.call_main_with_trace_failure({"hookEventName":"Stop"}, b'{}')
        self.assertEqual((code, stdout), (1, b""))
        self.assertIn(b"synthetic disk failure", stderr)

    def test_trace_construction_failure_uses_same_refusal_path(self):
        for decision in ("allow", "deny"):
            with self.subTest(decision=decision):
                specific = {"hookEventName": "PreToolUse", "permissionDecision": decision,
                            "permissionDecisionReason": "native reason"}
                out = json.dumps({"hookSpecificOutput": specific}).encode()
                payload = {"hook_event_name": "PreToolUse", "session_id": "\ud800", "raw_out_hex": out.hex()}
                result = self.cli(json.dumps(payload).encode())
                self.assertEqual(result.returncode, 0)
                self.assertIn(b"trace write failed:", result.stderr)
                if decision == "deny":
                    self.assertEqual(result.stdout, out)
                else:
                    response = json.loads(result.stdout)["hookSpecificOutput"]
                    self.assertEqual(response["permissionDecision"], "deny")
                    self.assertIn("Evidence trace unavailable", response["permissionDecisionReason"])
        self.assertFalse((self.run_dir / "events.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
