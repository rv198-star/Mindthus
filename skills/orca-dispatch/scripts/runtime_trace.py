#!/usr/bin/env python3
"""Replay standalone Python fixtures and log unauthenticated offline observations."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from orca_runtime_hook import EVENTS, PI_EVENTS
from runtime_evidence import (
    FIXTURE_SCOPE, RUNTIMES, STATE_NAME, check_run, fingerprint, fingerprint_key, locked_run,
    private_fd, private_stat, strict_json_loads,
)

TRACE_NAME = "events.jsonl"


def string_field(value: object, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    value.encode("utf-8")
    return value


def parse_event(raw: bytes, runtime: str) -> tuple[str, str, str | None, str | None, object]:
    event = strict_json_loads(raw)
    if not isinstance(event, dict):
        raise ValueError("fixture event must be a JSON object")
    if runtime == "antigravity":
        name = string_field(event.get("hookEventName"), "hookEventName")
        native = string_field(event.get("conversationId"), "conversationId")
        call = event.get("toolCall", {})
        if not isinstance(call, dict):
            raise ValueError("toolCall must be an object")
        tool = string_field(call.get("name", event.get("toolName")), "tool name")
        inputs = call.get("args", event.get("toolInput", {}))
        canonical = name
    else:
        name = string_field(event.get("hook_event_name"), "hook_event_name")
        native = string_field(event.get("session_id"), "session_id")
        tool = string_field(event.get("tool_name"), "tool_name")
        inputs = event.get("tool_input")
        canonical = PI_EVENTS.get(name) if runtime == "pi" else name
    if canonical not in EVENTS or name is None:
        raise ValueError(f"missing or unsupported event for {runtime} fixture envelope")
    return name, canonical, native, tool, inputs


def response_decision(value: object, runtime: str, event: str) -> tuple[str | None, bool]:
    if not isinstance(value, dict):
        raise ValueError("fixture hook response must be an object")
    native = runtime in ("claude", "codex")
    reason = string_field(value["reason"], "reason") if "reason" in value else None
    if "reason" in value and reason is None:
        raise ValueError("reason must be a string")
    if "hookSpecificOutput" in value:
        specific = value["hookSpecificOutput"]
        if not native or not isinstance(specific, dict):
            raise ValueError("unexpected hookSpecificOutput for the fixture envelope")
        if specific.get("hookEventName") != event:
            raise ValueError("hookSpecificOutput hookEventName must match the input event")
        if "decision" in value:
            raise ValueError("ambiguous nested and top-level fixture decisions")
        decision = specific.get("permissionDecision")
        if event == "PreToolUse":
            if decision not in ("allow", "deny", "ask"):
                raise ValueError("invalid fixture permissionDecision")
        elif "permissionDecision" in specific:
            raise ValueError("permissionDecision requires PreToolUse")
        if "permissionDecisionReason" in specific:
            reason = specific["permissionDecisionReason"]
            if not isinstance(reason, str):
                raise ValueError("permissionDecisionReason must be a string")
        return decision, bool(reason)

    decision = value.get("decision")
    if "decision" in value:
        allowed = {"PreToolUse": None if native else "deny",
                   "Stop": "block" if native else "continue"}.get(event)
        if allowed is None or decision != allowed:
            raise ValueError("invalid top-level decision for the fixture event")
    elif event == "PreToolUse" and value:
        raise ValueError("missing fixture PreToolUse decision")
    return decision, bool(reason)


def fixture_source(path: Path) -> bytes:
    # Read one open file and replay those bytes, even if its source pathname changes later.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("fixture source must be a regular file")
        return stream.read()


def record_trace(run_fd: int, record: dict) -> None:
    with private_fd(TRACE_NAME, os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                    stat.S_IFREG, dir_fd=run_fd) as fd:
        with os.fdopen(os.dup(fd), "ab") as out:
            out.write(json.dumps(record, sort_keys=True).encode() + b"\n")


def replay(args: argparse.Namespace, raw: bytes, run_fd: int, state_fd: int, lock_fd: int) -> int:
    key = fingerprint_key(run_fd)
    record = {"run_id": args.run_id, "at_ns": time.time_ns(), "runtime": args.runtime,
              "source": "offline_replay", "scope": FIXTURE_SCOPE, "native_outcome": "origin_unknown",
              "decision": None, "decision_origin": "origin_unknown", "reason_present": False,
              "hook_exit": None}
    stage = "input_invalid"
    stdout = b""
    exit_code = 1
    try:
        name, canonical, native, tool, inputs = parse_event(raw, args.runtime)
        orca = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip()
        record.update(event=name, tool=tool, orca_fp=fingerprint(key, "orca", orca or None),
                      native_fp=fingerprint(key, "native", (native or "").strip() or None),
                      tool_input_sha256=hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest())
        stage = "execution_failed"
        source = fixture_source(args.hook)
        record["fixture_sha256"] = hashlib.sha256(source).hexdigest()
        env = {"ORCA_DISPATCH_STATE_DIR": str(args.run_dir / STATE_NAME), "ORCA_AGENT_SESSION_ID": orca}
        with tempfile.TemporaryDirectory(prefix=".replay-", dir=args.run_dir) as directory:
            snapshot = Path(directory) / args.hook.name
            snapshot.write_bytes(source)
            check_run(args.run_dir, run_fd, state_fd, lock_fd)
            child = subprocess.run([sys.executable, "-I", str(snapshot), "hook", "--runtime", args.runtime],
                                   input=raw, capture_output=True, timeout=8, check=False, env=env,
                                   cwd=args.run_dir, umask=0o077)
            record["hook_exit"] = child.returncode
        if child.stderr:
            sys.stderr.buffer.write(child.stderr)
        if child.returncode:
            record["status"] = "fixture_process_failed"
            exit_code = 128 - child.returncode if child.returncode < 0 else child.returncode
        else:
            stage = "response_invalid"
            if canonical != "Stop" and not child.stdout:
                raise ValueError("fixture hook returned empty stdout")
            result = strict_json_loads(child.stdout) if child.stdout else {}
            decision, reason_present = response_decision(result, args.runtime, canonical)
            record.update(status="decision_returned" if decision else "decision_not_returned",
                          decision=decision, decision_origin="fixture_response" if decision else "origin_unknown",
                          reason_present=reason_present)
            stdout, exit_code = child.stdout, 0
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
        record.update(status="wrapper_failed", failure_stage=stage)
        print(f"offline replay {stage}: {exc}", file=sys.stderr)

    try:
        check_run(args.run_dir, run_fd, state_fd, lock_fd)
        record_trace(run_fd, record)
    except (OSError, ValueError) as exc:
        print(f"offline replay trace unavailable: {exc}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(stdout)
    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-fixture", action="store_true", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--hook", type=Path, required=True)
    parser.add_argument("--runtime", choices=RUNTIMES, required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read()
        with locked_run(args.run_id, args.run_dir) as (run_fd, state_fd, lock_fd):
            try:
                info = os.stat(TRACE_NAME, dir_fd=run_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                private_stat(info, stat.S_IFREG, TRACE_NAME)
            return replay(args, raw, run_fd, state_fd, lock_fd)
    except (OSError, ValueError) as exc:
        print(f"offline replay unavailable: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
