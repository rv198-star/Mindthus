#!/usr/bin/env python3
"""Cross-chat delivery inbox for Codex Dispatch.

Stores delivery events under <git-common-dir>/dispatch-local/<task>/inbox/.
Operations:

- ``bind``: register the round's return obligation (task / round / worker /
  recipient). Recorded once at dispatch time; the Stop hook uses it — not
  reply text — to decide who owes what.
- ``discharge``: close an obligation once the delivery (or a blocker) for
  that round has been registered.
- ``put``: register a delivery event once, naming its ``recipient`` session.
  Re-putting the same event is a no-op (``duplicate`` / ``already_processed``).
- ``list``: show pending events (default) or all events.
- ``confirm``: record the sender-side receipt check — whether the
  recipient's turn actually started and did not fail. ``isError:false``
  from the send tool only means the message left.
- ``defer`` / ``resume``: A parks an event it is deliberately not handling
  yet (for example while waiting on the user) so it does not re-trigger
  the Stop hook every turn.
- ``done``: mark one pending event as processed, exactly once. Only the
  event's named recipient may do this unless ``--force`` is given;
  a refusal exits non-zero. A ``done`` also auto-discharges the open
  obligation whose round, recipient and expected kind match the event
  (exact sender match first, else a sole open candidate), so the common
  path needs no separate ``discharge``.
- ``takeover`` / ``release``: mark or clear a session the user has taken
  over; the Stop hook and heartbeat stand down for it until released.

An event's stable identity is task / round / sender / event / revision
(the attempt marker from the first brief).

``goal`` is the optional session-scope anchor:
``set`` / ``show`` / ``rest`` (one-line reason and wake condition
required) / ``resume`` /
``complete`` store the session's core goal under
``dispatch-local/goals/<session>.json``. When ``done`` empties the
session's pending inbox and an active goal exists, the result carries a
``goal_reminder`` so the session keeps steering by its goal instead of
idling on an empty inbox. Goals are session-scoped and independent from
task-level obligations.

The inbox lives under the repository's *common* git dir so all worktrees
share it, and it never enters the index. Because several sessions can
share one repo, every event names its ``recipient`` session id: only
that session is reminded of pending work and only it may ``done`` the
event. For non-git contexts pass ``--base-dir``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

EVENT_KINDS = {"milestone", "blocker", "delivery", "review"}
CONFIRM_OUTCOMES = {"received", "unexecuted", "unknown"}
SCHEMA_VERSION = "codex.dispatch_inbox.v0.2"
UNSAFE_KEY_RE = re.compile(r"[/\\\x00-\x1f\x7f]+")
MAX_KEY_LENGTH = 180
OBLIGATIONS_FILENAME = "obligations.json"


class InboxError(Exception):
    pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_key_part(value, field):
    if not isinstance(value, str) or not value.strip():
        raise InboxError(f"{field} must be a non-empty string")
    text_value = value.strip()
    if len(text_value) > 200:
        raise InboxError(f"{field} must be 200 characters or fewer")
    return text_value


def _git_common_dir(cwd: Path) -> Path | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    text_value = result.stdout.strip()
    if not text_value:
        return None
    path = Path(text_value)
    if not path.is_absolute():
        path = (cwd / path).resolve()
    return path if path.is_dir() else None


def dispatch_root(task: str | None, *, base_dir: str | None, cwd: Path) -> Path:
    if base_dir:
        root = Path(base_dir).resolve()
    else:
        git_dir = _git_common_dir(cwd)
        if git_dir is None:
            raise InboxError(
                "not inside a git work tree; pass --base-dir to place the inbox"
            )
        root = git_dir
    root = root / "dispatch-local"
    if task is None:
        return root
    task = _safe_key_part(task, "task")
    if "/" in task or task.startswith("."):
        raise InboxError("task must be a simple name without '/' or a leading '.'")
    return root / task


def inbox_root(task: str, *, base_dir: str | None, cwd: Path) -> Path:
    return dispatch_root(task, base_dir=base_dir, cwd=cwd) / "inbox"


def event_key(task: str, round_id: str, sender: str, kind: str, revision: str) -> str:
    parts = [
        _safe_key_part(task, "task"),
        _safe_key_part(round_id, "round"),
        _safe_key_part(sender, "sender"),
        _safe_key_part(kind, "event"),
        _safe_key_part(revision, "revision"),
    ]
    canonical = "__".join(parts)
    sanitized = UNSAFE_KEY_RE.sub("-", canonical).strip("-")
    if len(sanitized) <= MAX_KEY_LENGTH:
        return sanitized
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f"{sanitized[:MAX_KEY_LENGTH - 17]}-{digest}"


def _write_json(path: Path, payload: dict, *, exclusive: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".event-", suffix=".tmp", dir=str(path.parent)
    )
    tmp = Path(temporary)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        if exclusive:
            os.link(tmp, path)
            tmp.unlink()
        else:
            os.replace(tmp, path)
    except FileExistsError:
        if tmp.exists():
            tmp.unlink()
        raise
    finally:
        if tmp.exists():
            tmp.unlink()


def _event_paths(root: Path, key: str):
    return (
        root / "pending" / f"{key}.json",
        root / "processed" / f"{key}.json",
    )


def _read_event(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InboxError(f"inbox event file is unreadable: {path.name}") from exc
    if not isinstance(value, dict):
        raise InboxError(f"inbox event file is not an object: {path.name}")
    return value


# --- obligations -----------------------------------------------------------

def _obligations_path(dispatch_dir: Path) -> Path:
    return dispatch_dir / OBLIGATIONS_FILENAME


def _read_obligations(dispatch_dir: Path) -> dict:
    path = _obligations_path(dispatch_dir)
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InboxError("obligations file is unreadable") from exc
    if not isinstance(value, dict):
        raise InboxError("obligations file is not an object")
    return value


def _obligation_key(task: str, round_id: str, worker: str, recipient: str) -> str:
    return event_key(task, round_id, worker, "obligation", recipient)


def bind_obligation(dispatch_dir: Path, *, task, round_id, worker, recipient,
                    expected_kinds=None) -> dict:
    """Record the round's return obligation once at dispatch time."""
    obligations = _read_obligations(dispatch_dir)
    key = _obligation_key(task, round_id, worker, recipient)
    if key in obligations and obligations[key].get("status") == "open":
        return {"status": "duplicate", "key": key}
    record = {
        "key": key,
        "task": task,
        "round": round_id,
        "worker": worker,
        "recipient": recipient,
        "expected_kinds": expected_kinds or ["delivery", "review", "blocker"],
        "status": "open",
        "bound_at": _now_iso(),
        "discharged_at": None,
    }
    obligations[key] = record
    _write_json(_obligations_path(dispatch_dir), obligations, exclusive=False)
    return {"status": "bound", "key": key, "obligation": record}


