# Runtime hook probe and opt-in adapter

## What is known and what is not

**Documented/API-surface finding:** Orca Plugin Host API 1.11 has eight hooks (`terminal.send`, `workspace.create.before/.after`, `agent.launch.before`, `agent.prompt.before`, `agent.tool.before/.after`, `editor.save.before`) and five events, including `agent.status.changed`. It does not expose `bot.*`, `item.*`, `chat.*`, or `orchestration.*` APIs/hooks. Its synchronous blocking applies to Claude Code on `agent.tool.before` for terminal agents; plugin hooks therefore are not a P0/P1 dependency and remain a possible Phase 3 route.

**Agent runtime layer:** this adapter accepts Antigravity's strict camelCase protojson event names `PreToolUse`, `PreInvocation`, and `Stop`. The shared guard logic is deliberately small so Codex, Claude, or Pi adapters can normalize their own event input before calling the same guard. The adapter is opt-in and fail-open for unregistered conversations.

**Verified in code/tests here:** JSON event fields, managed/unmanaged behavior, liveness recording when both `conversationId` and `hookEventName` are present, registry commands, and guard responses. **Requires live Orca-hosted Bot Chat probes:** which hooks.json path an Orca-hosted Antigravity Bot Chat loads; whether stdin `conversationId`/environment maps reliably to Orca `chat_id` and Item; whether an `in-progress` Item with no active Worker is checked back by the host. Do not enable role-based blocking until identity binding is confirmed.

## Isolated installation and liveness

1. Install only in the intended Antigravity runtime's hooks configuration (do not edit a live configuration as a probe):
   ```json
   {"hooks": {"PreToolUse": [{"matcher": "run_command|write_file|edit_file", "command": "python3 /path/to/orca_runtime_hook.py hook"}], "PreInvocation": [{"command": "python3 /path/to/orca_runtime_hook.py hook"}], "Stop": [{"command": "python3 /path/to/orca_runtime_hook.py hook"}]}}
   ```
2. Explicitly bind a verified Task-line conversation; default registry is adjacent `bindings.json`, override with `ORCA_DISPATCH_REGISTRY`:
   ```sh
   python3 orca_runtime_hook.py bind 'conversation-id' --data '{"role":"task-line","item_number":42,"bot_name":"WorkerBot","goal_summary":"Deliver the agreed change","pending_criteria":["tests pass"]}'
   ```
   Trust/enable the hook using the agent runtime's normal settings. Never bind Home Chat to the task-line role.
3. Trigger a harmless agent turn and check `hook-last-run.json` (path can be set with `ORCA_DISPATCH_LIVENESS`). It is written only for non-empty `conversationId` and `hookEventName`. If absent, identity is uncertain, or the backend changes, disable the adapter and use the Phase 1 Item/check-close protocol. Never infer liveness from configuration alone.

The `Stop` guard allows immediately if `continuationActive` is true and never blocks merely because work is unfinished. It may continue once for pending substantive Home sync or a claimed closure without a passing current-HEAD receipt. `PreInvocation` injects only at invocation number zero.

## Evidence input schema

For check-close, evidence JSON uses:

```json
{
  "criteria": [{"id":"tests","text":"Tests pass","verified":true}],
  "audit": {"verified_sha":"0123456789abcdef"},
  "deviations": [{"severity":"blocker","status":"waived_by_owner","waive_reason":"Owner accepted documented limitation"}]
}
```

Criteria may instead use `status: "verified"`; strings are treated as unverified. The Item may supply `item_number` (or `number`) and `criteria`; `--evidence-json` supplies the evidence object. Current SHA is explicit or resolved from `--repo-dir`; all missing/mismatched versions fail closed.
