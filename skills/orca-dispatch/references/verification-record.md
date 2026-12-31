# Sanitized Orca Dispatch verification record

This record preserves the evidence shape while omitting host names, account identifiers, paths, chat IDs, and Item numbers.

## Multi-chat closure pilot

- Home Chat sent one substantive Task-line scope update without an Item-routing flag.
- Home returned the deterministic short acknowledgement `已同步，无跨线冲突` once. The Task-line stopped after that reply; no acknowledgement ping-pong followed.
- A Task-line dispatched an Implementation Worker for revision v1. The worker returned a fixed SHA.
- An independent read-only Audit R1 returned **FAIL** and identified: empty acceptance criteria passing, short-SHA acceptance, absent primary Orca session identity binding, heuristic rather than parsed command guards, and missing dedicated hook coverage.
- Repair R2 produced a new SHA; the v1 audit evidence no longer matched and could not pass closure.
- Independent re-audit R2 bound its PASS to the R2 full SHA. `check-close` then emitted a versioned receipt for the same Item and revision.

The R1 findings were treated as release blockers, not hidden as non-blocking deviations; this repair round adds fail-closed gates and regression tests. The record is a sanitized report of the pilot evidence, not a claim that a production rollout is complete.

## Audit R2 catches and R3 repair

Audit R2 identified that mutable hook registry state defaulted into the skill's scripts directory and that the release-packer's existing `pilot` path filter excluded this evidence document. R3 moves mutable bindings and liveness records to a user state directory, renames this document to avoid the established packaging filter, and adds tests for state-path overrides and all release layouts. No private identifiers or environment-specific paths are recorded here.

## Live Antigravity probes (Orca 1.4.328)

An isolated Orca-launched structured Antigravity workspace loaded `<workspace>/.agents/hooks.json`. `SessionStart`, `PreInvocation`, `PreToolUse`, and `Stop` fired. Returning the documented camelCase `injectSteps` at invocation 0 injected the system message; `PreToolUse` deny blocked a `run_command`; `Stop` continue prompted once when `continuationActive` was false, and the next stop had it true and ended cleanly on `{}`.

The hook process inherited `ORCA_AGENT_SESSION_ID` and `ANTIGRAVITY_CONVERSATION_ID`, and stdin contained `conversationId`. `ANTIGRAVITY_CONVERSATION_ID` equaled stdin `conversationId`; `ORCA_AGENT_SESSION_ID` was a distinct UUID and equaled the Orca Bot Chat `chat.id` / Item owner chat ID. Thus the adapter checks `ORCA_AGENT_SESSION_ID` first, with `conversationId` and `ANTIGRAVITY_CONVERSATION_ID` as fallback identities.

Orca 1.4.328 CLI documentation describes `waiting` without a wake-up as receiving a three-day checkback and documents no automatic checkback for `in-progress`; it warns against leaving an in-progress Item without a running Worker.

## Probe boundaries

Not verified: a multi-day wall-clock soak of an orphaned `in-progress` Item, or modifying a production Home Chat hook configuration. The live hook probe used an isolated structured workspace; no live user configuration was changed. See [runtime hooks](runtime-hooks.md) for installation and degradation guidance.