def discharge_obligation(dispatch_dir: Path, *, key: str, evidence: str) -> dict:
    obligations = _read_obligations(dispatch_dir)
    record = obligations.get(key)
    if record is None:
        return {"status": "not_found", "key": key}
    if record.get("status") == "discharged":
        return {"status": "duplicate", "key": key}
    record["status"] = "discharged"
    record["discharged_at"] = _now_iso()
    record["discharge_evidence"] = evidence
    _write_json(_obligations_path(dispatch_dir), obligations, exclusive=False)
    return {"status": "discharged", "key": key}


def _auto_discharge_for_event(dispatch_dir: Path, event: dict) -> list:
    """Discharge open obligations this event satisfies.

    An event satisfies an obligation when round and recipient match and
    the event kind is in the obligation's expected_kinds. Prefer exact
    worker == sender matches; when none match (the sender registered an
    alias, not a session id) discharge the obligation only if exactly
    one open candidate remains — multiple open candidates stay open so
    a round handed to a different worker is never silently cleared.
    """
    obligations = _read_obligations(dispatch_dir)
    candidates = []
    for key, record in obligations.items():
        if not isinstance(record, dict):
            continue
        if record.get("status") != "open":
            continue
        if record.get("round") != event.get("round"):
            continue
        if record.get("recipient") != event.get("recipient"):
            continue
        kinds = record.get("expected_kinds") or []
        if event.get("event") not in kinds:
            continue
        candidates.append((key, record))
    if not candidates:
        return []

    exact = [k for k, r in candidates if r.get("worker") == event.get("sender")]
    if exact:
        chosen = exact
    elif len(candidates) == 1:
        chosen = [candidates[0][0]]
    else:
        return []

    discharged = []
    evidence = f"auto-discharged by done of event {event.get('key')}"
    for key in chosen:
        record = obligations[key]
        record["status"] = "discharged"
        record["discharged_at"] = _now_iso()
        record["discharge_evidence"] = evidence
        discharged.append(key)
    _write_json(_obligations_path(dispatch_dir), obligations, exclusive=False)
    return discharged


