#!/usr/bin/env python3
"""Per-run redacted hook trace wrapper with fail-closed PreToolUse handling."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import signal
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


def validate_response(value: object, runtime: str) -> tuple[dict, str | None]:
    if not isinstance(value, dict):
        raise ValueError("native hook response must be an object")
    decision = value.get("decision")
    if decision is not None and (not isinstance(decision, str) or decision not in ("deny", "block", "continue")):
        raise ValueError("invalid top-level decision")
    specific = None
    if "hookSpecificOutput" in value:
        specific = value["hookSpecificOutput"]
        if not isinstance(specific, dict):
            raise ValueError("hookSpecificOutput must be an object")
        native_decision = specific.get("permissionDecision")
        if native_decision is not None and (not isinstance(native_decision, str)
                                            or native_decision not in ("allow", "deny", "ask")):
            raise ValueError("invalid native permissionDecision")
        specific_reason = specific.get("permissionDecisionReason")
        if specific_reason is not None and not isinstance(specific_reason, str):
            raise ValueError("permissionDecisionReason must be a string")
    reason = value.get("reason")
    if reason is not None and not isinstance(reason, str):
        raise ValueError("reason must be a string")
    if not value and runtime in ("claude", "codex"):
        raise ValueError("native hook response is empty")
    if runtime in ("claude", "codex") and specific is not None and decision is not None:
        raise ValueError("ambiguous native and top-level decisions")
    return value, (reason if isinstance(reason, str) else None)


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
    try:
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("native event must be a JSON object")
        event_name = event.get("hook_event_name", event.get("hookEventName"))
        process = subprocess.run([sys.executable, str(a.hook), "hook", "--runtime", a.runtime],
                                 input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=8, check=False)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        if "event_name" in locals() and event_name == "PreToolUse":
            sys.stdout.buffer.write(fail_response(a.runtime, f"Hook execution failed: {exc}"))
            return 0
        print(str(exc), file=sys.stderr); return 1

    if process.stderr:
        sys.stderr.buffer.write(process.stderr)
    try:
        parsed = json.loads(process.stdout) if process.stdout else None
        if parsed is None:
            raise ValueError("native hook returned empty stdout")
        result, reason = validate_response(parsed, a.runtime)
    except (ValueError, json.JSONDecodeError) as exc:
        if event_name == "PreToolUse":
            sys.stdout.buffer.write(fail_response(a.runtime, f"Hook response invalid: {exc}"))
            return 0
        print(f"Hook response invalid: {exc}", file=sys.stderr); return 1

    ids = {"orca": os.environ.get("ORCA_AGENT_SESSION_ID"),
           "native": event.get("session_id", event.get("conversationId"))}
    specific = result.get("hookSpecificOutput")
    tool_input = safe_event_field(event, "tool_input", "toolInput")
    if tool_input is None:
        tool_input = safe_event_field(event, "toolCall", "toolCall", ("args",)) or {}
    record = {"run_id": a.run_id, "at_ns": time.time_ns(), "runtime": a.runtime,
              "event": event_name,
              "tool": safe_event_field(event, "tool_name", "toolName") or safe_event_field(event, "toolCall", "toolCall", ("name",)),
              "orca_fp": fp(key, "orca", ids["orca"]), "native_fp": fp(key, "native", ids["native"]),
              "decision": result.get("decision", specific.get("permissionDecision") if isinstance(specific, dict) else None),
              "reason_present": bool(reason or (specific.get("permissionDecisionReason") if isinstance(specific, dict) else None)),
              "tool_input_sha256": hashlib.sha256(json.dumps(tool_input, sort_keys=True, default=str).encode()).hexdigest(),
              "hook_exit": process.returncode, "native_outcome": "not-captured-by-hook"}
    try:
        record_trace(trace, record)
    except OSError as exc:
        print(f"trace write failed: {exc}", file=sys.stderr)
        if event_name == "PreToolUse":
            denied = result.get("decision") == "deny" or (isinstance(specific, dict) and specific.get("permissionDecision") == "deny")
            sys.stdout.buffer.write(process.stdout if denied else fail_response(a.runtime, "Evidence trace unavailable; refusing tool execution."))
            return 0
        return 1
    sys.stdout.buffer.write(process.stdout)
    return 128 + (-process.returncode) if process.returncode < 0 else process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
