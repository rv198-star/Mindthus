#!/usr/bin/env python3
"""Private, per-run preflight and exact candidate binding helpers for offline/live probes."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def private_dir(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        path.chmod(0o700)
    except OSError as exc:
        raise RuntimeError(f"cannot protect run directory: {path}") from exc
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise RuntimeError("run directory is not private")


def create_run(parent: Path) -> tuple[str, Path]:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for _ in range(20):
        run_id = f"{stamp}-{secrets.token_hex(6)}"
        path = parent / run_id
        try:
            private_dir(path)
            (path / "fingerprint.key").write_bytes(secrets.token_bytes(32))
            if os.name == "posix":
                (path / "fingerprint.key").chmod(0o600)
            return run_id, path
        except FileExistsError:
            continue
    raise RuntimeError("could not allocate unique run directory")


def preflight(expected_path: Path, observed_path: Path, out: Path) -> bool:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    observed = json.loads(observed_path.read_text(encoding="utf-8"))
    keys = ("git_sha", "pack_sha256", "version", "manifest_sha256", "scripts")
    result = {"expected": expected, "observed": observed,
              "matches": all(expected.get(k) == observed.get(k) for k in keys)}
    if set(expected) != set(keys) or set(observed) != set(keys):
        result["matches"] = False
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    if os.name == "posix":
        out.chmod(0o600)
    return result["matches"]


def registry(state_dir: Path, hook: Path, runtime: str, session: str, native: str) -> dict:
    env = {**os.environ, "ORCA_DISPATCH_STATE_DIR": str(state_dir.resolve())}
    result = subprocess.run([sys.executable, str(hook), "status", "--runtime", runtime],
                            env=env, capture_output=True, text=True, check=True, timeout=5)
    bindings = json.loads(result.stdout).get("bindings", {})
    prefix = json.dumps([runtime, session, native], separators=(",", ":"))
    entry = bindings.get(prefix)
    if not isinstance(entry, dict):
        raise RuntimeError("exact candidate binding not found")
    if (entry.get("runtime") != runtime or entry.get("orca_session_id") != session
            or entry.get("conversation_id") != native or entry.get("role") not in ("home", "task-line", "worker")):
        raise RuntimeError("candidate binding readback mismatch")
    return entry


def bind(args: argparse.Namespace) -> None:
    if not args.run_dir.is_dir() or args.run_dir.name != args.run_id:
        raise RuntimeError("run-id and private run directory do not match")
    if not args.preflight.is_file():
        raise RuntimeError("successful preflight record required before bind")
    check = json.loads(args.preflight.read_text(encoding="utf-8"))
    if check.get("matches") is not True:
        raise RuntimeError("preflight failed; refusing bind")
    state = args.state_dir.resolve()
    default = (Path.home() / ".local/state/orca-dispatch").resolve()
    if state == default or not state.is_relative_to(args.run_dir.resolve()):
        raise RuntimeError("candidate state must be under this private run directory")
    env = {**os.environ, "ORCA_DISPATCH_STATE_DIR": str(state)}
    cmd = [sys.executable, str(args.hook), "bind", "--runtime", args.runtime,
           "--orca-session-id", args.session, "--conversation-id", args.native,
           "--data", json.dumps({"role": args.role, "item_number": args.item}, separators=(",", ":"))]
    subprocess.run(cmd, env=env, check=True, timeout=5)
    registry(state, args.hook, args.runtime, args.session, args.native)


def unbind(args: argparse.Namespace) -> None:
    state = args.state_dir.resolve()
    if state == (Path.home() / ".local/state/orca-dispatch").resolve():
        raise RuntimeError("refusing to touch the default/global registry")
    env = {**os.environ, "ORCA_DISPATCH_STATE_DIR": str(state)}
    subprocess.run([sys.executable, str(args.hook), "unbind", "--runtime", args.runtime,
                    "--orca-session-id", args.session, "--conversation-id", args.native],
                   env=env, check=True, timeout=5)
    result = subprocess.run([sys.executable, str(args.hook), "status", "--runtime", args.runtime],
                            env=env, capture_output=True, text=True, check=True, timeout=5)
    bindings = json.loads(result.stdout).get("bindings", {})
    key = json.dumps([args.runtime, args.session, args.native], separators=(",", ":"))
    if key in bindings:
        raise RuntimeError("candidate binding cleanup readback failed")


def fingerprint(run_dir: Path, namespace: str, value: str) -> str:
    key = (run_dir / "fingerprint.key").read_bytes()
    return hmac.new(key, f"{namespace}\0{value}".encode(), hashlib.sha256).hexdigest()[:32]


def main() -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init-run"); init.add_argument("parent", type=Path)
    check = sub.add_parser("preflight"); check.add_argument("expected", type=Path); check.add_argument("observed", type=Path); check.add_argument("output", type=Path)
    b = sub.add_parser("bind")
    for name in ("run-id", "runtime", "session", "native", "role"):
        b.add_argument("--" + name, required=True)
    for name in ("run-dir", "preflight", "state-dir", "hook"):
        b.add_argument("--" + name, type=Path, required=True)
    b.add_argument("--item", type=int)
    clean = sub.add_parser("unbind")
    for name in ("runtime", "session", "native"):
        clean.add_argument("--" + name, required=True)
    clean.add_argument("--state-dir", type=Path, required=True); clean.add_argument("--hook", type=Path, required=True)
    a = p.parse_args()
    try:
        if a.action == "init-run":
            run_id, path = create_run(a.parent); print(json.dumps({"run_id": run_id, "path": str(path)})); return 0
        if a.action == "preflight": return 0 if preflight(a.expected, a.observed, a.output) else 2
        if a.action == "unbind": unbind(a); return 0
        bind(a); return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr); return 1


if __name__ == "__main__":
    raise SystemExit(main())
