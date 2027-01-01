#!/usr/bin/env python3
"""Private candidate verification and registry helpers for offline runs."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNTIMES = ("antigravity", "codex", "claude", "pi")
ROLES = ("home", "task-line", "worker")
STATE_NAME = "candidate-state"
HOOK_NAME = "orca_runtime_hook.py"
PREFLIGHT_NAME = "preflight.json"
CANDIDATE_FIELDS = {"git_sha", "pack_sha256", "version", "manifest_sha256", "scripts"}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        sha = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
        return sha.hexdigest()


def private_path(path: Path, file_type: int) -> None:
    info = path.lstat()
    if stat.S_IFMT(info.st_mode) != file_type or (file_type == stat.S_IFREG and info.st_nlink != 1):
        raise ValueError(f"expected private directory or regular unlinked file: {path}")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise ValueError(f"unsafe permissions or owner: {path}")


def run_directory(run_id: str, path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("run directory must not be a symlink")
    if path != path.resolve(strict=True) or path.name != run_id:
        raise ValueError("run-id/directory mismatch or noncanonical run path")
    try:
        private_path(path, stat.S_IFDIR)
    except ValueError as exc:
        raise ValueError("unsafe run directory permissions, owner, or type") from exc
    return path


def candidate_state(run_dir: Path) -> Path:
    state = run_dir / STATE_NAME
    private_path(state, stat.S_IFDIR)
    for path in state.iterdir():
        private_path(path, stat.S_IFREG)
    return state


def fingerprint_key(run_dir: Path) -> bytes:
    key = run_dir / "fingerprint.key"
    private_path(key, stat.S_IFREG)
    value = key.read_bytes()
    if len(value) < 32:
        raise ValueError("fingerprint key is too short")
    return value


def create_run(parent: Path) -> tuple[str, Path]:
    parent = parent.resolve()
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for _ in range(20):
        run_id = f"{stamp}-{secrets.token_hex(6)}"
        path = parent / run_id
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            continue
        (path / STATE_NAME).mkdir(mode=0o700)
        with os.fdopen(os.open(path / "fingerprint.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as key:
            key.write(secrets.token_bytes(32))
        return run_id, path
    raise RuntimeError("could not allocate unique run directory")


def candidate(payload: bytes) -> dict:
    def unique_keys(items: list[tuple[str, object]]) -> dict:
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("duplicate candidate field")
        return result

    value = json.loads(payload, object_pairs_hook=unique_keys)
    if not isinstance(value, dict) or value.keys() != CANDIDATE_FIELDS:
        raise ValueError("invalid candidate fields")

    def hex_digest(raw: object, length: int) -> bool:
        return isinstance(raw, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", raw) is not None

    scripts = value["scripts"]
    if (not hex_digest(value["git_sha"], 40)
            or not hex_digest(value["pack_sha256"], 64)
            or not hex_digest(value["manifest_sha256"], 64)
            or not isinstance(value["version"], str) or not value["version"].strip()
            or not isinstance(scripts, dict) or HOOK_NAME not in scripts
            or any(not re.fullmatch(r"[A-Za-z0-9_-]+\.(py|ts)", name)
                   or not hex_digest(sha, 64) for name, sha in scripts.items())):
        raise ValueError("invalid candidate revision, version, or digests")
    return value


def artifact(path: Path) -> Path:
    if path != path.resolve(strict=True) or not path.is_file():
        raise ValueError(f"expected canonical regular artifact: {path}")
    return path


def verification(args: argparse.Namespace, run_dir: Path) -> bytes:
    expected_raw = args.expected.read_bytes()
    expected_sha = hashlib.sha256(expected_raw).hexdigest()
    if expected_sha != args.expected_sha256:
        raise ValueError("expected candidate does not match the pinned SHA-256")
    expected = candidate(expected_raw)
    observed = candidate(args.observed.read_bytes())
    if expected != observed:
        raise ValueError("expected and observed candidate differ")

    hook = artifact(args.hook)
    if hook.name != HOOK_NAME:
        raise ValueError(f"expected hook named {HOOK_NAME}")
    measured = {
        "pack_sha256": digest(artifact(args.pack)),
        "manifest_sha256": digest(artifact(args.manifest)),
        "scripts": {name: digest(artifact(hook.parent / name)) for name in observed["scripts"]},
    }
    for field, value in measured.items():
        if value != observed[field]:
            raise ValueError(f"candidate artifact mismatch: {field}")
    record = {"run_id": args.run_id, "run_dir": str(run_dir), "expected_sha256": expected_sha,
              "candidate": observed, "hook": str(hook), "pack": str(args.pack), "manifest": str(args.manifest)}
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def preflight(args: argparse.Namespace) -> None:
    run_dir = run_directory(args.run_id, args.run_dir)
    fingerprint_key(run_dir)
    candidate_state(run_dir)
    record = verification(args, run_dir)
    fd = os.open(run_dir / PREFLIGHT_NAME, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(record)


def verified_state(args: argparse.Namespace) -> Path:
    run_dir = run_directory(args.run_id, args.run_dir)
    fingerprint_key(run_dir)
    record = run_dir / PREFLIGHT_NAME
    private_path(record, stat.S_IFREG)
    if record.read_bytes() != verification(args, run_dir):
        raise ValueError("preflight record does not match this run and verified candidate")
    return candidate_state(run_dir)


def invoke_hook(state: Path, hook: Path, action: str, *flags: str) -> dict:
    env = {**os.environ, "ORCA_DISPATCH_STATE_DIR": str(state)}
    result = subprocess.run([sys.executable, str(hook), action, *flags],
                            env=env, capture_output=True, text=True, check=True, timeout=5,
                            umask=0o077 if os.name == "posix" else -1)
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise RuntimeError("invalid candidate hook response")
    return payload


def bindings(state: Path, hook: Path, runtime: str) -> dict:
    result = invoke_hook(state, hook, "status", "--runtime", runtime).get("bindings")
    if not isinstance(result, dict):
        raise RuntimeError("invalid candidate binding readback")
    # The native status command treats corrupt input as empty. Check the actual file too.
    registry = state / "bindings.json"
    if registry.exists():
        private_path(registry, stat.S_IFREG)
        if json.loads(registry.read_bytes()) != result:
            raise RuntimeError("candidate binding readback differs from registry")
    for key, entry in result.items():
        if not isinstance(entry, dict) or entry.get("runtime") not in RUNTIMES:
            raise RuntimeError("invalid typed candidate registry entry")
        ids = [entry.get("runtime"), entry.get("orca_session_id"), entry.get("conversation_id")]
        if key != json.dumps(ids, separators=(",", ":")) or not all(isinstance(v, str) and v for v in ids):
            raise RuntimeError("candidate registry key does not match its exact identity")
    return result


def binding_scope(args: argparse.Namespace) -> tuple[Path, str, list[str]]:
    if args.runtime not in RUNTIMES:
        raise ValueError("invalid candidate runtime")
    session = args.session.strip().removeprefix("orca_session_id:")
    native = args.native.strip()
    if not session or not native or session != session.strip() or session.startswith("orca_session_id:"):
        raise ValueError("candidate binding requires both session IDs")
    state = verified_state(args)
    key = json.dumps([args.runtime, session, native], separators=(",", ":"))
    return state, key, ["--runtime", args.runtime, "--orca-session-id", session, "--conversation-id", native]


def bind(args: argparse.Namespace) -> None:
    state, key, flags = binding_scope(args)
    if args.role not in ROLES or (args.role != "home" and
                                  (type(args.item) is not int or args.item < 1)):
        raise ValueError("candidate binding requires a valid role and Item for task-line or worker")
    before = bindings(state, args.hook, args.runtime)
    if key in before:
        raise RuntimeError("exact candidate binding already exists")
    data = {"role": args.role, "item_number": args.item}
    if invoke_hook(state, args.hook, "bind", *flags, "--data", json.dumps(data)).get("updated") != 1:
        raise RuntimeError("candidate bind did not update exactly one entry")
    runtime, session, native = json.loads(key)
    after = bindings(state, args.hook, args.runtime)
    if after != {**before, key: {**data, "runtime": runtime, "orca_session_id": session,
                                 "conversation_id": native}}:
        raise RuntimeError("exact candidate binding readback mismatch")


def unbind(args: argparse.Namespace) -> None:
    state, key, flags = binding_scope(args)
    before = bindings(state, args.hook, args.runtime)
    runtime, session, native = json.loads(key)
    entry = before.get(key)
    if not isinstance(entry, dict) or (entry.get("runtime"), entry.get("orca_session_id"),
                                       entry.get("conversation_id")) != (runtime, session, native):
        raise RuntimeError("exact candidate binding not found")
    if invoke_hook(state, args.hook, "unbind", *flags).get("updated") != 1:
        raise RuntimeError("candidate cleanup did not remove exactly one entry")
    del before[key]
    if bindings(state, args.hook, args.runtime) != before:
        raise RuntimeError("exact candidate binding cleanup readback failed")


def fingerprint(run_dir: Path, namespace: str, value: str) -> str:
    key = fingerprint_key(run_directory(run_dir.name, run_dir))
    return hmac.new(key, f"{namespace}\0{value}".encode(), hashlib.sha256).hexdigest()[:32]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init-run").add_argument("parent", type=Path)
    for action in ("preflight", "bind", "unbind"):
        command = sub.add_parser(action)
        command.add_argument("--run-id", required=True)
        command.add_argument("--expected-sha256", required=True)
        for name in ("run-dir", "expected", "observed", "hook", "pack", "manifest"):
            command.add_argument("--" + name, type=Path, required=True)
        if action != "preflight":
            command.add_argument("--runtime", choices=RUNTIMES, required=True)
            command.add_argument("--session", required=True)
            command.add_argument("--native", required=True)
        if action == "bind":
            command.add_argument("--role", choices=ROLES, required=True)
            command.add_argument("--item", type=int)

    args = parser.parse_args()
    try:
        if args.action == "init-run":
            run_id, path = create_run(args.parent)
            print(json.dumps({"run_id": run_id, "path": str(path)}))
        elif args.action == "preflight":
            preflight(args)
        elif args.action == "bind":
            bind(args)
        else:
            unbind(args)
        return 0
    except (OSError, ValueError, RuntimeError, RecursionError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
