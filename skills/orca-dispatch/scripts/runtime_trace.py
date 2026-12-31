#!/usr/bin/env python3
"""Per-run redacted hook trace wrapper with fail-closed PreToolUse handling."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def fp(key: bytes, namespace: str, value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return hmac.new(key, f"{namespace}\0{value}".encode(), hashlib.sha256).hexdigest()[:32]


def fail_response(runtime: str, reason: str) -> bytes:
    if runtime in ("claude", "codex"):
        value = {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                 "permissionDecision": "deny", "permissionDecisionReason": reason}}
    else:
        value = {"decision": "deny", "reason": reason}
    return json.dumps(value, separators=(",", ":")).encode()


def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def strict_json_loads(raw: bytes) -> object:
    def reject_constant(value: str) -> None:
        raise ValueError(f"invalid JSON constant: {value}")
    return json.loads(raw, object_pairs_hook=reject_duplicate_keys, parse_constant=reject_constant)


def validate_response(value: object, runtime: str, event_name: object) -> tuple[dict, str | None, bool]:
    if not isinstance(value, dict):
        raise ValueError("native hook response must be an object")
    native = runtime in ("claude", "codex")
    pretool = event_name == "PreToolUse"
    reason = value.get("reason")
    if "reason" in value and not isinstance(reason, str):
        raise ValueError("reason must be a string")

    if "hookSpecificOutput" in value:
        specific = value["hookSpecificOutput"]
        if not native:
            raise ValueError("unexpected hookSpecificOutput for the runtime")
        if not isinstance(specific, dict):
            raise ValueError("hookSpecificOutput must be an object")
        if not isinstance(event_name, str) or specific.get("hookEventName") != event_name:
            raise ValueError("hookSpecificOutput hookEventName must match the input event")
        decision = specific.get("permissionDecision")
        if pretool:
            if not isinstance(decision, str) or decision not in ("allow", "deny", "ask"):
                raise ValueError("invalid native permissionDecision")
        elif "permissionDecision" in specific:
            raise ValueError("permissionDecision requires PreToolUse")
        specific_reason = specific.get("permissionDecisionReason")
        if "permissionDecisionReason" in specific and not isinstance(specific_reason, str):
            raise ValueError("permissionDecisionReason must be a string")
        if "decision" in value:
            if decision != "deny":
                raise ValueError("ambiguous native and top-level decisions")
            # Preserve the native denial while removing the conflicting field.
            value = value.copy()
            del value["decision"]
        return value, decision, bool(reason or specific_reason)

    decision = value.get("decision")
    if "decision" in value:
        if pretool and not native:
            expected = "deny"
        elif event_name == "Stop":
            expected = "block" if native else "continue"
        else:
            expected = None
        if not isinstance(decision, str) or decision != expected:
            raise ValueError("invalid top-level decision for the input event")
    elif pretool and (native or value):
        raise ValueError("missing PreToolUse decision")
    return value, decision, bool(reason)


def safe_event_field(event: dict, primary: str, alternate: str, nested: tuple[str, ...] = ()) -> object:
    value = event.get(primary, event.get(alternate))
    for key in nested:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def record_trace(trace: Path, record: dict) -> None:
    if trace.is_symlink() or (trace.exists() and not trace.is_file()):
        raise OSError("trace target must be a regular non-symlink file")
    if os.name == "posix" and trace.exists():
        trace.chmod(0o600)
    fd = os.open(trace, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "ab") as out:
        out.write(json.dumps(record, sort_keys=True).encode() + b"\n")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--run-id", required=True)
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--hook", type=Path, required=True)
    p.add_argument("--runtime", choices=("antigravity", "codex", "claude", "pi"), required=True)
    a = p.parse_args()
    if a.run_dir.is_symlink():
        print("run directory must not be a symlink", file=sys.stderr)
        return 2
    run_dir = a.run_dir.resolve()
    if run_dir.name != a.run_id or not run_dir.is_dir():
        print("run-id/directory mismatch", file=sys.stderr); return 2
    if os.name == "posix" and run_dir.stat().st_mode & 0o077:
        print("unsafe run directory permissions", file=sys.stderr); return 2
    trace, key_path = run_dir / "events.jsonl", run_dir / "fingerprint.key"
    try:
        if not key_path.is_file() or key_path.is_symlink():
            raise OSError("missing or invalid fingerprint key")
        if os.name == "posix" and key_path.stat().st_mode & 0o077:
            raise OSError("unsafe fingerprint key permissions")
        if trace.is_symlink() or (trace.exists() and not trace.is_file()):
            raise OSError("trace target must be a regular non-symlink file")
        if os.name == "posix" and trace.exists() and trace.stat().st_mode & 0o077:
            raise OSError("unsafe trace permissions")
        key = key_path.read_bytes()
        if len(key) < 32:
            raise OSError("fingerprint key is too short")
    except OSError as exc:
        print(str(exc), file=sys.stderr); return 2

    raw = sys.stdin.buffer.read()
    pretool = False
    try:
        event = strict_json_loads(raw)
        if not isinstance(event, dict):
            raise ValueError("native event must be a JSON object")
        event_name = event.get("hook_event_name", event.get("hookEventName"))
        decision_event = event_name
        if a.runtime == "pi" and isinstance(event_name, str):
            decision_event = {"tool_call": "PreToolUse", "agent_before_settle": "Stop"}.get(event_name, event_name)
        pretool = decision_event == "PreToolUse"
        process = subprocess.run([sys.executable, str(a.hook), "hook", "--runtime", a.runtime],
                                 input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=8, check=False)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        if pretool:
            sys.stdout.buffer.write(fail_response(a.runtime, f"Hook execution failed: {exc}"))
            return 0
        print(str(exc), file=sys.stderr); return 1

    if process.stderr:
        sys.stderr.buffer.write(process.stderr)
    stdout = process.stdout
    try:
        if decision_event != "Stop" and not stdout:
            raise ValueError("native hook returned empty stdout")
        parsed = strict_json_loads(stdout) if stdout else {}
        result, decision, reason_present = validate_response(parsed, a.runtime, decision_event)
        if result is not parsed:
            stdout = json.dumps(result, separators=(",", ":")).encode()
    except (ValueError, RecursionError) as exc:
        if pretool:
            sys.stdout.buffer.write(fail_response(a.runtime, f"Hook response invalid: {exc}"))
            return 0
        print(f"Hook response invalid: {exc}", file=sys.stderr); return 1

    try:
        native_id = event.get("session_id", event.get("conversationId"))
        tool_input = safe_event_field(event, "tool_input", "toolInput")
        if tool_input is None:
            tool_input = safe_event_field(event, "toolCall", "toolCall", ("args",)) or {}
        record = {"run_id": a.run_id, "at_ns": time.time_ns(), "runtime": a.runtime,
                  "event": event_name,
                  "tool": safe_event_field(event, "tool_name", "toolName") or safe_event_field(event, "toolCall", "toolCall", ("name",)),
                  "orca_fp": fp(key, "orca", os.environ.get("ORCA_AGENT_SESSION_ID")),
                  "native_fp": fp(key, "native", native_id),
                  "decision": decision, "reason_present": reason_present,
                  "tool_input_sha256": hashlib.sha256(json.dumps(tool_input, sort_keys=True, default=str).encode()).hexdigest(),
                  "hook_exit": process.returncode, "native_outcome": "not-captured-by-hook"}
        record_trace(trace, record)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"trace write failed: {exc}", file=sys.stderr)
        if pretool:
            reason = "Evidence trace unavailable; refusing tool execution."
            sys.stdout.buffer.write(stdout if decision == "deny" else fail_response(a.runtime, reason))
            return 0
        return 1
    sys.stdout.buffer.write(stdout)
    return 128 + (-process.returncode) if process.returncode < 0 else process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
