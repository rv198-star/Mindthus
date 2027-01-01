import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "skills/orca-dispatch/scripts/runtime_trace.py"


def load_trace():
    spec = importlib.util.spec_from_file_location("runtime_trace", TRACE)
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(TRACE.parent), *sys.path]):
        spec.loader.exec_module(module)
    return module


@unittest.skipUnless(os.name == "posix", "offline fixtures require POSIX")
class RuntimeTraceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.trace = load_trace()
        from runtime_evidence import create_run
        self.run_id, self.run_dir = create_run(self.root)
        self.state = self.run_dir / "candidate-state"
        self.key = self.run_dir / "fingerprint.key"
        self.log = self.run_dir / "events.jsonl"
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
        self.argv = [str(TRACE), "--offline-fixture", "--run-id", self.run_id, "--run-dir",
                     str(self.run_dir), "--hook", str(self.hook), "--runtime", "claude"]

    def cli(self, payload):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return subprocess.run([sys.executable, *self.argv], input=raw, capture_output=True)

    def records(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_success_forwards_validated_fixture_bytes_and_records_their_origin(self):
        (self.run_dir / "preflight.json").write_text('{"claimed_verified":true}')
        out = b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny"}}\n'
        err = b"fixture diagnostic\n"
        result = self.cli({"hook_event_name": "PreToolUse", "session_id": "private-id",
                           "raw_out_hex": out.hex(), "stderr_hex": err.hex()})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, out, err))
        record, = self.records()
        self.assertEqual(record["decision"], "deny")
        self.assertEqual(record["hook_exit"], 0)
        self.assertEqual(record["status"], "decision_returned")
        self.assertEqual(record["decision_origin"], "fixture_response")
        self.assertEqual(record["native_outcome"], "origin_unknown")
        self.assertEqual(record["source"], "offline_replay")
        self.assertEqual(record["scope"], "untrusted_offline_fixture")
        self.assertNotIn(b"private-id", self.log.read_bytes())

    def test_nonzero_child_and_signal_are_observed_without_a_decision(self):
        out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny"}}
        result = self.cli({"hook_event_name": "PreToolUse", "response": out, "exit": 7})
        self.assertEqual((result.returncode, result.stdout), (7, b""))
        self.hook.write_text(
            "import os,signal,sys\n"
            "sys.stdin.read()\n"
            "sys.stderr.write('stop diagnostic\\n')\n"
            "sys.stderr.flush()\n"
            "os.kill(os.getpid(), signal.SIGTERM)\n"
        )
        result = self.cli({"hook_event_name": "Stop"})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (143, b"", b"stop diagnostic\n"))
        for record, child_exit in zip(self.records(), (7, -15), strict=True):
            self.assertEqual((record["status"], record["decision"], record["hook_exit"]),
                             ("fixture_process_failed", None, child_exit))

    def test_empty_success_all_four_adapters_leaves_origin_unknown(self):
        self.argv[self.argv.index("--hook") + 1] = str(TRACE.with_name("orca_runtime_hook.py"))
        cases = {
            "claude": {"hook_event_name": "PreToolUse"},
            "codex": {"hook_event_name": "PreToolUse"},
            "pi": {"hook_event_name": "tool_call"},
            "antigravity": {"hookEventName": "PreToolUse"},
        }
        for runtime, event in cases.items():
            with self.subTest(runtime=runtime):
                self.argv[-1] = runtime
                result = self.cli(event)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"{}\n", b""))
        self.assertEqual(len(self.records()), len(cases))
        for record in self.records():
            self.assertEqual((record["status"], record["decision_origin"], record["decision"], record["hook_exit"]),
                             ("decision_not_returned", "origin_unknown", None, 0))

    def test_event_fields_follow_only_the_selected_runtime_envelope(self):
        aliases = {"hook_event_name": "Stop", "session_id": "snake-id", "tool_name": "snake-tool",
                   "tool_input": {"snake": 1}, "hookEventName": "PreToolUse", "conversationId": "camel-id",
                   "toolName": "camel-tool", "toolInput": {"camel": 1},
                   "toolCall": {"name": "nested-tool", "args": {}}}
        with patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID": " fixture-orca "}):
            for runtime in ("antigravity", "claude", "codex", "pi"):
                self.argv[-1] = runtime
                payload = dict(aliases)
                if runtime == "pi":
                    payload["hook_event_name"] = "tool_call"
                self.assertEqual(self.cli(payload).returncode, 0)
        key = self.key.read_bytes()
        expected = (("PreToolUse", "nested-tool", "camel-id", {}),
                    ("Stop", "snake-tool", "snake-id", {"snake": 1}),
                    ("Stop", "snake-tool", "snake-id", {"snake": 1}),
                    ("tool_call", "snake-tool", "snake-id", {"snake": 1}))
        for record, (event, tool, native, inputs) in zip(self.records(), expected, strict=True):
            self.assertEqual((record["event"], record["tool"]), (event, tool))
            self.assertEqual(record["native_fp"], self.trace.fingerprint(key, "native", native))
            self.assertEqual(record["orca_fp"], self.trace.fingerprint(key, "orca", "fixture-orca"))
            self.assertEqual(record["tool_input_sha256"], hashlib.sha256(json.dumps(inputs).encode()).hexdigest())
        self.assertNotIn(b"fixture-orca", self.log.read_bytes())

    def test_wrong_envelope_and_bad_identity_or_tool_object_fail_before_child(self):
        marker = self.root / "child-ran"
        self.hook.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\nprint('{{}}')\n")
        for runtime, payload in (
            ("claude", {"hookEventName": "PreToolUse"}),
            ("codex", {"hook_event_name": "PreToolUse", "session_id": 7}),
            ("pi", {"hook_event_name": "PreToolUse", "hookEventName": "tool_call"}),
            ("antigravity", {"hookEventName": "PreToolUse", "toolCall": None}),
            ("claude", {"hook_event_name": "PreToolUse", "session_id": "\ud800"}),
        ):
            with self.subTest(runtime=runtime, payload=payload):
                self.argv[-1] = runtime
                result = self.cli(payload)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertFalse(marker.exists())
        self.assertTrue(all(record["failure_stage"] == "input_invalid" for record in self.records()))
        self.argv[-1] = "claude"
        self.assertEqual(self.cli({"hook_event_name": "PreToolUse"}).returncode, 0)
        self.assertTrue(marker.is_file())

    def test_duplicate_input_and_invalid_numbers_fail_before_child_with_working_marker(self):
        marker = self.root / "child-ran"
        self.hook.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\nprint('{{}}')\n")
        for raw in (b'{"hook_event_name":"PreToolUse","hook_event_name":"Stop"}',
                    b'{"hook_event_name":"PreToolUse","tool_input":{"nested":{"key":1,"key":2}}}',
                    b'{"hook_event_name":"PreToolUse","tool_input":{"x":NaN}}',
                    b'{"hook_event_name":"PreToolUse","tool_input":{"x":Infinity}}',
                    b'{"hook_event_name":"PreToolUse","tool_input":{"x":-Infinity}}',
                    b'{"hook_event_name":"PreToolUse","tool_input":{"x":1e999}}'):
            with self.subTest(raw=raw):
                result = self.cli(raw)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"input_invalid", result.stderr)
                self.assertFalse(marker.exists())
        self.assertEqual([r["failure_stage"] for r in self.records()], ["input_invalid"] * 6)
        self.assertEqual(self.cli(b'{"hook_event_name":"PreToolUse","tool_input":{"x":1}}').returncode, 0)
        self.assertTrue(marker.is_file())

    def test_malformed_and_ambiguous_responses_log_wrapper_failure_for_each_run(self):
        cases = (
            (b"", b"empty stdout"),
            (b'{"hookSpecificOutput":null}', b"unexpected hookSpecificOutput"),
            (b'{"hookSpecificOutput":{"hookEventName":"Stop","permissionDecision":"deny"}}', b"must match"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":null}}',
             b"invalid fixture permissionDecision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"permissionDecisionReason":null}}', b"permissionDecisionReason must be a string"),
            (b'{"decision":null}', b"invalid top-level decision"),
            (b'{"reason":3}', b"reason must be a string"),
            (b'{"decision":"deny","decision":"allow"}', b"duplicate JSON key: decision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"permissionDecision":"allow"}}', b"duplicate JSON key: permissionDecision"),
            (b'{"hookSpecificOutput":{},"hookSpecificOutput":{}}', b"duplicate JSON key: hookSpecificOutput"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
             b'"meta":{"nested":{"decision":"allow","decision":"deny"}}}}', b"duplicate JSON key: decision"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny"},"decision":null}',
             b"ambiguous"),
            (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"},'
             b'"extra":[NaN]}', b"invalid JSON constant"),
        )
        marker = b"fixture emitted response\n"
        for response, error in cases:
            with self.subTest(response=response):
                result = self.cli({"hook_event_name": "PreToolUse", "raw_out_hex": response.hex(),
                                   "stderr_hex": marker.hex()})
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(marker, result.stderr)
                self.assertIn(error, result.stderr)
        self.assertEqual(len(self.records()), len(cases))
        for record in self.records():
            self.assertEqual((record["status"], record["failure_stage"], record["hook_exit"]),
                             ("wrapper_failed", "response_invalid", 0))
            self.assertIsNone(record["decision"])
            self.assertEqual(record["native_outcome"], "origin_unknown")

    def test_valid_pi_and_antigravity_tool_denials_and_stop_continuations(self):
        for runtime, field, tool, stop, stop_decision in (
            ("pi", "hook_event_name", "tool_call", "agent_before_settle", "continue"),
            ("antigravity", "hookEventName", "PreToolUse", "Stop", "continue"),
            ("codex", "hook_event_name", "PreToolUse", "Stop", "block"),
        ):
            self.argv[-1] = runtime
            if runtime != "codex":
                self.assertEqual(self.cli({field: tool, "response": {"decision": "deny"}}).returncode, 0)
            self.assertEqual(self.cli({field: stop, "response": {"decision": stop_decision}}).returncode, 0)
        self.assertEqual([r["decision"] for r in self.records()], ["deny", "continue", "deny", "continue", "block"])

    def test_replay_runs_single_child_using_local_state(self):
        foreign = self.root / "foreign"
        self.hook.write_text(
            "import os, sys\nfrom pathlib import Path\nsys.stdin.read()\n"
            "with (Path(os.environ['ORCA_DISPATCH_STATE_DIR']) / 'invocations').open('a') as out:\n"
            "    out.write('call\\n')\nprint('{}')\n")
        with patch.dict(os.environ, {"ORCA_DISPATCH_STATE_DIR": str(foreign)}):
            result = self.cli({"hook_event_name": "Stop"})
        self.assertEqual((result.returncode, json.loads(result.stdout)), (0, {}))
        self.assertEqual((self.state / "invocations").read_text(), "call\n")
        self.assertFalse(foreign.exists())

    def test_replay_waits_for_the_same_lock_as_fixture_writes(self):
        with self.trace.locked_run(self.run_id, self.run_dir):
            child = subprocess.Popen([sys.executable, *self.argv], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    child.communicate(b'{"hook_event_name":"Stop"}', timeout=0.2)
                self.assertFalse(self.log.exists())
            except BaseException:
                child.kill()
                child.communicate()
                raise
        with child:
            result, stderr = child.communicate(timeout=5)
        self.assertEqual((child.returncode, result, stderr), (0, b"{}", b""))

    def direct_main(self):
        stdout = io.BytesIO()
        with patch.object(sys, "argv", self.argv), \
             patch.object(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b'{"hook_event_name":"PreToolUse"}'))), \
             patch.object(sys, "stdout", SimpleNamespace(buffer=stdout)), patch("sys.stderr", new_callable=io.StringIO) as stderr:
            code = self.trace.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_source_replaced_after_read_replays_the_snapshot(self):
        real_read = self.trace.fixture_source
        original = self.hook.read_bytes()

        def swap(path):
            source = real_read(path)
            replacement = self.root / "replacement.py"
            replacement.write_text("raise SystemExit(44)\n")
            replacement.replace(path)
            return source

        with patch.object(self.trace, "fixture_source", side_effect=swap):
            self.assertEqual(self.direct_main(), (0, b"{}", ""))
        self.assertEqual(self.records()[0]["fixture_sha256"], hashlib.sha256(original).hexdigest())
        result = self.cli({"hook_event_name": "PreToolUse"})
        self.assertEqual((result.returncode, result.stdout), (44, b""))

    def test_execution_exception_logs_failure_without_synthesizing_a_decision(self):
        with patch.object(self.trace.subprocess, "run", side_effect=subprocess.TimeoutExpired("fixture", 8)):
            code, out, err = self.direct_main()
        self.assertEqual((code, out), (1, b""))
        self.assertIn("execution_failed", err)
        record, = self.records()
        self.assertEqual((record["status"], record["failure_stage"], record["hook_exit"], record["decision"]),
                         ("wrapper_failed", "execution_failed", None, None))

    def test_trace_failure_is_observable_and_suppresses_fixture_response(self):
        self.hook.write_text(
            "print('{\"hookSpecificOutput\":{\"hookEventName\":\"PreToolUse\",\"permissionDecision\":\"deny\"}}')\n"
        )
        with patch.object(self.trace, "record_trace", side_effect=OSError("synthetic disk failure")):
            code, out, err = self.direct_main()
        self.assertEqual((code, out), (2, b""))
        self.assertIn("trace unavailable: synthetic disk failure", err)
        self.assertFalse(self.log.exists())

    def test_opt_in_and_private_paths_are_required(self):
        event = {"hook_event_name": "PreToolUse"}
        self.argv.remove("--offline-fixture")
        self.assertEqual(self.cli(event).returncode, 2)
        self.argv.insert(1, "--offline-fixture")
        self.key.chmod(0o644)
        self.assertEqual(self.cli(event).returncode, 2)
        self.key.chmod(0o600)
        foreign = self.root / "foreign"
        foreign.mkdir(mode=0o700)
        self.state.rmdir()
        self.state.symlink_to(foreign, target_is_directory=True)
        self.assertEqual(self.cli(event).returncode, 2)
        self.assertEqual(list(foreign.iterdir()), [])
        self.assertFalse(self.log.exists())
        self.state.unlink()
        self.state.mkdir(mode=0o700)
        self.log.symlink_to(foreign / "external-log")
        result = self.cli(event)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"unsafe fixture file type", result.stderr)
        self.assertEqual(list(foreign.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
