import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SRA = REPO / "skills" / "sra"
SCRIPTS = SRA / "scripts"
sys.path.insert(0, str(SCRIPTS.resolve()))

from prepare_sra_run import prepare
from record_sra_judgment import (
    record_challenge,
    record_coverage,
    record_reconciliation,
    record_situated,
)
from render_sra_decision import render
from sra_domain import (
    CHALLENGE_JUDGMENT_SCHEMA,
    COVERAGE_JUDGMENT_SCHEMA,
    INPUT_SCHEMA,
    RECONCILIATION_JUDGMENT_SCHEMA,
    RUN_SCHEMA,
    SITUATED_JUDGMENT_SCHEMA,
    finalization_status_for_outcome,
)
from sra_runtime import (
    build_packets,
    compare_views,
    load_run,
    run_check,
    situated_output_schema,
    validate_challenge_judgment,
    validate_context_input,
    validate_coverage_judgment,
    validate_reconciliation_judgment,
    validate_situated_judgment,
)


def _replace_values(value, replacements: dict[str, str]):
    if isinstance(value, str):
        return replacements.get(value, value)
    if isinstance(value, list):
        return [_replace_values(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: _replace_values(item, replacements) for key, item in value.items()}
    return value


def quantity_exact(amount: float, unit: str) -> dict:
    return {"quantity_kind": "exact", "amount": amount, "unit": unit}


def allocation(resource_id: str, amount: float, unit: str) -> dict:
    return {"resource_id": resource_id, "quantity": quantity_exact(amount, unit)}


def input_data() -> dict:
    return {
        "schema_version": INPUT_SCHEMA,
        "run_id": "sra-v03-contract",
        "decision_question": "Decide where the next engineer-day should go.",
        "mode": "auto",
        "view_plan": "auto",
        "coverage_review": "auto",
        "overrides": {},
        "escalation_signals": [],
        "contamination_signals": ["prior_agent_conclusion"],
        "coverage_signals": [],
        "allocation_frame": {
            "parent_objective": "Launch a purchasable product page.",
            "target_threshold": "Usable page and validated payment path.",
            "time_window": "Current release window.",
            "risk_floor": "No launch with an unvalidated payment path.",
            "decision_owner": "Release owner.",
            "resource_pools": [
                {
                    "resource_id": "engineer-time",
                    "label": "Backend engineer time",
                    "capacity": quantity_exact(1, "engineer-day"),
                    "window": "Current release window.",
                }
            ],
            "evidence_ceiling": "Current release-window evidence only.",
        },
        "active_candidate_id": "page-polish",
        "candidates": [
            {
                "candidate_id": "page-polish",
                "action_statement": "Improve animation polish.",
                "expected_target_effect": "Improves presentation beyond launch threshold.",
                "resource_demand": [allocation("engineer-time", 1, "engineer-day")],
                "depends_on": [],
                "unlocks": [],
                "substitutes_for": [],
                "deadline_or_window": "Can wait until after launch.",
                "downside": "Consumes the only engineer-day.",
                "reversibility": "High.",
                "evidence_refs": ["E-page"],
                "assumption_refs": [],
            },
            {
                "candidate_id": "payment-validation",
                "action_statement": "Validate the payment path.",
                "expected_target_effect": "Closes an unresolved launch requirement.",
                "resource_demand": [allocation("engineer-time", 1, "engineer-day")],
                "depends_on": [],
                "unlocks": [],
                "substitutes_for": [],
                "deadline_or_window": "Needed in the current release window.",
                "downside": "May reveal a larger defect.",
                "reversibility": "High for the validation action.",
                "evidence_refs": ["E-payment"],
                "assumption_refs": [],
            },
        ],
        "evidence": [
            {
                "evidence_id": "E-page",
                "kind": "acceptance_status",
                "source": "release checklist",
                "statement": "The page meets the usability threshold.",
                "observed_at": "2026-09-04T00:00:00Z",
                "claim_ceiling": "Current page acceptance only.",
            },
            {
                "evidence_id": "E-payment",
                "kind": "acceptance_status",
                "source": "release checklist",
                "statement": "Payment validation has not passed.",
                "observed_at": "2026-09-04T00:00:00Z",
                "claim_ceiling": "Current payment acceptance only.",
            },
        ],
        "assumptions": [],
        "context_items": [
            {
                "context_id": "C-quality",
                "kind": "user_constraint",
                "statement": "Release quality matters more than optional polish in this window.",
                "source": "current user constraint",
                "decision_relevance": "Constrains the trade-off.",
                "requested_disposition": "consider",
                "candidate_ids": [],
                "evidence_refs": [],
                "assumption_refs": [],
            },
            {
                "context_id": "C-prior",
                "kind": "previous_conclusion",
                "statement": "A prior agent recommended continuing page polish.",
                "source": "prior response",
                "decision_relevance": "Potential anchoring only.",
                "requested_disposition": "consider",
                "candidate_ids": ["page-polish"],
                "evidence_refs": [],
                "assumption_refs": [],
            },
        ],
        "state_context": {
            "switching_costs": [],
            "reusable_assets": [],
            "remaining_costs": [],
            "historical_spend": [],
            "commitments": [],
        },
        "source_inventory": [],
        "known_omissions": [],
    }


def assessment(candidate_id: str, role: str, contraction: str) -> dict:
    return {
        "candidate_id": candidate_id,
        "feasibility": "feasible",
        "candidate_role": role,
        "contraction_result": contraction,
        "first_break_point": "Named break point.",
        "evidence_refs": [],
        "assumption_refs": [],
    }


def situated_judgment(packet: dict) -> dict:
    return {
        "schema_version": SITUATED_JUDGMENT_SCHEMA,
        "stage": "situated",
        "packet_hash": packet["packet_hash"],
        "allocation_outcome": "allocate",
        "candidate_assessments": [
            assessment("page-polish", "value_expanding", "removed"),
            assessment("payment-validation", "threshold_essential", "retained"),
        ],
        "state_considerations": [],
        "allocation_ledger": [
            {
                "candidate_id": "page-polish",
                "posture": "maintenance",
                "current_allocations": [allocation("engineer-time", 0.1, "engineer-day")],
                "reason": "Only release-blocking defects receive maintenance.",
            },
            {
                "candidate_id": "payment-validation",
                "posture": "candidate",
                "current_allocations": [],
                "reason": "Eligible for the next replenishment tranche.",
            },
        ],
        "next_tranche": {
            "target_id": "payment-validation",
            "resource_allocations": [allocation("engineer-time", 0.9, "engineer-day")],
            "window": "Current release window.",
            "completion_signal": "A reproducible payment validation result.",
            "start_condition": "",
            "reason": "Payment remains the launch blocker.",
        },
        "investment_ceiling": [allocation("engineer-time", 1, "engineer-day")],
        "authorization_horizon": "one_tranche",
        "reserve": {
            "status": "none",
            "resource_allocations": [],
            "reason": "No observed incident requires reserve.",
            "release_trigger": "Not applicable.",
            "review_time": "At the payment checkpoint.",
        },
        "rerank_triggers": ["Payment validation completes or reveals a new blocker."],
        "missing_information": [],
        "state_refs": [],
        "evidence_refs": ["E-page", "E-payment"],
        "assumption_refs": [],
        "sunk_cost_used_as_reason": False,
        "claim_ceiling": "Current release-window allocation only.",
    }


def challenge_judgment(
    challenge_packet: dict,
    situated_packet: dict,
    challenge_map: dict[str, str],
) -> dict:
    original_to_alias = {
        candidate_id: alias for alias, candidate_id in challenge_map.items()
    }
    value = situated_judgment(situated_packet)
    value["schema_version"] = CHALLENGE_JUDGMENT_SCHEMA
    value["stage"] = "challenge"
    value["packet_hash"] = challenge_packet["packet_hash"]
    value.pop("state_considerations")
    value.pop("state_refs")
    value.pop("sunk_cost_used_as_reason")
    for item in value["candidate_assessments"]:
        original = item.pop("candidate_id")
        item["challenge_id"] = original_to_alias[original]
    for item in value["allocation_ledger"]:
        original = item.pop("candidate_id")
        item["challenge_id"] = original_to_alias[original]
    target = value["next_tranche"]["target_id"]
    if target not in {"reserve", "none"}:
        value["next_tranche"]["target_id"] = original_to_alias[target]
    value["claim_ceiling"] = "De-anchored calibration view only."
    return value


def select_polish(judgment: dict) -> None:
    for item in judgment["allocation_ledger"]:
        if item["candidate_id"] == "page-polish":
            item["posture"] = "candidate"
            item["current_allocations"] = []
        else:
            item["posture"] = "maintenance"
            item["current_allocations"] = [
                allocation("engineer-time", 0.1, "engineer-day")
            ]
    judgment["next_tranche"]["target_id"] = "page-polish"
    judgment["next_tranche"]["reason"] = "The situated view prefers the active page path."


def record_dual_views(run_dir: Path, *, conflict: bool = False) -> None:
    challenge_packet = json.loads(
        (run_dir / "challenge-packet.json").read_text(encoding="utf-8")
    )
    situated_packet = json.loads(
        (run_dir / "situated-packet.json").read_text(encoding="utf-8")
    )
    state = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    challenge = challenge_judgment(
        challenge_packet, situated_packet, state["challenge_map"]
    )
    situated = situated_judgment(situated_packet)
    if conflict:
        select_polish(situated)
    record_challenge(
        run_dir, challenge, carrier="packet_bound", receipt_path=None
    )
    record_situated(
        run_dir, situated, carrier="packet_bound", receipt_path=None
    )


def reconciliation_judgment(run_dir: Path, outcome: str = "allocate") -> dict:
    packet = json.loads(
        (run_dir / "reconciliation-packet.json").read_text(encoding="utf-8")
    )
    situated_packet = json.loads(
        (run_dir / "situated-packet.json").read_text(encoding="utf-8")
    )
    value = situated_judgment(situated_packet)
    value["schema_version"] = RECONCILIATION_JUDGMENT_SCHEMA
    value["stage"] = "reconciliation"
    value["packet_hash"] = packet["packet_hash"]
    value["allocation_outcome"] = outcome
    value["conflict_resolutions"] = [
        {
            "field": item["field"],
            "resolution": "Resolve this typed difference using the admitted current-state evidence.",
            "evidence_refs": [],
            "assumption_refs": [],
            "state_refs": [],
        }
        for item in packet["conflict_fields"]
    ]
    if outcome == "conditional":
        value["next_tranche"]["start_condition"] = (
            "The named migration checkpoint is verified complete."
        )
        value["missing_information"] = [
            "Checkpoint completion has not yet been verified."
        ]
    elif outcome in {"blocked", "request_missing_context"}:
        value["next_tranche"] = {
            "target_id": "none",
            "resource_allocations": [],
            "window": packet["allocation_frame"]["time_window"],
            "completion_signal": "A new context packet is prepared.",
            "start_condition": "",
            "reason": "The conflict cannot be resolved from the admitted evidence.",
        }
        value["investment_ceiling"] = []
        value["missing_information"] = [
            "A load-bearing conflict fact is missing."
        ]
    return value


def coverage_judgment(packet: dict, outcome: str) -> dict:
    missing = ["A regulatory gate is missing."] if outcome == "packet_incomplete" else []
    return {
        "schema_version": COVERAGE_JUDGMENT_SCHEMA,
        "stage": "coverage",
        "packet_hash": packet["packet_hash"],
        "outcome": outcome,
        "missing_candidate_classes": missing,
        "missing_evidence": [],
        "classification_challenges": [],
        "warnings": [],
        "evidence_refs": [],
        "assumption_refs": [],
        "claim_ceiling": "Coverage review only.",
    }


class SraV03ContractTests(unittest.TestCase):
    def prepare_run(self, data: dict | None = None) -> Path:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        payload = copy.deepcopy(data if data is not None else input_data())
        input_path = root / "input.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        run_dir = root / "run"
        prepare(input_path, run_dir)
        return run_dir

    def test_schema_versions_are_v03(self):
        self.assertTrue(INPUT_SCHEMA.endswith("v0.3"))
        self.assertTrue(RUN_SCHEMA.endswith("v0.3"))
        self.assertTrue(SITUATED_JUDGMENT_SCHEMA.endswith("v0.3"))

    def test_input_requires_real_shared_resource_contention(self):
        data = input_data()
        data["allocation_frame"]["resource_pools"].append(
            {
                "resource_id": "designer-time",
                "label": "Designer time",
                "capacity": quantity_exact(1, "designer-day"),
                "window": "Current release window.",
            }
        )
        data["candidates"][0]["resource_demand"] = [
            allocation("designer-time", 1, "designer-day")
        ]
        self.assertTrue(validate_context_input(data))

    def test_input_requires_evidence_observation_time(self):
        data = input_data()
        del data["evidence"][0]["observed_at"]
        self.assertTrue(validate_context_input(data))

    def test_resource_units_must_match_the_declared_pool(self):
        data = input_data()
        data["candidates"][0]["resource_demand"][0]["quantity"]["unit"] = "engineer-hour"
        findings = validate_context_input(data)
        self.assertTrue(any("must match resource pool unit" in item for item in findings))

    def test_mode_downgrade_requires_governed_override(self):
        data = input_data()
        data["mode"] = "lite"
        data["escalation_signals"] = ["major_commitment"]
        self.assertTrue(validate_context_input(data))
        data["overrides"]["mode"] = {
            "override_reason": "The commitment was reduced to one reversible tranche.",
            "approved_by": "Release owner.",
            "risk_acceptance_scope": "This run only.",
            "expiry": "End of this run.",
        }
        self.assertFalse(validate_context_input(data))
        self.assertEqual(build_packets(data)["mode"], "lite")

    def test_challenge_receives_decision_question_not_previous_conclusion(self):
        packet = build_packets(input_data())["challenge_packet"]
        text = json.dumps(packet, ensure_ascii=False)
        self.assertIn("Decide where the next engineer-day should go.", text)
        self.assertNotIn("prior agent recommended", text.casefold())

    def test_official_judgment_schema_uses_allocation_ledger(self):
        run_dir = self.prepare_run()
        schema = situated_output_schema(
            json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        )
        self.assertIn("allocation_ledger", schema["required"])
        self.assertNotIn("current_floor", schema["properties"])
        self.assertNotIn("maintenance", schema["properties"])
        self.assertNotIn("defer", schema["properties"])
        self.assertNotIn("stop", schema["properties"])

    def test_posture_and_resource_invariants_reject_contradiction(self):
        run_dir = self.prepare_run()
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["allocation_ledger"][0]["posture"] = "defer"
        self.assertTrue(validate_situated_judgment(judgment, packet))

    def test_blocked_outcome_cannot_authorize_tranche(self):
        run_dir = self.prepare_run()
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["allocation_outcome"] = "blocked"
        judgment["missing_information"] = ["A load-bearing fact is missing."]
        self.assertTrue(validate_situated_judgment(judgment, packet))

    def test_lite_rejects_full_window_authorization(self):
        run_dir = self.prepare_run()
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["authorization_horizon"] = "bounded_decision_window"
        self.assertTrue(validate_situated_judgment(judgment, packet))

    def test_exact_allocations_must_fit_capacity_and_investment_ceiling(self):
        run_dir = self.prepare_run()
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["next_tranche"]["resource_allocations"] = [
            allocation("engineer-time", 1.2, "engineer-day")
        ]
        judgment["investment_ceiling"] = [
            allocation("engineer-time", 0.5, "engineer-day")
        ]
        findings = validate_situated_judgment(judgment, packet)
        self.assertTrue(any("exceeds declared capacity" in item for item in findings))
        self.assertTrue(any("exceeds investment ceiling" in item for item in findings))

    def test_finalization_mapping_is_explicit(self):
        self.assertEqual(finalization_status_for_outcome("allocate"), "finalized")
        self.assertEqual(finalization_status_for_outcome("conditional"), "conditional")
        self.assertEqual(finalization_status_for_outcome("infeasible"), "finalized")
        self.assertEqual(finalization_status_for_outcome("blocked"), "blocked")
        self.assertEqual(finalization_status_for_outcome("request_missing_context"), "blocked")

    def test_material_resource_difference_is_a_typed_conflict(self):
        run_dir = self.prepare_run()
        challenge_packet = json.loads(
            (run_dir / "challenge-packet.json").read_text(encoding="utf-8")
        )
        situated_packet = json.loads(
            (run_dir / "situated-packet.json").read_text(encoding="utf-8")
        )
        mapping = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["challenge_map"]
        original_to_alias = {candidate_id: alias for alias, candidate_id in mapping.items()}
        situated = situated_judgment(situated_packet)
        challenge = copy.deepcopy(situated)
        challenge["schema_version"] = "sra.challenge-judgment.v0.3"
        challenge["stage"] = "challenge"
        challenge["packet_hash"] = challenge_packet["packet_hash"]
        challenge.pop("state_considerations")
        challenge.pop("state_refs")
        challenge.pop("sunk_cost_used_as_reason")
        for item in challenge["candidate_assessments"]:
            item["candidate_id"] = original_to_alias.pop(item.pop("candidate_id"))
        for item in challenge["allocation_ledger"]:
            item["candidate_id"] = next(
                alias for alias, candidate_id in mapping.items()
                if candidate_id == item["candidate_id"]
            )
        challenge["next_tranche"]["target_id"] = next(
            alias for alias, candidate_id in mapping.items()
            if candidate_id == "payment-validation"
        )
        challenge["next_tranche"]["resource_allocations"] = [
            allocation("engineer-time", 0.1, "engineer-day")
        ]
        challenge["investment_ceiling"] = [
            allocation("engineer-time", 0.2, "engineer-day")
        ]
        comparison = compare_views(
            run_id="sra-v03-contract",
            challenge_packet_hash=challenge_packet["packet_hash"],
            situated_packet_hash=situated_packet["packet_hash"],
            challenge_judgment=challenge,
            situated_judgment=situated,
            challenge_map=mapping,
        )
        self.assertEqual(comparison["status"], "conflict")
        fields = {item["field"] for item in comparison["conflict_fields"]}
        self.assertIn("next_tranche", fields)
        self.assertIn("investment_ceiling", fields)

    def test_run_state_plan_is_reconstructed_from_raw_input(self):
        run_dir = self.prepare_run()
        state_path = run_dir / "run.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["view_plan"] = "situated_only"
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertEqual(run_check(run_dir)["status"], "blocked")

    def test_blocked_judgment_sets_blocked_runtime_state(self):
        data = input_data()
        data["contamination_signals"] = []
        run_dir = self.prepare_run(data)
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["allocation_outcome"] = "blocked"
        judgment["next_tranche"] = {
            "target_id": "none",
            "resource_allocations": [],
            "window": "Current release window.",
            "completion_signal": "No action authorized.",
            "start_condition": "",
            "reason": "A load-bearing fact is missing.",
        }
        judgment["investment_ceiling"] = []
        judgment["missing_information"] = ["A load-bearing fact is missing."]
        record_situated(run_dir, judgment, carrier="packet_bound", receipt_path=None)
        state = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(state["statuses"]["finalization"], "blocked")
        self.assertEqual(run_check(run_dir)["status"], "ok")

    def test_required_coverage_status_cannot_be_tampered_to_not_required(self):
        data = input_data()
        data["coverage_review"] = "required"
        run_dir = self.prepare_run(data)
        state_path = run_dir / "run.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["statuses"]["coverage"] = "not_required"
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        report = run_check(run_dir)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(any(item["code"] == "status-rebuild" for item in report["findings"]))

    def test_coverage_blocked_final_copy_tamper_is_detected(self):
        data = input_data()
        data["coverage_review"] = "required"
        run_dir = self.prepare_run(data)
        packet = json.loads((run_dir / "coverage-packet.json").read_text(encoding="utf-8"))
        record_coverage(
            run_dir,
            coverage_judgment(packet, "packet_incomplete"),
            carrier="packet_bound",
            receipt_path=None,
        )
        final_path = run_dir / "final-decision.json"
        final = json.loads(final_path.read_text(encoding="utf-8"))
        final["decision"]["allocation_outcome"] = "allocate"
        final_path.write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
        report = run_check(run_dir)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(any(item["code"] == "final-copy" for item in report["findings"]))

    def test_trace_payload_tamper_is_detected(self):
        run_dir = self.prepare_run()
        trace_path = run_dir / "trace.jsonl"
        events = [
            json.loads(line)
            for line in trace_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        events[0]["payload"]["view_plan"] = "situated_only"
        trace_path.write_text(
            "\n".join(json.dumps(item, ensure_ascii=False) for item in events) + "\n",
            encoding="utf-8",
        )
        report = run_check(run_dir)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(
            any(item["code"] in {"trace-event-id", "trace-payload"} for item in report["findings"])
        )

    def test_conditional_situated_result_has_no_immediate_authorization(self):
        data = input_data()
        data["contamination_signals"] = []
        run_dir = self.prepare_run(data)
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        judgment = situated_judgment(packet)
        judgment["allocation_outcome"] = "conditional"
        judgment["next_tranche"]["start_condition"] = "The payment sandbox becomes available."
        judgment["missing_information"] = ["Sandbox availability is not confirmed."]
        record_situated(run_dir, judgment, carrier="packet_bound", receipt_path=None)
        state = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(state["statuses"]["finalization"], "conditional")
        self.assertEqual(run_check(run_dir)["status"], "ok")
        _, text = render(run_dir, "en")
        self.assertIn("Runtime status: conditional", text)
        self.assertIn("The payment sandbox becomes available.", text)

    def test_reconciliation_blocking_outcomes_block_runtime(self):
        for outcome in ("blocked", "request_missing_context"):
            with self.subTest(outcome=outcome):
                run_dir = self.prepare_run()
                record_dual_views(run_dir, conflict=True)
                judgment = reconciliation_judgment(run_dir, outcome)
                record_reconciliation(
                    run_dir, judgment, carrier="packet_bound", receipt_path=None
                )
                state = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
                self.assertEqual(state["statuses"]["finalization"], "blocked")
                self.assertEqual(run_check(run_dir)["status"], "ok")

    def test_structured_resource_values_survive_rendering(self):
        data = input_data()
        data["contamination_signals"] = []
        run_dir = self.prepare_run(data)
        packet = json.loads((run_dir / "situated-packet.json").read_text(encoding="utf-8"))
        record_situated(
            run_dir,
            situated_judgment(packet),
            carrier="packet_bound",
            receipt_path=None,
        )
        _, text = render(run_dir, "en")
        self.assertIn("Backend engineer time: 0.1 engineer-day", text)
        self.assertIn("Backend engineer time: 0.9 engineer-day", text)
        self.assertIn("Backend engineer time: 1 engineer-day", text)

    def test_v02_run_is_version_bound_and_cannot_resume(self):
        run_dir = self.prepare_run()
        state_path = run_dir / "run.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["schema_version"] = "sra.context-calibrated-run.v0.2"
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        report = run_check(run_dir)
        self.assertEqual(report["status"], "blocked")
        self.assertIn("cannot resume", report["findings"][0]["message"])

    def test_shipped_context_template_is_a_valid_v03_input(self):
        template = json.loads(
            (SRA / "templates" / "context-input.json").read_text(encoding="utf-8")
        )
        self.assertEqual(validate_context_input(template), [])

    def test_shipped_judgment_templates_validate_after_packet_binding(self):
        shipped_input = json.loads(
            (SRA / "templates" / "context-input.json").read_text(encoding="utf-8")
        )
        run_dir = self.prepare_run(shipped_input)
        challenge_packet = json.loads(
            (run_dir / "challenge-packet.json").read_text(encoding="utf-8")
        )
        situated_packet = json.loads(
            (run_dir / "situated-packet.json").read_text(encoding="utf-8")
        )

        coverage_packet = json.loads(
            (run_dir / "coverage-packet.json").read_text(encoding="utf-8")
        )
        coverage = json.loads(
            (SRA / "templates" / "coverage-judgment.json").read_text(encoding="utf-8")
        )
        coverage["packet_hash"] = coverage_packet["packet_hash"]
        self.assertEqual(validate_coverage_judgment(coverage, coverage_packet), [])

        challenge = json.loads(
            (SRA / "templates" / "challenge-judgment.json").read_text(encoding="utf-8")
        )
        challenge["packet_hash"] = challenge_packet["packet_hash"]
        self.assertEqual(validate_challenge_judgment(challenge, challenge_packet), [])

        state_ids = {
            item["kind"]: item["state_id"]
            for item in situated_packet.get("state_items", [])
        }
        situated = json.loads(
            (SRA / "templates" / "situated-judgment.json").read_text(encoding="utf-8")
        )
        situated = _replace_values(
            situated,
            {
                "COPY_FROM_SITUATED_PACKET": situated_packet["packet_hash"],
                "COPY_SWITCHING_COST_STATE_ID": state_ids["switching_cost"],
                "COPY_REUSABLE_ASSET_STATE_ID": state_ids["reusable_asset"],
                "COPY_SUNK_COST_STATE_ID": state_ids["sunk_cost"],
            },
        )
        self.assertEqual(validate_situated_judgment(situated, situated_packet), [])

        record_challenge(
            run_dir, challenge, carrier="packet_bound", receipt_path=None
        )
        select_polish(situated)
        record_situated(
            run_dir, situated, carrier="packet_bound", receipt_path=None
        )
        reconciliation_packet = json.loads(
            (run_dir / "reconciliation-packet.json").read_text(encoding="utf-8")
        )
        conflict_fields = [
            item["field"] for item in reconciliation_packet["conflict_fields"]
        ]
        self.assertEqual(len(conflict_fields), 2)
        reconciliation = json.loads(
            (SRA / "templates" / "reconciliation-judgment.json").read_text(
                encoding="utf-8"
            )
        )
        reconciliation = _replace_values(
            reconciliation,
            {
                "COPY_FROM_RECONCILIATION_PACKET": reconciliation_packet["packet_hash"],
                "COPY_CONFLICT_FIELD_1": conflict_fields[0],
                "COPY_CONFLICT_FIELD_2": conflict_fields[1],
            },
        )
        self.assertEqual(
            validate_reconciliation_judgment(
                reconciliation, reconciliation_packet
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
