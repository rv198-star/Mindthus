import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SRA = REPO / "skills" / "sra"
SKILL = SRA / "SKILL.md"
METHODOLOGY = SRA / "resources" / "methodology.md"
FIDELITY = SRA / "resources" / "fidelity-contract.md"
TEMPLATE = SRA / "templates" / "fidelity-output.json"
VALIDATOR = SRA / "scripts" / "validate_sra_output.py"
DOMAIN = SRA / "scripts" / "sra_domain.py"
PUBLIC = REPO / "docs" / "methodologies" / "sra.md"
PRESSURE = REPO / "tests" / "sra_pressure_tests.md"
DESIGN = (
    REPO
    / "docs"
    / "superpowers"
    / "specs"
    / "2026-09-03-sra-scarce-resource-allocation-design.md"
)
V03_DESIGN = (
    REPO
    / "docs"
    / "superpowers"
    / "specs"
    / "2026-09-04-sra-v0.3-runtime-contract-replacement.md"
)

BASE_MOVES = (
    "candidate_horizon_probe",
    "priority_order",
    "resource_contention",
    "evidence_bounded_necessity",
    "contraction",
    "replenishment",
    "meaningful_tranche",
    "switching_vs_sunk_cost",
    "authorization_horizon",
    "defer_stop_or_reserve",
    "rerank_trigger",
    "mode_boundary",
    "claim_ceiling",
)
FULL_MOVES = (
    "minimum_sufficient_bundle",
    "resource_vector",
    "feasibility_and_dominance",
    "reserve_capacity",
)


def template_payload() -> dict:
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def make_move(label: str) -> dict:
    return {
        "status": "addressed",
        "finding": f"{label} was addressed.",
        "failure_criteria_response": f"The {label} failure condition was checked.",
        "evidence_surface": f"Evidence surface for {label}.",
    }


def make_full_payload() -> dict:
    payload = template_payload()
    payload["entry_outcome"] = "full"
    payload["runtime_decision_ref"]["authorization_horizon"] = (
        "bounded_decision_window"
    )
    for move in FULL_MOVES:
        payload["required_judgment_moves"][move] = make_move(move)
    return payload


def run_validator(payload: dict) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sra-output.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return subprocess.run(
            ["python3", str(VALIDATOR), str(path)],
            cwd=REPO,
            text=True,
            capture_output=True,
        )


