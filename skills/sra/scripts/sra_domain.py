#!/usr/bin/env python3
"""Canonical SRA v0.3 domain vocabulary and deterministic invariants.

This module owns typed resource and runtime consequence contracts. It never chooses a
semantic priority, proves necessity, or computes ROI.
"""

from __future__ import annotations

from typing import Any, Iterable


INPUT_SCHEMA = "sra.decision-context-input.v0.3"
RUN_SCHEMA = "sra.context-calibrated-run.v0.3"
ADMISSION_SCHEMA = "sra.context-admission.v0.3"
BASE_PACKET_SCHEMA = "sra.decision-base-packet.v0.3"
COVERAGE_PACKET_SCHEMA = "sra.coverage-packet.v0.3"
CHALLENGE_PACKET_SCHEMA = "sra.challenge-packet.v0.3"
SITUATED_PACKET_SCHEMA = "sra.situated-packet.v0.3"
COVERAGE_JUDGMENT_SCHEMA = "sra.coverage-judgment.v0.3"
CHALLENGE_JUDGMENT_SCHEMA = "sra.challenge-judgment.v0.3"
SITUATED_JUDGMENT_SCHEMA = "sra.situated-judgment.v0.3"
COMPARISON_SCHEMA = "sra.view-comparison.v0.3"
RECONCILIATION_PACKET_SCHEMA = "sra.reconciliation-packet.v0.3"
RECONCILIATION_JUDGMENT_SCHEMA = "sra.reconciliation-judgment.v0.3"
FINAL_DECISION_SCHEMA = "sra.final-decision.v0.3"
CHECK_REPORT_SCHEMA = "sra.run-check.v0.3"
TRACE_SCHEMA = "sra.runtime-event.v0.3"
WORKFLOW_BLOCKED_SCHEMA = "sra.workflow-blocked-decision.v0.3"

MODES = {"auto", "lite", "full"}
VIEW_PLANS = {"auto", "situated_only", "dual_view"}
COVERAGE_PLANS = {"auto", "skip", "required"}
CARRIERS = {"packet_bound", "fresh_subagent", "ephemeral_cli"}

FULL_ESCALATION_SIGNALS = {
    "direction_changing_uncertainty",
    "multiple_feasible_bundles",
    "major_commitment",
    "irreversible_exposure",
    "multiple_contested_resources",
    "fixed_threshold",
    "material_switching_cost",
    "path_dependency",
    "incomparable_candidate",
    "more_than_one_tranche",
}
CONTAMINATION_SIGNALS = {
    "active_task_richness",
    "prior_agent_conclusion",
    "candidate_advocacy_asymmetry",
    "cross_project_context",
    "sunk_cost_narrative",
    "presentation_order_bias",
    "user_factual_frame_without_evidence",
    "explicit_independent_judgment_request",
    "major_redirection_of_invested_work",
}
COVERAGE_SIGNALS = {
    "candidate_surface_uncertain",
    "source_inventory_incomplete",
    "cross_project_scope",
    "major_omission_risk",
    "high_impact",
}

CONTEXT_KINDS = {
    "user_constraint",
    "authority_decision",
    "observed_fact",
    "runtime_evidence",
    "assumption",
    "historical_context",
    "candidate_advocacy",
    "previous_conclusion",
    "ambient_inference",
}
PROTECTED_CONTEXT_KINDS = {"user_constraint", "authority_decision"}
ADMISSION_BY_KIND = {
    "user_constraint": ("admitted", "decision_constraint"),
    "authority_decision": ("admitted", "scoped_authority"),
    "observed_fact": ("admitted", "evidence_claim"),
    "runtime_evidence": ("admitted", "evidence_claim"),
    "assumption": ("admitted", "explicit_assumption"),
    "candidate_advocacy": ("quarantined", "candidate_claim_only"),
    "previous_conclusion": ("quarantined", "prior_conclusion_only"),
    "ambient_inference": ("quarantined", "ambient_inference_only"),
}

