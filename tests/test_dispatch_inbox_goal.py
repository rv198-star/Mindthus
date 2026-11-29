from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

try:  # unittest discover loads tests/ as top-level modules
    from tests.test_dispatch_inbox import put, run_inbox
except ImportError:  # python3 -m unittest tests.test_dispatch_inbox_goal
    from test_dispatch_inbox import put, run_inbox


class DispatchInboxGoalTest(unittest.TestCase):
    """The optional goal anchor: lifecycle, done-echo, and role duty lines.

    Replay of the 2026-11-26 Quanthus Owner drift (rollout turns 98-100):
    the session admitted the goal was not reached (turn 98), processed the
    delivery and ended its turn on an empty inbox (turn 99), and the
    user had to push it back to work (turn 100). With a registered active
    goal, that same turn-99 done now echoes the unfinished goal.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _goal(self, action, session="session-A", env=None, **kw):
        args = ["goal", action, "--base-dir", str(self.base),
                "--session", session, "--json"]
        for name, flag in (("text", "--text"), ("reason", "--reason"),
                           ("role", "--role"), ("duty", "--duty"),
                           ("wake", "--wake")):
            if kw.get(name) is not None:
                args += [flag, kw[name]]
        return run_inbox(self.base, *args, env=env)

    def _goal_record(self, session="session-A"):
        result = self._goal("show", session=session)
        return json.loads(result.stdout).get("goal")

    def _put_pending(self, recipient="session-A", kind="delivery",
                     revision="v1", task="t1", **kw):
        return put(self.base, task=task, recipient=recipient, kind=kind,
                   revision=revision, **kw)

    def _done(self, key, processor="session-A", task="t1"):
        return run_inbox(
            self.base, "done", "--task", task, "--base-dir", str(self.base),
            "--key", key, "--processor", processor,
        )

    # --- lifecycle ---------------------------------------------------------

    def test_goal_lifecycle_set_show_rest_resume_complete(self):
        self.assertEqual(
            json.loads(self._goal("show").stdout)["status"], "no_goal")
        set_result = self._goal("set", text="迭代优化舆情 DAG 体系")
        self.assertEqual(set_result.returncode, 0, set_result.stderr)
        self.assertEqual(json.loads(set_result.stdout)["status"], "active")
        record = self._goal_record()
        self.assertEqual(record["text"], "迭代优化舆情 DAG 体系")
        self.assertEqual(record["status"], "active")
        # rest requires a reason; without one argparse rejects (exit 2).
        no_reason = run_inbox(
            self.base, "goal", "rest", "--base-dir", str(self.base),
            "--session", "session-A",
        )
        self.assertEqual(no_reason.returncode, 2)
        # rest also requires a wake condition since r2.
        no_wake = run_inbox(
            self.base, "goal", "rest", "--base-dir", str(self.base),
            "--session", "session-A", "--reason", "等用户拍板",
        )
        self.assertEqual(no_wake.returncode, 2)
        rested = self._goal("rest", reason="等用户拍板",
                            wake="新反馈到达")
        self.assertEqual(json.loads(rested.stdout)["status"], "resting")
        self.assertEqual(self._goal_record()["rest_reason"], "等用户拍板")
        self.assertEqual(self._goal_record()["wake"], "新反馈到达")
        resumed = self._goal("resume")
        self.assertEqual(json.loads(resumed.stdout)["status"], "active")
        self.assertIsNone(self._goal_record()["rest_reason"])
        completed = self._goal("complete")
        self.assertEqual(json.loads(completed.stdout)["status"], "completed")
        # Transitions off completed are rejected.
        self.assertEqual(
            self._goal("rest", reason="x", wake="y").returncode, 2)
        self.assertEqual(self._goal("resume").returncode, 2)
        self.assertEqual(
            json.loads(self._goal("complete").stdout)["status"], "duplicate")
        # set re-activates a completed goal.
        again = self._goal("set", text="新目标")
        self.assertEqual(json.loads(again.stdout)["status"], "active")
        self.assertEqual(self._goal_record()["text"], "新目标")

    def test_goal_rest_and_resume_on_missing_goal(self):
        for action in ("rest", "resume", "complete"):
            result = self._goal(
                action,
                reason="x" if action == "rest" else None,
                wake="y" if action == "rest" else None,
            )
            self.assertEqual(
                json.loads(result.stdout)["status"], "no_goal", action)

    def test_goal_defaults_to_codex_session_id(self):
        env = {"CODEX_SESSION_ID": "session-env"}
        result = run_inbox(
            self.base, "goal", "set", "--base-dir", str(self.base),
            "--text", "target", "--json", env=env,
        )
        self.assertEqual(json.loads(result.stdout)["session"], "session-env")

    # --- done echo ---------------------------------------------------------

    def test_done_echo_fires_on_last_pending_event(self):
        """The drift scenario: disposing the last pending event while an
        active goal is recorded echoes the unfinished goal."""
        self._goal("set", text="迭代优化舆情 DAG 体系")
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertIn("收件箱已清空", body["goal_reminder"])
        self.assertIn("迭代优化舆情 DAG 体系", body["goal_reminder"])
        self.assertNotIn("职责", body["goal_reminder"])

    def test_done_echo_copy_teaches_end_of_turn_waiting(self):
        """r2 copy repair: the echo must name ending the turn as the
        correct way to wait and say new feedback starts a turn
        automatically — never frame `goal rest` as the exception
        alternative that keeps the session awake."""
        self._goal("set", text="goal")
        key = json.loads(self._put_pending().stdout)["key"]
        reminder = json.loads(self._done(key).stdout)["goal_reminder"]
        self.assertIn("结束回合", reminder)
        self.assertIn("自动", reminder)
        self.assertNotIn("登记暂停原因", reminder)

    def test_done_echo_silent_while_other_events_pending(self):
        self._goal("set", text="goal")
        key1 = json.loads(self._put_pending(revision="v1").stdout)["key"]
        self._put_pending(revision="v2")
        body = json.loads(self._done(key1).stdout)
        self.assertIsNone(body["goal_reminder"])

    def test_done_echo_silent_without_goal_or_inactive(self):
        # No goal at all.
        key = json.loads(self._put_pending().stdout)["key"]
        self.assertIsNone(json.loads(self._done(key).stdout)["goal_reminder"])
        # Resting goal stays silent on both lines.
        self._goal("set", text="goal", role="worker")
        self._goal("rest", reason="paused", wake="new feedback")
        key = json.loads(self._put_pending(revision="v2").stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertIsNone(body["goal_reminder"])
        # Completed goal stays silent.
        self._goal("resume")
        self._goal("complete")
        key = json.loads(self._put_pending(revision="v3").stdout)["key"]
        self.assertIsNone(json.loads(self._done(key).stdout)["goal_reminder"])

    def test_done_echo_on_milestone_event(self):
        """The echo depends only on the inbox emptying, not event kind."""
        self._goal("set", text="goal")
        key = json.loads(
            self._put_pending(kind="milestone").stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertIn("收件箱已清空", body["goal_reminder"])

    def test_done_echo_only_for_events_addressed_to_session(self):
        """Pending events for a different recipient still leave this
        session's inbox empty, so the echo fires."""
        self._goal("set", text="goal")
        self._put_pending(recipient="session-other", revision="vX")
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertIn("收件箱已清空", body["goal_reminder"])

    def test_goal_rest_records_wake_condition(self):
        """rest stores the required one-line wake condition and show
        surfaces it; resting without --wake is an argparse failure."""
        self._goal("set", text="goal")
        missing = run_inbox(
            self.base, "goal", "rest", "--base-dir", str(self.base),
            "--session", "session-A", "--reason", "wait",
        )
        self.assertEqual(missing.returncode, 2)
        result = self._goal("rest", reason="等用户拍板", wake="新反馈到达")
        self.assertEqual(result.returncode, 0, result.stderr)
        record = self._goal_record()
        self.assertEqual(record["wake"], "新反馈到达")
        shown = run_inbox(
            self.base, "goal", "show", "--base-dir", str(self.base),
            "--session", "session-A",
        )
        self.assertIn("wake: 新反馈到达", shown.stdout)

    def test_legacy_resting_record_without_wake_still_works(self):
        """Records written before the wake field existed (or a direct
        file write) must still resume and show without crashing."""
        self._goal("set", text="goal")
        goal_dir = self.base / "dispatch-local" / "goals"
        files = list(goal_dir.glob("*.json"))
        self.assertEqual(len(files), 1)
        record = json.loads(files[0].read_text(encoding="utf-8"))
        record["status"] = "resting"
        record["rest_reason"] = "legacy pause"
        files[0].write_text(
            json.dumps(record, ensure_ascii=False), encoding="utf-8")
        shown = run_inbox(
            self.base, "goal", "show", "--base-dir", str(self.base),
            "--session", "session-A",
        )
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("legacy pause", shown.stdout)
        resumed = self._goal("resume")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(self._goal_record()["status"], "active")

    def test_role_duties_match_batch_handoff_verbatim(self):
        """The canonical duty lines are quoted verbatim in
        batch-handoff.md — keep the two sources in lockstep."""
        import importlib.util
        script = (Path(__file__).resolve().parents[1] / "skills"
                  / "codex-dispatch" / "scripts" / "dispatch_inbox.py")
        spec = importlib.util.spec_from_file_location(
            "dispatch_inbox_for_duties", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        handoff = (Path(__file__).resolve().parents[1] / "skills"
                   / "codex-dispatch" / "references"
                   / "batch-handoff.md").read_text(encoding="utf-8")
        self.assertIn(module.ROLE_DUTIES["owner"], handoff)
        self.assertIn(module.ROLE_DUTIES["worker"], handoff)

    def test_goal_store_is_not_scanned_as_a_task(self):
        """dispatch-local/goals/ must not surface in repo-wide scans."""
        self._goal("set", text="goal")
        listing = run_inbox(
            self.base, "list", "--base-dir", str(self.base), "--json")
        tasks = {e["task"] for e in json.loads(listing.stdout)["events"]}
        self.assertNotIn("goals", tasks)

    # --- role duty lines ----------------------------------------------------

    def test_done_echo_second_line_for_registered_role(self):
        self._goal("set", text="goal", role="owner")
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        lines = body["goal_reminder"].split("\n")
        self.assertEqual(len(lines), 2)
        self.assertIn("守目标与规范", lines[1])

    def test_done_echo_single_line_without_role(self):
        self._goal("set", text="goal")
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertEqual(len(body["goal_reminder"].split("\n")), 1)

    def test_freeform_duty_appears_verbatim(self):
        self._goal("set", text="goal", role="freeform",
                   duty="只验收不实现，结论回到主会话")
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertIn("只验收不实现，结论回到主会话", body["goal_reminder"])

    def test_coordinator_without_duty_stays_one_line(self):
        self._goal("set", text="goal", role="coordinator")
        record = self._goal_record()
        self.assertEqual(record["role"], "coordinator")
        self.assertIsNone(record["duty"])
        key = json.loads(self._put_pending().stdout)["key"]
        body = json.loads(self._done(key).stdout)
        self.assertEqual(len(body["goal_reminder"].split("\n")), 1)

    def test_set_without_role_preserves_recorded_role(self):
        self._goal("set", text="goal", role="worker")
        self._goal("set", text="goal v2")
        record = self._goal_record()
        self.assertEqual(record["role"], "worker")
        self.assertIn("边界内执行", record["duty"])


if __name__ == "__main__":
    unittest.main()

