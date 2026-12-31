# Runtime hook probe and opt-in adapter

## What is known and what is not

**Documented/API-surface finding:** Orca Plugin Host API 1.11 has eight hooks (`terminal.send`, `workspace.create.before/.after`, `agent.launch.before`, `agent.prompt.before`, `agent.tool.before/.after`, `editor.save.before`) and five events, including `agent.status.changed`. It does not expose `bot.*`, `item.*`, `chat.*`, or `orchestration.*` APIs/hooks. Its synchronous blocking applies to Claude Code on `agent.tool.before` for terminal agents; plugin hooks therefore are not a P0/P1 dependency and remain a possible Phase 3 route.

**Agent runtime layer:** this adapter accepts Antigravity's strict camelCase protojson event names `PreToolUse`, `PreInvocation`, and `Stop`. The shared guard logic is deliberately small so Codex, Claude, or Pi adapters can normalize their own event input before calling the same guard. The adapter is opt-in and fail-open for unregistered conversations.

**Verified in code/tests here:** synthetic parser and hook tests, registry commands, and guard responses. **Coordinator-verified live probes on Orca 1.4.328:** isolated workspace `<workspace>/.agents/hooks.json` loaded and fired `SessionStart`, `PreInvocation`, `PreToolUse`, and `Stop`; invocation-0 injection and tool denial worked; Stop continued once at `continuationActive: false` and allowed at true. Hook subprocess had `ORCA_AGENT_SESSION_ID`, `ANTIGRAVITY_CONVERSATION_ID`, and stdin `conversationId`; the latter two matched, the first was distinct and equaled the Orca Bot Chat `chat.id` / Item `owner_chat_id`. Adapter binding checks the primary Orca session ID, then stdin conversation ID, then the Antigravity environment fallback. Orca CLI documentation specifies `waiting` without wake-up as a three-day checkback and no documented checkback for orphaned `in-progress` Items.

**Still unverified:** multi-day wall-clock soak of an orphaned `in-progress` Item and mutation/testing of a production Home Chat hook configuration. The live hook probe used an isolated structured workspace; no production config was modified.

## Isolated installation and liveness

1. Runtime state defaults to `~/.local/state/orca-dispatch/`; override it with non-empty `ORCA_DISPATCH_STATE_DIR` or `XDG_STATE_HOME` (which appends `orca-dispatch`). Mutable `bindings.json` and `hook-last-run.json` are created only when writing and never live in the repository or installed plugin tree. Add this to the intended workspace's `.agents/hooks.json` (do not edit a live user config to probe):
   ```json
   {"hooks":{"SessionStart":[{"command":"python3 /path/to/orca_runtime_hook.py hook"}],"PreToolUse":[{"matcher":"run_command|write_file|edit_file","command":"python3 /path/to/orca_runtime_hook.py hook"}],"PreInvocation":[{"command":"python3 /path/to/orca_runtime_hook.py hook"}],"Stop":[{"command":"python3 /path/to/orca_runtime_hook.py hook"}]}}
   ```
2. Trust/enable hooks using normal Antigravity settings; explicitly bind only a verified task line. The operator CLI keys are flags:
   ```sh
   python3 orca_runtime_hook.py bind --orca-session-id '<orca-chat-id>' --conversation-id '<conversation-id>' --data '{"role":"task-line","item_number":42,"bot_name":"WorkerBot","goal_summary":"Deliver the agreed change","pending_criteria":["tests pass"]}'
   ```
   `--orca-session-id` is the primary key; conversation ID is fallback. Never bind Home Chat as `task-line`.
3. Trigger a harmless turn and check `python3 orca_runtime_hook.py liveness --max-age-seconds 300`. It validates a fresh timestamp, a real identity, and an allowlisted camelCase `hookEventName`. If absent/stale, identity is uncertain, or backend changes, disable hooks and return to Phase 1 protocol. Configuration presence alone is not liveness.

The `Stop` guard allows immediately for truthy `continuationActive` and never blocks merely because work is unfinished. It may continue for pending substantive Home sync or closure claim lacking a matching receipt. `PreInvocation` injects only when `invocationNum == 0`.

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