def list_obligations(dispatch_dir: Path, *, only_open: bool) -> list[dict]:
    obligations = _read_obligations(dispatch_dir)
    records = list(obligations.values())
    if only_open:
        records = [r for r in records if r.get("status") == "open"]
    records.sort(key=lambda r: r.get("bound_at", ""))
    return records


# --- events ----------------------------------------------------------------

def put_event(root: Path, *, key: str, fields: dict) -> dict:
    pending, processed = _event_paths(root, key)
    if processed.exists():
        return {"status": "already_processed", "key": key, "path": str(processed)}
    if pending.exists():
        existing = _read_event(pending)
        return {
            "status": "duplicate",
            "key": key,
            "path": str(pending),
            "registered_at": existing.get("registered_at"),
        }
    event = {
        "schema_version": SCHEMA_VERSION,
        "key": key,
        "registered_at": _now_iso(),
        "confirmation": None,
        "deferred": False,
        "deferred_reason": None,
        "processed_at": None,
        "processor": None,
        **fields,
    }
    try:
        _write_json(pending, event, exclusive=True)
    except FileExistsError:
        return {"status": "duplicate", "key": key, "path": str(pending)}
    return {"status": "registered", "key": key, "path": str(pending)}


def list_events(root: Path, *, include_processed: bool) -> list[dict]:
    events = []
    for state, subdir in (("pending", "pending"), ("processed", "processed")):
        directory = root / subdir
        if not directory.is_dir():
            continue
        if state == "processed" and not include_processed:
            continue
        for path in sorted(directory.glob("*.json")):
            event = _read_event(path)
            event["_state"] = state
            events.append(event)
    events.sort(key=lambda e: e.get("registered_at", ""))
    return events


def _load_event_for_update(root: Path, key: str):
    pending, processed = _event_paths(root, key)
    if pending.exists():
        return pending, "pending"
    if processed.exists():
        return processed, "processed"
    return None, None


def done_event(root: Path, *, key: str, processor: str, force: bool,
               dispatch_dir: Path | None = None) -> dict:
    pending, processed = _event_paths(root, key)
    if processed.exists():
        event = _read_event(processed)
        return {
            "status": "already_processed",
            "key": key,
            "processed_at": event.get("processed_at"),
        }
    if not pending.exists():
        return {"status": "not_found", "key": key}
    event = _read_event(pending)
    recipient = event.get("recipient")
    if recipient and processor != recipient and not force:
        return {
            "status": "forbidden",
            "key": key,
            "reason": f"only recipient '{recipient}' may dispose this event "
                      f"(pass --force to override)",
        }
    event["processed_at"] = _now_iso()
    event["processor"] = processor
    _write_json(processed, event, exclusive=False)
    try:
        pending.unlink()
    except OSError:
        pass
    if dispatch_dir is None and root.name == "inbox":
        dispatch_dir = root.parent
    discharged = []
    if dispatch_dir is not None:
        discharged = _auto_discharge_for_event(dispatch_dir, event)
    return {
        "status": "processed",
        "key": key,
        "processed_at": event["processed_at"],
        "discharged_obligations": discharged,
        "goal_reminder": _goal_echo(dispatch_dir.parent, processor=processor)
        if dispatch_dir is not None
        else None,
    }


def defer_event(root: Path, *, key: str, deferred: bool, reason: str, actor: str) -> dict:
    path, state = _load_event_for_update(root, key)
    if path is None:
        return {"status": "not_found", "key": key}
    event = _read_event(path)
    event["deferred"] = deferred
    event["deferred_reason"] = reason if deferred else None
    event["deferred_by"] = actor if deferred else None
    _write_json(path, event, exclusive=False)
    return {"status": "deferred" if deferred else "resumed", "key": key}


def confirm_event(root: Path, *, key: str, outcome: str, evidence: str, checker: str) -> dict:
    """Attach the sender-side receipt check to an event."""
    if outcome not in CONFIRM_OUTCOMES:
        raise InboxError(
            "confirmation outcome must be one of " + ", ".join(sorted(CONFIRM_OUTCOMES))
        )
    path, _state = _load_event_for_update(root, key)
    if path is None:
        return {"status": "not_found", "key": key}
    event = _read_event(path)
    if event.get("confirmation") and event["confirmation"].get("outcome") == outcome:
        return {"status": "duplicate_confirmation", "key": key, "outcome": outcome}
    event["confirmation"] = {
        "outcome": outcome,
        "checked_at": _now_iso(),
        "checker": checker,
        "evidence": evidence,
    }
    _write_json(path, event, exclusive=False)
    return {"status": "confirmed", "key": key, "outcome": outcome}