class SraContractTests(unittest.TestCase):
    def test_phase_one_files_exist(self):
        for path in (
            SKILL,
            METHODOLOGY,
            FIDELITY,
            TEMPLATE,
            VALIDATOR,
            DOMAIN,
            PUBLIC,
            PRESSURE,
            DESIGN,
            V03_DESIGN,
        ):
            self.assertTrue(path.is_file(), path)

    def test_sra_identity_and_core_allocation_contract_are_consistent(self):
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (SKILL, METHODOLOGY, PUBLIC, DESIGN)
        )
        for phrase in (
            "SRA / Scarce Resource Allocation / 稀缺资源优先分配",
            "shared scarce resource",
            "micro-contraction",
            "micro-replenishment",
            "minimum sufficient bundle",
            "meaningful tranche",
        ):
            self.assertIn(phrase, combined)

    def test_skill_uses_ordered_method_layers(self):
        text = SKILL.read_text(encoding="utf-8")
        headings = (
            "## Core Claim / 核心判断",
            "## Mainline / 主路径",
            "## Guardrails / 从属补漏",
            "## Boundaries / 边界",
            "## Runtime Support / 支撑材料",
        )
        positions = [text.index(heading) for heading in headings]
        self.assertEqual(positions, sorted(positions))

    def test_entry_contract_keeps_direct_lite_full_and_blocked_distinct(self):
        text = " ".join(METHODOLOGY.read_text(encoding="utf-8").split())
        for phrase in (
            "### `direct`",
            "### `lite`",
            "### `full`",
            "### `blocked`",
            "Direct is a successful intervention decision",
            "Use a reasoning depth whose cost is lower than the plausible loss",
        ):
            self.assertIn(phrase, text)

    def test_candidate_horizon_and_priority_order_protect_real_priority(self):
        text = METHODOLOGY.read_text(encoding="utf-8")
        for phrase in (
            "Candidate Horizon Probe",
            "hard gate",
            "threshold-essential",
            "direction-changing unknown",
            "strongest feasible alternative",
            "Risk-Adjusted Bundle Value",
            "option value of reserve capacity",
        ):
            self.assertIn(phrase, text)

    def test_sra_models_resources_bundles_and_future_costs(self):
        text = METHODOLOGY.read_text(encoding="utf-8")
        for phrase in (
            "exact",
            "bounded",
            "ordinal",
            "indivisible",
            "Runtime Allocation Ledger",
            "switching_cost",
            "sunk_cost",
            "reusable_asset",
            "remaining_cost",
        ):
            self.assertIn(phrase, text)

    def test_lite_and_full_share_contraction_replenishment_core(self):
        combined = "\n".join(
            path.read_text(encoding="utf-8") for path in (SKILL, METHODOLOGY)
        )
        for phrase in (
            "micro-contraction",
            "micro-replenishment",
            "Resource Contraction",
            "Resource Replenishment",
            "partial or conditional order",
        ):
            self.assertIn(phrase, combined)

    def test_method_boundaries_preserve_neighbor_ownership(self):
        text = METHODOLOGY.read_text(encoding="utf-8")
        for phrase in (
            "3L5S owns problem discovery",
            "EDSP owns unstable propositions",
            "SELA owns long-term system-efficiency",
            "MPG owns carrier, exposure, timing",
            "WAE-shaped hybrid runtime",
            "TVG owns another value-gain round",
            "Anti-Spiral detects repeated local repair",
            "TPlan owns Mission state",
        ):
            self.assertIn(phrase, text)

    def test_pressure_tests_cover_positive_boundary_and_adversarial_cases(self):
        text = PRESSURE.read_text(encoding="utf-8")
        self.assertIn("## Lite Positive Cases", text)
        self.assertIn("## Full Positive Cases", text)
        self.assertIn("## Boundary Cases", text)
        self.assertIn("## Adversarial Cases", text)
        self.assertIn("## Context-Calibration And Dual-View Cases", text)
        self.assertGreaterEqual(text.count("### Scenario"), 42)

    def test_validator_uses_canonical_domain_and_template_passes(self):
        validator = VALIDATOR.read_text(encoding="utf-8")
        self.assertIn("from sra_domain import", validator)
        self.assertNotIn("ALLOCATION_OUTCOMES =", validator)
        self.assertNotIn("LITE_DECISION_FIELDS", validator)
        self.assertNotIn("FULL_DECISION_FIELDS", validator)

        result = run_validator(template_payload())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("SRA Method-Fidelity & Evidence Risk Report", result.stdout)
        self.assertIn("No shape or evidence risks detected", result.stdout)

    def test_direct_and_blocked_are_accepted_explicit_exits(self):
        for entry_outcome in ("direct", "blocked"):
            with self.subTest(entry_outcome=entry_outcome):
                payload = {
                    "schema_version": "sra-fidelity-v0.2",
                    "method": "SRA",
                    "entry_outcome": entry_outcome,
                    "plain_language_conclusion": "Do not run an applicable SRA allocation here.",
                    "exit_reason": "The active question has no ready shared-resource allocation surface.",
                    "transfer_to": "3L5S" if entry_outcome == "blocked" else "",
                }
                result = run_validator(payload)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                self.assertIn(f"method exit accepted: {entry_outcome}", result.stdout)

    def test_missing_base_move_fails_lite_validation(self):
        payload = template_payload()
        del payload["required_judgment_moves"]["candidate_horizon_probe"]
        result = run_validator(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "missing required judgment move: candidate_horizon_probe", result.stdout
        )

    def test_lite_requires_micro_contraction_and_replenishment(self):
        for move_name in ("contraction", "replenishment"):
            with self.subTest(move_name=move_name):
                payload = template_payload()
                del payload["required_judgment_moves"][move_name]
                result = run_validator(payload)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(
                    f"missing required judgment move: {move_name}", result.stdout
                )

    def test_applicable_fidelity_requires_runtime_decision_reference(self):
        payload = template_payload()
        del payload["runtime_decision_ref"]
        result = run_validator(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing field: runtime_decision_ref", result.stdout)

    def test_full_requires_full_specific_moves(self):
        for move_name in FULL_MOVES:
            with self.subTest(move_name=move_name):
                payload = make_full_payload()
                del payload["required_judgment_moves"][move_name]
                result = run_validator(payload)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(
                    f"missing required judgment move: {move_name}", result.stdout
                )

    def test_full_accepts_bounded_decision_window(self):
        result = run_validator(make_full_payload())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_lite_rejects_full_only_authorization_horizon(self):
        payload = template_payload()
        payload["runtime_decision_ref"]["authorization_horizon"] = (
            "bounded_decision_window"
        )
        result = run_validator(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported-enum", result.stdout)

    def test_runtime_reference_rejects_outcome_finalization_mismatch(self):
        payload = template_payload()
        payload["runtime_decision_ref"]["allocation_outcome"] = "blocked"
        payload["runtime_decision_ref"]["finalization_status"] = "finalized"
        result = run_validator(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inconsistent-finalization", result.stdout)

    def test_runtime_reference_rejects_malformed_digest(self):
        payload = template_payload()
        payload["runtime_decision_ref"]["artifact_hash"] = "sha256:not-a-digest"
        result = run_validator(payload)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("runtime_decision_ref.artifact_hash", result.stdout)

    def test_invalid_json_is_reported_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_text("{", encoding="utf-8")
            result = subprocess.run(
                ["python3", str(VALIDATOR), str(path)],
                cwd=REPO,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr + result.stdout)
            self.assertIn("invalid JSON", result.stderr + result.stdout)

    def test_fidelity_contract_does_not_define_a_second_allocation_carrier(self):
        text = " ".join(FIDELITY.read_text(encoding="utf-8").split())
        self.assertIn("does not define a second allocation result shape", text)
        self.assertIn("runtime_decision_ref", text)
        self.assertIn("sra.final-decision.v0.3", text)
        for forbidden in (
            "## Lite Decision Carrier",
            "## Full Decision Carrier",
            "full_decision.allocation_outcome",
            "lite_decision",
        ):
            self.assertNotIn(forbidden, text)

    def test_shape_pass_never_claims_priority_correctness(self):
        combined = " ".join(
            " ".join(path.read_text(encoding="utf-8").lower().split())
            for path in (FIDELITY, VALIDATOR, METHODOLOGY)
        )
        for phrase in (
            "does not prove",
            "semantic roi",
            "correct priority",
            "does not validate or recreate the runtime allocation carrier",
        ):
            self.assertIn(phrase, combined)


if __name__ == "__main__":
    unittest.main()
