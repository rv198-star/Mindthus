# Orca Dispatch operating protocol

## Main Item and task-line lifecycle

Create a Task-line only for a multi-day or multi-round engineering goal. Home Chat creates a fresh chat and its main Item after checking `bot item list`, `bot work list`, and `worktree ps`; record North Star, acceptance checklist, hard boundaries, `owner_chat_id`, and `repo+env` lease in that Item. The main Item is the only state authority. Task-line wake-up starts by rereading it, including after compaction.

Use `planned` in Home Chat for strong dependencies, mutex resources, or work that cannot start. Do not keep a second queue in an active Task-line. Absorb scope that genuinely advances the same goal. When an urgent conflict takes priority, record a safe stop point and resume condition before switching. Reject foreign large goals sent to a Task-line; a direct user interjection gets a first-line stance and a proposal to bounce to Home Chat/new line or explicitly pause-and-switch.

Keep `repo + env` to one active writer; global active lines have a soft cap of 2–3. These are process gates, not platform locks. If occupancy cannot be verified, do not start another writer. Task-line writes only its bound Item, with `--expected-version` on every set; non-owner chats treat other lines' Workers as read-only. Home Chat alone edits shared `MEMORY.md`, `SOUL.md`, and global `planned` queue, except an explicit owner-triggered capture rule.

## Dispatch and acceptance

The first brief has exactly these decision fields: Role (Worker or read-only Reviewer); Autonomy (`strict` or default `bounded`, plus a Deviation List); one return trigger (fixed revision, real blocker, or agreed checkpoint); acceptance evidence format. Workers return the revision and deviations, then stop. They do not spawn write SubWorkers. A temporary read-only scout is stateless, gets no write authority, and its findings must be checked and owned by the Worker.

Keep implementation, independent audit, repair, and re-audit bound to actual revisions. Acceptance JSON schema for `scripts/check_close.py`:

```json
{
  "criteria": [{"text":"Target behavior works","verified":true,"evidence":"Test command and result"}],
  "audit": {"verified_sha":"0123456789abcdef0123456789abcdef01234567"},
  "deviations": [{"severity":"blocker","status":"waived_by_owner","waive_reason":"Owner accepted the documented limitation"}]
}
```

Criteria must be non-empty; every criterion needs `verified: true` and a non-empty string or non-empty string-list `evidence`. Alternatively, checklist rows in the Item description are parsed as `- [x]` / `- [ ]`, but still need evidence in structured evidence to pass. SHA values are canonical full 40-hex commit IDs, and exact equality binds the audit to the current revision. `closed` blockers are cleared; `open` blockers fail; `waived_by_owner` requires a rationale. Malformed/unknown blocker status fails closed. The receipt is deterministic and suitable for an Item comment. A later commit invalidates the receipt.

## Ending, interjection, and synchronization

Ending a turn does not end the goal. Check the Item, dispatch the next authorized step or set `waiting` with its explicit wake source, and end the turn; do not poll. On human interjection, start with `继续 / 重排 / 停止 / 确认`, resolve the side task, and return to the main goal. Confirm only for hard boundaries, cost, irreversible external actions, or high-stakes ambiguity. Stand down during human worktree/chat takeover.

For local details that do not alter goal, scope, resources, or dependencies, add a quiet Item comment. For a substantive change, confirm the boundary with the user, debounce to one structured summary, and send to `bot:<name>` without `--item` (that option routes back to the Item owner). Home updates global context and sends one short deterministic reply: conflict-free acknowledgement or conflict/`needs-you`. The Task-line stops on conflict-free acknowledgement. The latest explicit user direction in the Task-line outranks stale Home context; Home cannot unilaterally overturn it.

## Promotion and handover edges

A small task promoted beyond two repair rounds or across multiple days moves to a fresh Task-line and Item. A brain-swap needs explicit user/Home confirmation and one `owner_chat_id` CAS update with `--expected-version`; after it, old chat stops writing, worktrees remain isolated, and closing the old chat is recommended. Out-of-band user changes make actual git HEAD and live runtime the truth: re-anchor without overwriting those changes or deadlocking.

No standalone `mission-state.json`, generic scope-change ledger, or 48/72-hour zombie automation is part of this protocol. Runtime hooks are an opt-in convenience, not a requirement; when absent, stale, or backend-switched, continue with these Item-based gates.
