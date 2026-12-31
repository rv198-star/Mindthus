---
name: orca-dispatch
description: Keep sustained engineering work across Orca Bot chats on one goal and one authoritative Item, with worker handoffs, version-bound closure checks, and optional opt-in runtime hooks.
---

## Core Claim

Three orthogonal tiers keep one sustained engineering goal anchored to one authoritative Orca Item; workers return fixed revisions and closure is version-bound. Use only for multi-day or multi-round engineering tracks; one-off questions and lightweight work stay in an ordinary chat.

## Mainline

Use the following normal path. Home Chat owns the human interface, global priority and `planned` queue, pre-dispatch lease checks, and event-driven cross-line supervision. Never poll or babysit active lines. A Task-line Chat (`--chat new`) owns exactly one active core goal and one main Orca Item; it fans work horizontally to sibling Workers in separate child worktrees and accepts against fixed revisions. A Worker (`worker-start`) handles one Task/Round and returns a fixed revision plus deviations. No write SubWorkers; temporary read-only scouts are allowed only when the Worker verifies and owns findings. Cross-domain delegation goes to a peer bot using `handoff`.

The main Item is the only authority. Anchor North Star, acceptance checklist, hard boundaries, `owner_chat_id`, and `repo+env` lease there. On every worker/human wake-up, reread the main Item first. Do not create a parallel mission state machine, scope ledger, or zombie-line timer.

Before dispatch, inspect `bot item list`, `bot work list`, and `worktree ps`. Only one active writer per `repo + env`; global active-line soft cap is 2–3. If occupancy is unclear, fail closed. First Worker brief states Role (Worker or read-only Reviewer), Autonomy (`strict` or default `bounded`, with Deviation List), one return trigger, and acceptance evidence format. Treat each Worker return as a fixed revision; repair invalidates prior PASS evidence.

Before closing or requesting final acceptance, run `scripts/check_close.py` with structured evidence. Gates: evidence for every required criterion; `current_sha == verified_sha`; no open blocker deviation. Owner waiver needs a recorded reason. A turn ending is not goal completion: check the Item, dispatch the next step or set `waiting` with explicit wake source, then end cleanly; never self-poll.

On human interjection, begin with `继续 / 重排 / 停止 / 确认`, handle the side request, then return to the main Item. Ask only for hard-boundary, cost, irreversible external action, or high-stakes ambiguity. During human takeover of a worktree/chat, stand down.

## Guardrails

Independent large goals start in Home Chat via `--chat new` and `item add --chat <new>`. Strong dependencies or mutex work go into Home Chat's `planned` queue, never an active Task-line queue. In-goal additions are absorbed into the current Item. For urgent conflict, record safe stop and resume condition before switching. Reject foreign large work at Task-line intake; for direct user requests, propose Home Chat/new-line or explicit pause-and-switch.

Local details that do not change scope, resources, or dependencies get a quiet Item comment. For substantive changes, confirm boundary with the user, send one debounced summary using `orchestration send --to bot:<name>` **without `--item`**, and wait for one deterministic Home reply: `已同步，无跨线冲突` or a conflict notice routed to `needs-you`. Stop after conflict-free acknowledgement. Latest explicit user instruction in Task-line outranks stale Home context; Home cannot overrule it.

These are process gates, not platform locks. Only Home edits shared `MEMORY.md`, `SOUL.md`, or the global `planned` queue except explicit owner-triggered capture. Task-line edits only its Item, always with `--expected-version`; other chats treat another line's Workers as read-only.

## Boundaries

- Small work taking over two repair rounds or spanning days: promote to a new Task-line and Item.
- Brain-swap takeover: require explicit user/Home confirmation and CAS-update `owner_chat_id` with `--expected-version`; old chat stops writing, isolated worktrees remain, and `bot chats close` is recommended.
- Out-of-band user mutation: actual git HEAD and live runtime are truth. Re-anchor without overwriting user edits or deadlocking.

For the operating contract, including fixed-revision Worker briefs, Item ownership, synchronization, takeover, and closure evidence, see [protocol](references/protocol.md). The sanitized pilot and isolated live-hook evidence are recorded in [pilot record](references/pilot-record.md). See [runtime hooks](references/runtime-hooks.md) for opt-in P1 adapter and remaining live-host boundaries; hooks are optional and P0 works without them.