# --- CLI -------------------------------------------------------------------

def _add_common(parser: argparse.ArgumentParser, *, task_required: bool = True) -> None:
    parser.add_argument(
        "--task",
        required=task_required,
        default=None if not task_required else argparse.SUPPRESS,
        help="dispatch task name"
        + ("" if task_required else " (omit to scan every task in dispatch-local/)"),
    )
    parser.add_argument(
        "--base-dir",
        default=None,
        help="override the root that holds dispatch-local/ (default: git common dir)",
    )
    parser.add_argument(
        "--cwd",
        default=None,
        help="directory used to resolve the git common dir (default: pwd)",
    )


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Register and dispose cross-chat delivery events once each.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    bind = sub.add_parser(
        "bind",
        help="record the round's return obligation at dispatch time",
    )
    _add_common(bind)
    bind.add_argument("--round", dest="round_id", required=True)
    bind.add_argument("--worker", required=True, help="worker session id")
    bind.add_argument("--recipient", required=True, help="collecting session id")
    bind.add_argument(
        "--kinds",
        default="delivery,review,blocker",
        help="comma-separated event kinds that discharge this obligation",
    )

    discharge = sub.add_parser(
        "discharge",
        help="close an obligation after its delivery or blocker registered",
    )
    _add_common(discharge)
    discharge.add_argument("--key", required=True)
    discharge.add_argument("--evidence", default="")

    obligations = sub.add_parser(
        "obligations",
        help="list open (or all) return obligations for a task",
    )
    _add_common(obligations, task_required=False)
    obligations.add_argument("--all", action="store_true")
    obligations.add_argument("--json", action="store_true", dest="as_json")

    put = sub.add_parser("put", help="register one delivery event (idempotent)")
    _add_common(put)
    put.add_argument("--round", dest="round_id", required=True)
    put.add_argument(
        "--sender",
        default=None,
        help="sending chat name or thread ref (default: CODEX_SESSION_ID or 'local')",
    )
    put.add_argument(
        "--event",
        dest="kind",
        required=True,
        choices=sorted(EVENT_KINDS),
        help="event kind: milestone, blocker, delivery or review",
    )
    put.add_argument("--revision", required=True, help="fixed revision being reported")
    put.add_argument(
        "--recipient",
        required=True,
        help="session id that owns (and may dispose) this event",
    )
    put.add_argument("--summary", default="", help="what the sender asks the reader to do")
    put.add_argument(
        "--payload-file",
        default=None,
        help="optional JSON file merged into the event as 'payload'",
    )

    listing = sub.add_parser("list", help="list pending events (or all with --all)")
    _add_common(listing, task_required=False)
    listing.add_argument("--all", action="store_true", help="include processed events")
    listing.add_argument("--json", action="store_true", dest="as_json")

    done = sub.add_parser("done", help="mark one pending event as processed, once")
    _add_common(done)
    done.add_argument("--key", required=True, help="event key from put/list")
    done.add_argument(
        "--processor",
        default=None,
        help="session id doing the processing (default: CODEX_SESSION_ID or 'local')",
    )
    done.add_argument(
        "--force",
        action="store_true",
        help="override the recipient-only disposal check",
    )

    defer = sub.add_parser(
        "defer",
        help="park an event so the Stop hook stops reminding about it",
    )
    _add_common(defer)
    defer.add_argument("--key", required=True)
    defer.add_argument("--reason", default="")

    resume = sub.add_parser("resume", help="un-park a deferred event")
    _add_common(resume)
    resume.add_argument("--key", required=True)

    takeover = sub.add_parser(
        "takeover",
        help="mark a session as taken over by the user (hook/heartbeat stand down)",
    )
    takeover.add_argument("--task", required=False, default="-",
                          help="any task name; the marker is repo-wide")
    takeover.add_argument(
        "--base-dir", default=None,
        help="override the root that holds dispatch-local/ (default: git common dir)",
    )
    takeover.add_argument("--cwd", default=None)
    takeover.add_argument("--session", required=True, help="session id being taken over")
    takeover.add_argument("--note", default="")

    release = sub.add_parser(
        "release",
        help="clear a session's takeover marker so checks resume",
    )
    release.add_argument("--task", required=False, default="-",
                         help="any task name; the marker is repo-wide")
    release.add_argument("--base-dir", default=None)
    release.add_argument("--cwd", default=None)
    release.add_argument("--session", required=True)

    confirm = sub.add_parser(
        "confirm",
        help="record the sender-side receipt check on an event",
    )
    _add_common(confirm)
    confirm.add_argument("--key", required=True)
    confirm.add_argument(
        "--outcome", required=True, choices=sorted(CONFIRM_OUTCOMES),
        help="received | unexecuted | unknown",
    )
    confirm.add_argument(
        "--evidence", default="",
        help="what was checked, e.g. wait_threads snapshot or read_thread result",
    )

    goal = sub.add_parser(
        "goal",
        help="anchor this session's core goal (set/show/rest/resume/complete)",
    )
    goal_actions = goal.add_subparsers(dest="goal_action", required=True)
    for action, helptext in (
        ("set", "register or replace the session's core goal"),
        ("show", "show the session's recorded goal"),
        ("rest", "park the goal with a one-line reason + wake condition"),
        ("resume", "re-activate a resting goal"),
        ("complete", "mark the goal reached; it exits"),
    ):
        action_parser = goal_actions.add_parser(action, help=helptext)
        action_parser.add_argument(
            "--base-dir", default=None,
            help="override the root that holds dispatch-local/ (default: git common dir)",
        )
        action_parser.add_argument("--cwd", default=None)
        action_parser.add_argument(
            "--session", default=None,
            help="session id the goal belongs to (default: CODEX_SESSION_ID or 'local')",
        )
        action_parser.add_argument("--json", action="store_true", dest="as_json")
        if action == "set":
            action_parser.add_argument("--text", required=True,
                                       help="one-line core goal text")
            action_parser.add_argument(
                "--role", default=None,
                help="session seat: owner/worker/coordinator/freeform "
                     "(owner/worker get their canonical duty line)",
            )
            action_parser.add_argument(
                "--duty", default=None,
                help="one-line duty text (required for a duty line on "
                     "coordinator/freeform roles)",
            )
        if action == "rest":
            action_parser.add_argument("--reason", required=True,
                                       help="one-line reason for parking the goal")
            action_parser.add_argument(
                "--wake", required=True,
                help="one-line resume condition (prefer event-driven, "
                     "e.g. new feedback arriving; avoid time-driven "
                     "conditions that invite polling)",
            )

    return parser.parse_args(argv)


