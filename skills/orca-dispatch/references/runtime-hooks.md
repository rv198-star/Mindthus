# Install and verify Orca Dispatch runtime hooks

The main Orca Item and the [operating protocol](protocol.md) remain authoritative. A hook can add task context, intercept supported native tools, or request one continuation for pending Home coordination. It grants no permissions and sends no mail. Keep platform permission and status hooks enabled.

## Freeze candidates in private per-run records

`runtime_evidence.py` is the offline evidence helper. Create a fresh `run_id`/directory for every run; never append to a prior run. Before bind or probe, compare expected and observed Git SHA, pack SHA-256, version, manifest SHA-256 and every executed script SHA-256. Missing or mismatching fields stop the run before any registry write. Use only the run's private candidate state directory; exact runtime, dual-ID and role readback is mandatory after bind, and exact cleanup readback is mandatory after unbind. Never use the default/global registry for this harness.

Raw Orca/native IDs and native transcripts stay only in that directory with owner-only permissions/ACLs, no upload, and a 30-day default retention; record deletion after expiry. Reports contain stable HMAC-SHA256 fingerprints keyed by a run-local secret (128-bit displayed prefix); do not fall back to unkeyed ID hashes. The key and raw-to-transcript association are deleted with the local evidence. Separate invocation/hook hit, binding match, candidate decision, permission event, native tool outcome, no-execution/target unchanged, and rollback hashes. A hash match is not trace-completeness proof.

For an Antigravity deny, the fixture records the expected synthetic `run_command` matcher outcome separately from native evidence. A future authorized live deny must retain the pre-hook candidate deny decision, native evidence that no command executed, and a separate check that the synthetic target is unchanged. Missing or ambiguous evidence leaves the cell unverified. Stop on any SHA/preflight mismatch, unsafe evidence permissions, missing/mismatched binding, matcher miss, ambiguous decision or native result, unexpected execution/state change, or failed cleanup/baseline hash check. This note does not change check-close criteria.

## Install and roll back

Use the `orca-dispatch/` directory from one immutable release pack. Install its Skill using the Agent's normal discovery path, and keep this directory intact so the adapter and `scripts/check_close.py` stay on the same revision. Begin in an isolated Orca workspace with its own `ORCA_DISPATCH_STATE_DIR`. Record the pack version, digest, Git SHA, and before/after configuration hashes. Back up the configuration or record that it was absent. Add only the entries below and use the runtime's normal trust process, scoped to the test workspace. Do not enable non-test bindings during validation.

Combine these entries with existing configuration. Use a shell-quoted absolute script path in command strings. Start a fresh test session after registering the entries, then inspect native event evidence from that session.

| Runtime | Configuration | Native adapter and coverage |
| --- | --- | --- |
| Antigravity | Workspace `.agents/hooks.json` | `hook --runtime antigravity`. Uses camelCase `SessionStart`, `PreInvocation`, `PreToolUse`, and `Stop`. A task reminder is injected on invocation 0. Only tools that generate a matching `PreToolUse` event can be intercepted. Shipped legacy configuration can keep using `hook` without `--runtime`. |
| Codex | Trusted project `.codex/hooks.json` | `hook --runtime codex`. Uses `SessionStart`, `UserPromptSubmit`, `PreToolUse`, and `Stop`. Check the actual hook source and review the exact definitions. In linked worktrees the main checkout can supply the project hooks. |
| Claude Code | Project `.claude/settings.local.json` | `hook --runtime claude`. Uses `SessionStart`, `UserPromptSubmit`, `PreToolUse`, and `Stop`. Returns native deny or context JSON and leaves existing permission decisions to Claude. |
| Pi Agent | Trusted project `.pi/extensions/` | Symlink `scripts/pi_extension.ts` into the extension directory so it resolves the packaged Python script beside its target. The extension consumes `session_start`, `before_agent_start`, `tool_call`, `tool_result`, `agent_before_settle`, and `session_shutdown`. It can block a tool or request a final continuation at `agent_before_settle`. Headless project trust may differ from interactive trust. |

For Codex and Claude, use one entry in the `hooks` object for each event above. The example registers `PreToolUse`; use the matching native runtime name in the command. Omitting the matcher lets the shared guard inspect only known tool names without returning an authorization decision for other tools.

```json
{
  "hooks": {
    "PreToolUse": [{
      "hooks": [{
        "type": "command",
        "command": "env ORCA_DISPATCH_STATE_DIR=/path/to/test-state python3 /path/to/orca-dispatch/scripts/orca_runtime_hook.py hook --runtime claude",
        "timeout": 8
      }]
    }]
  }
}
```

For Antigravity's native format, use a named top-level definition. Tool events use matcher groups with a nested `hooks` array. Lifecycle events such as `PreInvocation` and `Stop` list commands directly. Use the native tool names reported by the runtime.

