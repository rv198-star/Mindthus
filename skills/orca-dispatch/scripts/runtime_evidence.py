#!/usr/bin/env python3
"""Manage untrusted offline fixtures for Orca Dispatch replay."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import os
import secrets
import stat
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

RUNTIMES = ("antigravity", "codex", "claude", "pi")
ROLES = ("home", "task-line", "worker")
STATE_NAME = "candidate-state"
LOCK_NAME = "fixture.lock"
REGISTRY_NAME = "bindings.json"
FIXTURE_SCOPE = "untrusted_offline_fixture"
TRUST_ERROR = "independent host trust root unavailable; use only untrusted offline fixtures"


class MutationUncertain(RuntimeError):
    """The registry was replaced, but confirmation failed."""


def strict_json_loads(raw: bytes) -> object:
    def unique_keys(items: list[tuple[str, object]]) -> dict:
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(f"invalid JSON constant: {value}")

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("JSON number is outside the finite float range")
        return number

    return json.loads(raw, object_pairs_hook=unique_keys, parse_constant=reject_constant,
                      parse_float=finite_float)


def require_posix() -> None:
    if os.name != "posix" or not all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_DIRECTORY")):
        raise ValueError("offline fixtures require a local POSIX filesystem with flock and no-follow opens")


def private_stat(info: os.stat_result, file_type: int, name: str) -> None:
    if stat.S_IFMT(info.st_mode) != file_type or (file_type == stat.S_IFREG and info.st_nlink != 1):
        raise ValueError(f"unsafe fixture file type or link count: {name}")
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError(f"unsafe fixture permissions or owner: {name}")


@contextmanager
def private_fd(name, flags, file_type, *, dir_fd=None):
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=dir_fd)
    try:
        private_stat(os.fstat(fd), file_type, name)
        yield fd
    finally:
        os.close(fd)


def same_entry(name, fd, file_type, *, dir_fd=None) -> None:
    info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
    private_stat(info, file_type, name)
    if not os.path.samestat(info, os.fstat(fd)):
        raise ValueError(f"fixture path was replaced: {name}")


def check_run(path: Path, run_fd: int, state_fd: int, lock_fd: int) -> None:
    same_entry(path, run_fd, stat.S_IFDIR)
    same_entry(STATE_NAME, state_fd, stat.S_IFDIR, dir_fd=run_fd)
    same_entry(LOCK_NAME, lock_fd, stat.S_IFREG, dir_fd=run_fd)


@contextmanager
def locked_run(run_id: str, path: Path):
    require_posix()
    import fcntl

    if path.name != run_id or path != path.resolve(strict=True):
        raise ValueError("run-id/directory mismatch or noncanonical run path")
    with private_fd(path, os.O_RDONLY | os.O_DIRECTORY, stat.S_IFDIR) as run_fd:
        with private_fd(LOCK_NAME, os.O_RDWR, stat.S_IFREG, dir_fd=run_fd) as lock_fd:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            with private_fd(STATE_NAME, os.O_RDONLY | os.O_DIRECTORY, stat.S_IFDIR, dir_fd=run_fd) as state_fd:
                check_run(path, run_fd, state_fd, lock_fd)
                for name in os.listdir(state_fd):
                    private_stat(os.stat(name, dir_fd=state_fd, follow_symlinks=False), stat.S_IFREG, name)
                yield run_fd, state_fd, lock_fd


def create_run(parent: Path) -> tuple[str, Path]:
    require_posix()
    parent = parent.resolve()
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_stat(parent.stat(), stat.S_IFDIR, parent)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for _ in range(20):
        run_id = f"{stamp}-{secrets.token_hex(6)}"
        path = parent / run_id
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            continue
        (path / STATE_NAME).mkdir(mode=0o700)
        # Publish the lock last. Older preflight directories lack this fixture marker.
        for name, value in (("fingerprint.key", secrets.token_bytes(32)), (LOCK_NAME, b"")):
            with os.fdopen(os.open(path / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
                out.write(value)
        return run_id, path
    raise RuntimeError("could not allocate unique fixture run directory")


def read_private(name: str, dir_fd: int) -> tuple[bytes, os.stat_result]:
    with private_fd(name, os.O_RDONLY, stat.S_IFREG, dir_fd=dir_fd) as fd:
        with os.fdopen(os.dup(fd), "rb") as stream:
            return stream.read(), os.fstat(fd)


def file_version(info: os.stat_result | None) -> tuple | None:
    if info is None:
        return None
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def fingerprint_key(run_fd: int) -> bytes:
    value, _ = read_private("fingerprint.key", run_fd)
    if len(value) != 32:
        raise ValueError("invalid fixture fingerprint key length")
    return value


def fingerprint(key: bytes, namespace: str, value: str | None) -> str | None:
    if value is None:
        return None
    return hmac.new(key, f"{namespace}\0{value}".encode(), hashlib.sha256).hexdigest()[:32]


def binding_key(runtime: str, session: str, native: str) -> str:
    return json.dumps([runtime, session, native], separators=(",", ":"))


def registry_snapshot(state_fd: int) -> tuple[dict, os.stat_result | None]:
    try:
        raw, info = read_private(REGISTRY_NAME, state_fd)
    except FileNotFoundError:
        return {}, None
    value = strict_json_loads(raw)
    if not isinstance(value, dict):
        raise ValueError("fixture registry must be an object")
    for key, entry in value.items():
        if not isinstance(entry, dict):
            raise ValueError("invalid fixture registry entry")
        ids = [entry.get("runtime"), entry.get("orca_session_id"), entry.get("conversation_id")]
        if (not all(isinstance(v, str) and v and v == v.strip() for v in ids)
                or ids[0] not in RUNTIMES or key != binding_key(*ids)):
            raise ValueError("fixture registry key does not match its exact identity")
    return value, info


def write_registry(run_dir: Path, run_fd: int, state_fd: int, lock_fd: int,
                   before: os.stat_result | None, registry: dict) -> None:
    temp = f".bindings-{secrets.token_hex(8)}"
    payload = (json.dumps(registry, sort_keys=True) + "\n").encode()
    with private_fd(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IFREG, dir_fd=state_fd) as fd:
        try:
            with os.fdopen(os.dup(fd), "wb") as output:
                output.write(payload)
                output.flush()
                os.fsync(fd)
            check_run(run_dir, run_fd, state_fd, lock_fd)
            try:
                current = os.stat(REGISTRY_NAME, dir_fd=state_fd, follow_symlinks=False)
            except FileNotFoundError:
                current = None
            if file_version(current) != file_version(before):
                raise ValueError("fixture registry changed before replacement")
            os.replace(temp, REGISTRY_NAME, src_dir_fd=state_fd, dst_dir_fd=state_fd)
        except BaseException:
            try:
                os.unlink(temp, dir_fd=state_fd)
            except FileNotFoundError:
                pass
            raise
        try:
            check_run(run_dir, run_fd, state_fd, lock_fd)
            same_entry(REGISTRY_NAME, fd, stat.S_IFREG, dir_fd=state_fd)
            if read_private(REGISTRY_NAME, state_fd)[0] != payload:
                raise ValueError("fixture registry readback differs")
        except (OSError, ValueError) as exc:
            raise MutationUncertain("fixture registry may have changed; inspect it before retrying") from exc


def mutate_fixture(args: argparse.Namespace) -> None:
    session = args.session.strip().removeprefix("orca_session_id:")
    native = args.native.strip()
    if not session or not native or session != session.strip() or session.startswith("orca_session_id:"):
        raise ValueError("fixture binding requires both synthetic session IDs")
    with locked_run(args.run_id, args.run_dir) as (run_fd, state_fd, lock_fd):
        registry, before = registry_snapshot(state_fd)
        key = binding_key(args.runtime, session, native)
        if args.action == "fixture-bind":
            if args.role != "home" and (args.item is None or args.item < 1):
                raise ValueError("fixture task-line and worker bindings require a positive Item")
            if key in registry:
                raise ValueError("exact fixture binding already exists")
            for entry in registry.values():
                if entry.get("retired") is not True and (
                    entry["orca_session_id"] == session or (
                        entry.get("role") == args.role == "task-line" and entry.get("item_number") == args.item
                    )
                ):
                    raise ValueError("fixture binding would replace an active identity")
            registry[key] = {"runtime": args.runtime, "orca_session_id": session,
                             "conversation_id": native, "role": args.role, "item_number": args.item}
        else:
            if key not in registry:
                raise ValueError("exact fixture binding not found")
            del registry[key]
        write_registry(args.run_dir, run_fd, state_fd, lock_fd, before, registry)


def main() -> int:
    # Reject legacy commands before accepting any caller-supplied trust inputs.
    if sys.argv[1:2] in (["preflight"], ["bind"], ["unbind"]):
        print(TRUST_ERROR, file=sys.stderr)
        return 1
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init-run").add_argument("parent", type=Path)
    for action in ("fixture-bind", "fixture-unbind"):
        command = sub.add_parser(action)
        command.add_argument("--run-id", required=True)
        command.add_argument("--run-dir", type=Path, required=True)
        command.add_argument("--runtime", choices=RUNTIMES, required=True)
        command.add_argument("--session", required=True)
        command.add_argument("--native", required=True)
        if action == "fixture-bind":
            command.add_argument("--role", choices=ROLES, required=True)
            command.add_argument("--item", type=int)

    args = parser.parse_args()
    try:
        if args.action == "init-run":
            run_id, path = create_run(args.parent)
            print(json.dumps({"run_id": run_id, "path": str(path), "scope": FIXTURE_SCOPE}))
        else:
            mutate_fixture(args)
        return 0
    except MutationUncertain as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except (OSError, ValueError, RuntimeError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