TAKEOVER_FILENAME = "takeover.json"


def _takeover_path(dispatch_dir: Path) -> Path:
    # Repo-wide marker: lives at dispatch-local/takeover.json, one level
    # above per-task dirs.
    return dispatch_dir.parent / TAKEOVER_FILENAME


def _read_takeover(dispatch_dir: Path) -> dict:
    path = _takeover_path(dispatch_dir)
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def takeover_session(dispatch_dir: Path, *, session: str, note: str) -> dict:
    state = _read_takeover(dispatch_dir)
    state[session] = {"since": _now_iso(), "note": note}
    _write_json(_takeover_path(dispatch_dir), state, exclusive=False)
    return {"status": "taken_over", "session": session}


def release_session(dispatch_dir: Path, *, session: str) -> dict:
    state = _read_takeover(dispatch_dir)
    if session not in state:
        return {"status": "not_taken_over", "session": session}
    state.pop(session)
    _write_json(_takeover_path(dispatch_dir), state, exclusive=False)
    return {"status": "released", "session": session}


# --- session goals (optional anchor, independent from obligations) ---------

GOALS_DIRNAME = "goals"
GOAL_STATUSES = {"active", "resting", "completed"}

# Canonical one-line duties, condensed from
# references/batch-handoff.md "Session roles and default boundaries".
# coordinator/freeform have no canonical line — the user supplies --duty.
ROLE_DUTIES = {
    "owner": (
        "守目标与规范、拆解派发、验收裁定；"
        "不亲手写实现代码、不跑长测试链、不主动轮询等反馈"
        "（含 wait_threads 盯线、sleep 巡查、定时自查）"
        "——没有待办时结束回合就是正确的等待方式"
    ),
    "leader": (
        "守目标与规范、拆解派发、验收裁定；"
        "不亲手写实现代码、不跑长测试链、不主动轮询等反馈"
        "（含 wait_threads 盯线、sleep 巡查、定时自查）"
        "——没有待办时结束回合就是正确的等待方式"
    ),
    "worker": (
        "边界内执行/审计、自测、回发后交还回合；"
        "不私自转包、不绕开约定收件人、不擅自改目标契约、"
        "不主动轮询等反馈——没有待办时结束回合就是正确的等待方式"
    ),
}


