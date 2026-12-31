#!/usr/bin/env python3
"""Per-run redacted hook trace wrapper; forwards native result unchanged."""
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
    message = f"{namespace}\0{value}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()[:32]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--run-id", required=True)
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--hook", type=Path, required=True)
    p.add_argument("--runtime", required=True)
    a = p.parse_args()
    run_dir = a.run_dir.resolve()
    if run_dir.name != a.run_id or not run_dir.is_dir():
        print("run-id/directory mismatch", file=sys.stderr); return 2
    trace = run_dir / "events.jsonl"
    key_path = run_dir / "fingerprint.key"
    if not key_path.is_file() or (os.name == "posix" and trace.exists() and trace.is_file()
                                   and trace.stat().st_mode & 0o077):
        print("missing key or unsafe trace permissions", file=sys.stderr); return 2
    raw = sys.stdin.buffer.read()
    try:
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("native event must be a JSON object")
        process = subprocess.run([sys.executable, str(a.hook), "hook", "--runtime", a.runtime],
                                 input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=8, check=False)
        result = json.loads(process.stdout or b"{}")
        if not isinstance(result, dict):
            raise ValueError("native hook response must be a JSON object")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr); return 1
    ids = {"orca": os.environ.get("ORCA_AGENT_SESSION_ID"),
           "native": event.get("session_id", event.get("conversationId"))}
    specific = result.get("hookSpecificOutput", {}) if isinstance(result, dict) else {}
    tool_input = event.get("tool_input", event.get("toolInput", event.get("toolCall", {}).get("args", {})))
    record = {"run_id": a.run_id, "at_ns": time.time_ns(), "runtime": a.runtime,
              "event": event.get("hook_event_name", event.get("hookEventName")),
              "tool": event.get("tool_name", event.get("toolName", event.get("toolCall", {}).get("name"))),
              "orca_fp": fp(key_path.read_bytes(), "orca", ids["orca"]),
              "native_fp": fp(key_path.read_bytes(), "native", ids["native"]),
              "decision": result.get("decision", specific.get("permissionDecision")),
              "reason_present": bool(result.get("reason", specific.get("permissionDecisionReason"))),
              "tool_input_sha256": hashlib.sha256(json.dumps(tool_input, sort_keys=True, default=str).encode()).hexdigest(),
              "hook_exit": process.returncode, "native_outcome": "not-captured-by-hook"}
    try:
        if os.name == "posix" and trace.exists():
            trace.chmod(0o600)
        fd = os.open(trace, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "ab") as out:
            out.write(json.dumps(record, sort_keys=True).encode() + b"\n")
    except OSError as exc:
        print(f"trace write failed: {exc}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(process.stdout)
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