FRAME_STRING_FIELDS = (
    "parent_objective",
    "target_threshold",
    "time_window",
    "risk_floor",
    "decision_owner",
    "evidence_ceiling",
)
CANDIDATE_STRING_FIELDS = (
    "candidate_id",
    "action_statement",
    "expected_target_effect",
    "deadline_or_window",
    "downside",
    "reversibility",
)
CANDIDATE_LIST_FIELDS = (
    "depends_on",
    "unlocks",
    "substitutes_for",
    "evidence_refs",
    "assumption_refs",
)
FORBIDDEN_CANDIDATE_FIELDS = {
    "candidate_role",
    "dependency_or_bundle_role",
    "hard_gate",
    "threshold_essential",
    "enabler_or_bottleneck",
    "value_expanding",
    "maintenance_or_option",
    "defer_or_stop",
    "priority",
    "priority_score",
    "roi_score",
}

QUANTITY_KINDS = {"exact", "bounded", "ordinal", "indivisible"}
FEASIBILITY = {"feasible", "conditional", "infeasible", "unclear"}
CANDIDATE_ROLES = {
    "hard_gate",
    "threshold_essential",
    "enabler_or_bottleneck",
    "value_expanding",
    "maintenance_or_option",
    "defer_or_stop",
    "unclear",
}
CONTRACTION_RESULTS = {
    "retained",
    "capped",
    "downgraded",
    "substituted",
    "removed",
    "unclear",
}
ALLOCATION_POSTURES = {"floor", "maintenance", "candidate", "defer", "stop"}
ALLOCATION_OUTCOMES = {"allocate", "conditional", "infeasible", "blocked"}
RECONCILIATION_OUTCOMES = ALLOCATION_OUTCOMES | {"request_missing_context"}
AUTHORIZATION_HORIZONS = {
    "one_action",
    "one_tranche",
    "until_named_checkpoint",
    "bounded_decision_window",
}
LITE_AUTHORIZATION_HORIZONS = {
    "one_action",
    "one_tranche",
    "until_named_checkpoint",
}
COVERAGE_OUTCOMES = {
    "packet_ready",
    "packet_ready_with_warning",
    "packet_incomplete",
}
FINALIZATION_STATUSES = {"pending", "finalized", "conditional", "blocked"}

STATE_ITEM_KIND_BY_COLLECTION = {
    "switching_costs": "switching_cost",
    "reusable_assets": "reusable_asset",
    "remaining_costs": "remaining_cost",
    "historical_spend": "sunk_cost",
    "commitments": "current_commitment",
}
STATE_CONSIDERATION_KINDS = {
    "active_path_identity",
    "switching_cost",
    "reusable_asset",
    "remaining_cost",
    "current_commitment",
    "authority_boundary",
    "sunk_cost_rejected",
    "none",
}
STATE_REF_KINDS_BY_CONSIDERATION = {
    "active_path_identity": {"active_candidate"},
    "switching_cost": {"switching_cost"},
    "reusable_asset": {"reusable_asset"},
    "remaining_cost": {"remaining_cost"},
    "current_commitment": {"current_commitment"},
    "authority_boundary": {"current_commitment"},
    "sunk_cost_rejected": {"sunk_cost"},
    "none": set(),
}

COMPARISON_FIELDS = (
    "allocation_outcome",
    "allocation_ledger",
    "next_tranche",
    "investment_ceiling",
    "authorization_horizon",
    "reserve",
)

OVERRIDE_FIELDS = (
    "override_reason",
    "approved_by",
    "risk_acceptance_scope",
    "expiry",
)


def is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_string_list(value: Any) -> bool:
    return isinstance(value, list) and all(is_non_empty_string(item) for item in value)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _positive_number(value: Any) -> bool:
    return is_number(value) and value > 0