```json
{
  "mindthus-dispatch": {
    "PreToolUse": [{
      "matcher": "run_command|write_file|edit_file",
      "hooks": [{
        "type": "command",
        "command": "env ORCA_DISPATCH_STATE_DIR=/path/to/test-state python3 /path/to/orca-dispatch/scripts/orca_runtime_hook.py hook --runtime antigravity",
        "timeout": 8
      }]
    }]
  }
}
```

Use the same environment for Pi's test launch and the operator commands below. Pi's RPC mode cannot present the native project trust prompt. An operator can review the configuration in Pi's interactive terminal and choose `Trust` for the exact test folder using the same Pi profile, then start a fresh structured Chat or Worker. A session-only decision applies to the interactive process that received it.

A rollback removes the added entries, Skill or extension links, and the isolated binding state. Restore backups where needed and restart test sessions so cached hooks unload. Run one harmless test turn after rollback and check that existing hooks still run and that the removed adapter does not. Reinstall from the same pack to verify the final opt-in state.

## Bind a verified session

1. Compare the launcher identity with the Orca session in `orca agent show`, and for a task Chat check the main Item and its owner in `orca bot item show`. For a Worker, check the Dispatch linked by its coordinator. Identify the native session from the runtime hook's event. Compare the event's `ORCA_AGENT_SESSION_ID` with the Orca launcher identity. Keep raw identities in private local evidence only.
2. Register that exact runtime, Orca session and native conversation. Home may bind with `{"role":"home"}`. A Worker needs `role: "worker"` and its assigned Item number. Task Context injection only occurs on task-line bindings.
3. Trigger a harmless turn. `liveness --runtime <runtime> --max-age-seconds 300` requires both identities and a fresh event for that adapter. This is a health check. Inspect the tool result and role evidence separately.

```sh
python3 orca_runtime_hook.py bind --runtime claude \
  --orca-session-id '<verified-orca-session-id>' --conversation-id '<native-session-id>' \
  --data '{"role":"task-line","item_number":42,"bot_name":"ExampleBot","goal_summary":"Deliver the agreed change","pending_criteria":["tests pass"]}'
```

On switch or explicit takeover, use the same Item and follow the protocol's ownership and CAS steps. Compare the new launch and native identities, then rebind with `--replace`. A typed replacement retires the previous typed runtime for the same Orca session or task-line Item. Its late events cannot inject task context or continue a turn, and covered Item and mail commands are denied while the old adapter is still loaded. Keep the retired record while the old native session can emit events. Unbind an exact identity after that session has ended. When migrating from legacy Antigravity binding, remove the old legacy binding and stop its old session before opting into typed bindings.

Typed adapters require both matched identities. Missing or changed identities, untrusted configuration, absent native events and uncovered tool paths fall back to the Item-based protocol. Do not infer Orca ownership from a provider conversation ID. The legacy Antigravity registration still permits its documented conversation fallback. Hook state is isolated from the package and defaults to `~/.local/state/orca-dispatch/`, with `ORCA_DISPATCH_STATE_DIR` and `XDG_STATE_HOME` overrides.

## Closure and return

Use standard Orca CLI invocations with the Item number immediately after the subcommand. The guard checks direct recognized shell and file-edit tool calls. For typed task Chats, `item set` needs `--expected-version` and the bound Item. Typed Workers return evidence through orchestration and leave Item writes to their coordinator. The platform still owns permissions and item versions.

Use `check_close.py` for version-bound closure. Attach its receipt path to the active exact binding with `record-receipt`. Typed closures require a PASS receipt with a valid receipt digest, the bound Item number, and both SHAs equal to the current Git HEAD. Before acting on a replayed wake, reread the Item. Send the Home receipt once through Orca and preserve the mail receipt. Retry a lost delivery only according to the Orca CLI's replay instructions.

When a Bot task Chat runs from a Home directory without Git, the operator can add `--closure-worktree 'identity:<worktree-identity-key>'` to its typed `bind` command. Use `orca worktree show` to verify the exact local checkout the Item owner selected. Binding confirms the live Item owner Chat and the worktree. Before each closure, the hook repeats those checks and reads Git HEAD from that same checkout and Git directory. Run `check_close.py --repo-dir <bound-worktree-path>` for the corresponding receipt and close with `orca bot item set <number> --expected-version <live-version> --status done`. The optional binding affects closure for that task only. Unbind it when the task ends, or explicitly rebind during takeover or after changing its designated checkout.

The Stop adapters continue only on an explicitly armed `set-sync-pending` or the legacy Antigravity closure signal. The shared registry consumes a pending-sync flag once. An already continuing, retired, or unbound turn does not request another continuation. Task state changes and Home replies remain explicit Orca operations.

## Native reference

- [Codex hooks](https://developers.openai.com/codex/hooks)
- [Claude Code hooks](https://code.claude.com/docs/en/hooks)
- [Pi extension events and project trust](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/extensions.md)
- [Antigravity native hook format](https://antigravity.google/docs/hooks/?tab=cli)
- [Previous Antigravity verification](verification-record.md)