def _goal_path(dispatch_local: Path, session: str) -> Path:
    """Per-session goal file: dispatch-local/goals/<session>.json.

    The filename uses the same sanitization as event keys so a session
    id cannot escape the goals directory.
    """
    session = _safe_key_part(session, "session")
    filename = UNSAFE_KEY_RE.sub("-", session).strip("-")
    if not filename:
        raise InboxError("session must produce a non-empty filename")
    if len(filename) > MAX_KEY_LENGTH:
        digest = hashlib.sha256(session.encode("utf-8")).hexdigest()[:16]
        filename = f"{filename[:MAX_KEY_LENGTH - 17]}-{digest}"
    return dispatch_local / GOALS_DIRNAME / f"{filename}.json"


def _read_goal(dispatch_local: Path, session: str) -> dict | None:
    path = _goal_path(dispatch_local, session)
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InboxError(f"goal file is unreadable: {path.name}") from exc
    if not isinstance(value, dict):
        raise InboxError(f"goal file is not an object: {path.name}")
    return value


def _goal_record(dispatch_local: Path, session: str) -> dict:
    return _read_goal(dispatch_local, session) or {
        "session": session,
        "status": None,
        "text": None,
        "role": None,
        "duty": None,
        "rest_reason": None,
        "wake": None,
        "set_at": None,
        "updated_at": None,
    }


def goal_set(dispatch_local: Path, *, session: str, text_value: str,
             role: str | None = None, duty: str | None = None) -> dict:
    """Register or replace the session's core goal and mark it active.

    ``role`` names the session's seat (owner/worker/coordinator/freeform);
    canonical duties for owner/leader/worker come from ROLE_DUTIES,
    other roles keep a user-supplied ``duty`` line or none — never
    fabricate one. Omitting role/duty preserves whatever was recorded.
    """
    text_value = _safe_key_part(text_value, "goal text")
    if len(text_value) > 500:
        raise InboxError("goal text must be 500 characters or fewer")
    record = _goal_record(dispatch_local, session)
    if not record.get("set_at"):
        record["set_at"] = _now_iso()
    if role is not None:
        role = role.strip().lower()
        record["role"] = role or None
        record["duty"] = ROLE_DUTIES.get(role) if role else None
    if duty is not None:
        duty = _safe_key_part(duty, "duty")
        if len(duty) > 200:
            raise InboxError("duty must be 200 characters or fewer")
        record["duty"] = duty
    record.update(
        {
            "text": text_value,
            "status": "active",
            "rest_reason": None,
            "wake": None,
            "updated_at": _now_iso(),
        }
    )
    _write_json(_goal_path(dispatch_local, session), record, exclusive=False)
    return {"status": "active", "session": session, "goal": record}


def _goal_transition(dispatch_local: Path, *, session: str, action: str,
                     reason: str | None = None,
                     wake: str | None = None) -> dict:
    """rest -> resting (reason and wake condition required), resume ->
    active, complete -> completed. A completed goal never reactivates
    implicitly; use set."""
    record = _read_goal(dispatch_local, session)
    if record is None:
        return {"status": "no_goal", "session": session}
    current = record.get("status")
    if action == "rest":
        reason = (reason or "").strip()
        if not reason:
            raise InboxError("goal rest requires --reason (one line)")
        wake = (wake or "").strip()
        if not wake:
            raise InboxError(
                "goal rest requires --wake (one line: what resumes the "
                "goal, e.g. new feedback arriving)"
            )
        if current == "completed":
            raise InboxError("a completed goal cannot rest; use goal set")
        if current == "resting":
            record["rest_reason"] = reason
            record["wake"] = wake
            record["updated_at"] = _now_iso()
            _write_json(_goal_path(dispatch_local, session), record,
                        exclusive=False)
            return {"status": "duplicate", "session": session, "goal": record}
        record["status"] = "resting"
        record["rest_reason"] = reason
        record["wake"] = wake
    elif action == "resume":
        if current == "completed":
            raise InboxError("a completed goal cannot resume; use goal set")
        if current == "active":
            return {"status": "duplicate", "session": session, "goal": record}
        record["status"] = "active"
        record["rest_reason"] = None
    elif action == "complete":
        if current == "completed":
            return {"status": "duplicate", "session": session, "goal": record}
        record["status"] = "completed"
        record["rest_reason"] = None
    record["updated_at"] = _now_iso()
    _write_json(_goal_path(dispatch_local, session), record, exclusive=False)
    return {"status": record["status"], "session": session, "goal": record}