def validate_quantity(value: Any, path: str, findings: list[str]) -> None:
    if not isinstance(value, dict):
        findings.append(f"{path} must be a quantity object")
        return
    kind = value.get("quantity_kind")
    if kind not in QUANTITY_KINDS:
        findings.append(
            f"{path}.quantity_kind must be one of: {', '.join(sorted(QUANTITY_KINDS))}"
        )
        return
    allowed_by_kind = {
        "exact": {"quantity_kind", "amount", "unit"},
        "bounded": {"quantity_kind", "lower_bound", "upper_bound", "unit"},
        "ordinal": {"quantity_kind", "ordinal", "unit"},
        "indivisible": {"quantity_kind", "block", "unit"},
    }
    unexpected = sorted(set(value) - allowed_by_kind[kind])
    if unexpected:
        findings.append(f"{path} contains unsupported fields for {kind}: {unexpected}")
    if kind == "exact":
        if not _positive_number(value.get("amount")):
            findings.append(f"{path}.amount must be a positive number for exact quantity")
        if not is_non_empty_string(value.get("unit")):
            findings.append(f"{path}.unit must be a non-empty string for exact quantity")
    elif kind == "bounded":
        lower, upper = value.get("lower_bound"), value.get("upper_bound")
        if not is_number(lower) or lower < 0:
            findings.append(f"{path}.lower_bound must be a non-negative number")
        if not _positive_number(upper):
            findings.append(f"{path}.upper_bound must be a positive number")
        if is_number(lower) and is_number(upper) and lower > upper:
            findings.append(f"{path}.lower_bound must not exceed upper_bound")
        if not is_non_empty_string(value.get("unit")):
            findings.append(f"{path}.unit must be a non-empty string for bounded quantity")
    elif kind == "ordinal":
        if not is_non_empty_string(value.get("ordinal")):
            findings.append(f"{path}.ordinal must be a non-empty string")
        unit = value.get("unit")
        if unit is not None and not is_non_empty_string(unit):
            findings.append(f"{path}.unit must be omitted or a non-empty string")
    else:
        if not is_non_empty_string(value.get("block")):
            findings.append(f"{path}.block must be a non-empty string")
        unit = value.get("unit")
        if unit is not None and not is_non_empty_string(unit):
            findings.append(f"{path}.unit must be omitted or a non-empty string")


def quantity_schema() -> dict[str, Any]:
    return {
        "oneOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["quantity_kind", "amount", "unit"],
                "properties": {
                    "quantity_kind": {"const": "exact"},
                    "amount": {"type": "number", "exclusiveMinimum": 0},
                    "unit": {"type": "string", "minLength": 1},
                },
            },
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["quantity_kind", "lower_bound", "upper_bound", "unit"],
                "properties": {
                    "quantity_kind": {"const": "bounded"},
                    "lower_bound": {"type": "number", "minimum": 0},
                    "upper_bound": {"type": "number", "exclusiveMinimum": 0},
                    "unit": {"type": "string", "minLength": 1},
                },
            },
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["quantity_kind", "ordinal"],
                "properties": {
                    "quantity_kind": {"const": "ordinal"},
                    "ordinal": {"type": "string", "minLength": 1},
                    "unit": {"type": "string", "minLength": 1},
                },
            },
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["quantity_kind", "block"],
                "properties": {
                    "quantity_kind": {"const": "indivisible"},
                    "block": {"type": "string", "minLength": 1},
                    "unit": {"type": "string", "minLength": 1},
                },
            },
        ]
    }


def normalize_quantity(value: dict[str, Any]) -> dict[str, Any]:
    kind = str(value.get("quantity_kind"))
    if kind == "exact":
        return {
            "quantity_kind": kind,
            "amount": value.get("amount"),
            "unit": value.get("unit"),
        }
    if kind == "bounded":
        return {
            "quantity_kind": kind,
            "lower_bound": value.get("lower_bound"),
            "upper_bound": value.get("upper_bound"),
            "unit": value.get("unit"),
        }
    if kind == "ordinal":
        result = {"quantity_kind": kind, "ordinal": value.get("ordinal")}
        if value.get("unit") is not None:
            result["unit"] = value.get("unit")
        return result
    result = {"quantity_kind": kind, "block": value.get("block")}
    if value.get("unit") is not None:
        result["unit"] = value.get("unit")
    return result


def resource_allocation_schema(resource_ids: Iterable[str], *, min_items: int = 0) -> dict[str, Any]:
    return {
        "type": "array",
        "minItems": min_items,
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": ["resource_id", "quantity"],
            "properties": {
                "resource_id": {"type": "string", "enum": sorted(resource_ids)},
                "quantity": quantity_schema(),
            },
        },
    }


