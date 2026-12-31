import { execFile } from "node:child_process";
import { realpathSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const events = [
  "session_start",
  "before_agent_start",
  "tool_call",
  "tool_result",
  "agent_before_settle",
  "session_shutdown",
];

function callHook(script, event) {
  return new Promise((resolve) => {
    const worker = execFile("python3", [script, "hook", "--runtime", "pi"], { timeout: 5000 }, (error, stdout) => {
      if (error) return resolve({});
      try {
        resolve(JSON.parse(stdout));
      } catch {
        resolve({});
      }
    });
    worker.stdin?.on("error", () => {});
    worker.stdin?.end(JSON.stringify(event));
  });
}

export default function (pi) {
  const script = join(dirname(realpathSync(fileURLToPath(import.meta.url))), "orca_runtime_hook.py");

  for (const name of events) {
    pi.on(name, async (event, ctx) => {
      const result = await callHook(script, {
        hook_event_name: name,
        session_id: ctx.sessionManager.getSessionId(),
        cwd: ctx.cwd,
        tool_name: event.toolName,
        tool_input: event.input,
        stop_hook_active: event.continue === true,
      });
      if (name === "tool_call" && result.decision === "deny") {
        return { block: true, reason: result.reason };
      }
      if (name === "before_agent_start" && result.context) {
        return { systemPrompt: `${event.systemPrompt}\n\n${result.context}` };
      }
      if (name === "agent_before_settle" && result.decision === "continue") {
        return {
          entries: [
            ...event.entries,
            { type: "custom_message", customType: "orca-dispatch", content: result.reason, display: false },
          ],
          continue: true,
        };
      }
    });
  }
}