def _pending_events_for_session(dispatch_local: Path, session: str) -> int:
    """Count pending events addressed to ``session`` across every task.

    Used for the done-echo gate: the echo fires only when the processed
    event was the session's last pending one. Deferred events still count
    — a parked event means the inbox is not literally empty.
    """
    count = 0
    for task_dir in _iter_task_dispatch_dirs(dispatch_local):
        pending_dir = task_dir / "inbox" / "pending"
        if not pending_dir.is_dir():
            continue
        for path in pending_dir.glob("*.json"):
            try:
                event = _read_event(path)
            except InboxError:
                continue
            if event.get("recipient") == session:
                count += 1
    return count


def _goal_echo(dispatch_local: Path, *, processor: str) -> str | None:
    """The done-echo: after the session's last pending event is disposed,
    remind it that an active core goal is still open."""
    if _pending_events_for_session(dispatch_local, processor) > 0:
        return None
    try:
        record = _read_goal(dispatch_local, processor)
    except InboxError:
        return None
    if not record or record.get("status") != "active":
        return None
    text_value = record.get("text") or ""
    return (
        "收件箱已清空。核心目标「" + text_value + "」未完成——"
        "有后续工作就继续推进；当前没有待办时结束回合就是正确的等待方式，"
        "新反馈到达会自动开启新回合，不需要自己轮询。"
        "`goal rest --reason --wake <恢复条件>` 只登记状态与恢复条件，"
        "不影响被唤醒。"
        + _goal_duty_suffix(record)
    )


def _goal_duty_suffix(record: dict) -> str:
    """Second echo line with the registered duty — absent unless the
    session recorded a role/duty; never fabricated."""
    duty = record.get("duty")
    if not isinstance(duty, str) or not duty.strip():
        return ""
    return "\n职责：" + duty.strip()


def _resolve_dispatch_dir(args) -> Path:
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    return dispatch_root(args.task, base_dir=args.base_dir, cwd=cwd)


def _iter_task_dispatch_dirs(dispatch_local: Path):
    """Yield per-task dispatch dirs under dispatch-local/, skipping
    internal dirs like .tmp and the session goals/ store."""
    if not dispatch_local.is_dir():
        return
    for child in sorted(dispatch_local.iterdir()):
        if (child.is_dir() and child.name != ".tmp"
                and child.name != GOALS_DIRNAME
                and not child.name.startswith(".")):
            yield child


def _emit(result, code: int = 0) -> int:
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return code


def _session_id() -> str:
    return os.environ.get("CODEX_SESSION_ID") or "local"


def _dispatch_local_root(args) -> Path:
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    return dispatch_root(None, base_dir=args.base_dir, cwd=cwd)