def quantity_unit(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    unit = value.get("unit")
    return str(unit) if is_non_empty_string(unit) else None


def resource_units(resource_pools: Iterable[dict[str, Any]]) -> dict[str, str | None]:
    return {
        str(pool["resource_id"]): quantity_unit(pool.get("capacity"))
        for pool in resource_pools
        if isinstance(pool, dict) and "resource_id" in pool
    }


def validate_resource_allocations(
    value: Any,
    path: str,
    *,
    allowed_resource_ids: set[str],
    findings: list[str],
    require_non_empty: bool = False,
    expected_units: dict[str, str | None] | None = None,
) -> None:
    if not isinstance(value, list):
        findings.append(f"{path} must be a list")
        return
    if require_non_empty and not value:
        findings.append(f"{path} must not be empty")
    seen: set[str] = set()
    for index, item in enumerate(value):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            findings.append(f"{item_path} must be an object")
            continue
        resource_id = item.get("resource_id")
        if resource_id not in allowed_resource_ids:
            findings.append(f"{item_path}.resource_id must reference a declared resource pool")
        elif resource_id in seen:
            findings.append(f"{path} contains duplicate resource_id: {resource_id}")
        else:
            seen.add(str(resource_id))
        quantity = item.get("quantity")
        validate_quantity(quantity, f"{item_path}.quantity", findings)
        if resource_id in allowed_resource_ids and expected_units is not None:
            expected_unit = expected_units.get(str(resource_id))
            actual_unit = quantity_unit(quantity)
            if expected_unit is not None and actual_unit != expected_unit:
                findings.append(
                    f"{item_path}.quantity.unit must match resource pool unit {expected_unit!r}"
                )


def normalize_resource_allocations(values: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        (
            {
                "resource_id": item.get("resource_id"),
                "quantity": normalize_quantity(item.get("quantity", {})),
            }
            for item in values
        ),
        key=lambda item: str(item["resource_id"]),
    )


def validate_override_record(value: Any, path: str, findings: list[str]) -> None:
    if not isinstance(value, dict):
        findings.append(f"{path} must be an object")
        return
    unexpected = sorted(set(value) - set(OVERRIDE_FIELDS))
    if unexpected:
        findings.append(f"{path} contains unsupported fields: {unexpected}")
    for field in OVERRIDE_FIELDS:
        if not is_non_empty_string(value.get(field)):
            findings.append(f"{path}.{field} must be a non-empty string")


def override_is_present(data: dict[str, Any], key: str) -> bool:
    return isinstance(data.get("overrides"), dict) and isinstance(data["overrides"].get(key), dict)


def selected_mode(data: dict[str, Any]) -> str:
    requested = str(data.get("mode", "auto"))
    if requested == "full":
        return "full"
    if requested == "lite":
        return "lite"
    return "full" if data.get("escalation_signals") else "lite"


def selected_view_plan(data: dict[str, Any], mode: str) -> tuple[str, list[str]]:
    requested = str(data.get("view_plan", "auto"))
    default = "dual_view" if mode == "full" or data.get("contamination_signals") else "situated_only"
    plan = requested if requested in {"situated_only", "dual_view"} else default
    warnings: list[str] = []
    if plan != default:
        warnings.append(f"governed view-plan override: {default} -> {plan}")
    return plan, warnings


def selected_coverage_plan(data: dict[str, Any], mode: str) -> tuple[str, list[str]]:
    requested = str(data.get("coverage_review", "auto"))
    default = (
        "required"
        if data.get("coverage_signals") or (mode == "full" and data.get("known_omissions"))
        else "skip"
    )
    plan = requested if requested in {"required", "skip"} else default
    warnings: list[str] = []
    if plan != default:
        warnings.append(f"governed coverage override: {default} -> {plan}")
    return plan, warnings


def initial_statuses(view_plan: str, coverage_plan: str) -> dict[str, str]:
    return {
        "coverage": "pending" if coverage_plan == "required" else "not_required",
        "challenge": "pending" if view_plan == "dual_view" else "not_required",
        "situated": "pending",
        "comparison": "pending" if view_plan == "dual_view" else "not_required",
        "reconciliation": "not_required",
        "finalization": "pending",
    }


def finalization_status_for_outcome(outcome: str) -> str:
    mapping = {
        "allocate": "finalized",
        "conditional": "conditional",
        "infeasible": "finalized",
        "blocked": "blocked",
        "request_missing_context": "blocked",
    }
    if outcome not in mapping:
        raise ValueError(f"unsupported allocation outcome: {outcome}")
    return mapping[outcome]


def outcome_authorizes_now(outcome: str) -> bool:
    return outcome == "allocate"