def _goal_main(args) -> int:
    dispatch_local = _dispatch_local_root(args)
    session = args.session or _session_id()
    action = args.goal_action
    if action == "set":
        result = goal_set(dispatch_local, session=session,
                          text_value=args.text,
                          role=args.role, duty=args.duty)
    elif action == "show":
        record = _read_goal(dispatch_local, session)
        result = (
            {"status": "ok", "session": session, "goal": record}
            if record is not None
            else {"status": "no_goal", "session": session}
        )
    else:
        result = _goal_transition(
            dispatch_local,
            session=session,
            action=action,
            reason=getattr(args, "reason", None),
            wake=getattr(args, "wake", None),
        )
    if args.as_json:
        return _emit(result)
    goal = result.get("goal")
    if result["status"] == "no_goal":
        print(f"(no goal) {session}")
        return 0
    if action == "set":
        print(f"[active] {session}: {goal.get('text')}")
    elif action == "show":
        line = f"[{goal.get('status')}] {session}: {goal.get('text')}"
        if goal.get("role"):
            line += f" (role: {goal['role']})"
        if goal.get("status") == "resting":
            line += f" — resting: {goal.get('rest_reason')}"
            if goal.get("wake"):
                line += f" (wake: {goal['wake']})"
        if goal.get("duty"):
            line += f"\n职责：{goal['duty']}"
        print(line)
    else:
        line = f"[{result['status']}] {session}"
        if goal and goal.get("status") == "resting":
            line += f" — {goal.get('rest_reason')}"
            if goal.get("wake"):
                line += f" (wake: {goal['wake']})"
        print(line)
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        if args.command == "goal":
            return _goal_main(args)
        dispatch_dir = _resolve_dispatch_dir(args)
        root = dispatch_dir / "inbox"
        if args.command == "bind":
            kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]
            return _emit(
                bind_obligation(
                    dispatch_dir,
                    task=args.task,
                    round_id=args.round_id,
                    worker=args.worker,
                    recipient=args.recipient,
                    expected_kinds=kinds,
                )
            )
        if args.command == "discharge":
            return _emit(
                discharge_obligation(
                    dispatch_dir, key=args.key, evidence=args.evidence
                )
            )
        if args.command == "obligations":
            if args.task is None:
                records = []
                for task_dir in _iter_task_dispatch_dirs(dispatch_dir):
                    for record in list_obligations(task_dir, only_open=not args.all):
                        record = dict(record)
                        record["task"] = record.get("task") or task_dir.name
                        records.append(record)
            else:
                records = list_obligations(dispatch_dir, only_open=not args.all)
            if args.as_json:
                return _emit({"task": args.task, "obligations": records})
            for record in records:
                print(
                    f"[{record['status']}] "
                    + (f"{record['task']}: " if args.task is None else "")
                    + f"{record['key']} "
                    f"worker={record['worker']} -> {record['recipient']} "
                    f"expects {','.join(record.get('expected_kinds', []))}"
                )
            if not records:
                print(f"(none) {dispatch_dir}")
            return 0
        if args.command == "put":
            sender = args.sender or _session_id()
            key = event_key(
                args.task, args.round_id, sender, args.kind, args.revision
            )
            fields = {
                "task": args.task,
                "round": args.round_id,
                "sender": sender,
                "event": args.kind,
                "revision": args.revision,
                "recipient": args.recipient,
                "summary": args.summary,
            }
            if args.payload_file:
                try:
                    payload = json.loads(Path(args.payload_file).read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    raise InboxError(f"--payload-file is not readable JSON: {exc}")
                fields["payload"] = payload
            return _emit(put_event(root, key=key, fields=fields))
        if args.command == "list":
            if args.task is None:
                events = []
                for task_dir in _iter_task_dispatch_dirs(dispatch_dir):
                    for event in list_events(task_dir / "inbox", include_processed=args.all):
                        event = dict(event)
                        event["task"] = event.get("task") or task_dir.name
                        events.append(event)
                events.sort(key=lambda e: e.get("registered_at", ""))
            else:
                events = list_events(root, include_processed=args.all)
            if args.as_json:
                return _emit({"task": args.task, "inbox": str(root), "events": events})
            for event in events:
                marker = ""
                if event.get("deferred"):
                    marker = " DEFERRED"
                line = (
                    f"[{event['_state']}{marker}] "
                    + (f"{event['task']}: " if args.task is None else "")
                    + f"{event.get('key')} "
                    f"{event.get('event')}@{event.get('revision')} "
                    f"from {event.get('sender')} -> {event.get('recipient', '?')}"
                )
                if event.get("summary"):
                    line += f" — {event['summary']}"
                print(line)
            if not events:
                print(f"(empty) {root}")
            return 0
        if args.command == "done":
            processor = args.processor or _session_id()
            result = done_event(
                root,
                key=args.key,
                processor=processor,
                force=args.force,
                dispatch_dir=dispatch_dir,
            )
            code = 0
            if result.get("status") in {"forbidden", "not_found"}:
                code = 3
            return _emit(result, code)
        if args.command == "defer":
            return _emit(
                defer_event(
                    root, key=args.key, deferred=True,
                    reason=args.reason, actor=_session_id(),
                )
            )
        if args.command == "resume":
            return _emit(
                defer_event(root, key=args.key, deferred=False, reason="",
                            actor=_session_id())
            )
        if args.command == "confirm":
            return _emit(
                confirm_event(
                    root,
                    key=args.key,
                    outcome=args.outcome,
                    evidence=args.evidence,
                    checker=_session_id(),
                )
            )
        if args.command == "takeover":
            return _emit(
                takeover_session(
                    dispatch_dir, session=args.session, note=args.note
                )
            )
        if args.command == "release":
            return _emit(
                release_session(dispatch_dir, session=args.session)
            )
    except InboxError as exc:
        print(f"dispatch_inbox: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
