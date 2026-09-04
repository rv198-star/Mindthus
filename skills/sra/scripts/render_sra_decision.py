#!/usr/bin/env python3
"""Render a finalized SRA decision without recomputing allocation semantics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from sra_runtime import FINAL_DECISION_SCHEMA, SraRuntimeError, load_json, run_check


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a finalized SRA decision.")
    parser.add_argument("--dir", required=True, help="Finalized SRA run directory.")
    parser.add_argument("--language", choices=("zh", "en"), default="zh")
    parser.add_argument("--output", help="Optional Markdown output path.")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def _raw_input(run_dir: Path) -> dict[str, Any]:
    raw = load_json(run_dir / "raw-input.json")
    if not isinstance(raw, dict):
        raise SraRuntimeError("raw-input.json must contain an object")
    return raw


def _candidate_labels(raw: dict[str, Any]) -> dict[str, str]:
    return {
        str(item["candidate_id"]): str(item.get("action_statement", item["candidate_id"]))
        for item in raw.get("candidates", [])
        if isinstance(item, dict) and "candidate_id" in item
    }


def _resource_labels(raw: dict[str, Any]) -> dict[str, str]:
    frame = raw.get("allocation_frame", {})
    return {
        str(item["resource_id"]): str(item.get("label", item["resource_id"]))
        for item in frame.get("resource_pools", [])
        if isinstance(item, dict) and "resource_id" in item
    }


def _candidate_label(value: Any, labels: dict[str, str], language: str) -> str:
    text = str(value)
    if text == "none":
        return "无" if language == "zh" else "none"
    if text == "reserve":
        return "保留资源" if language == "zh" else "reserve"
    return labels.get(text, text)


def _number(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _quantity_text(quantity: Any, language: str) -> str:
    if not isinstance(quantity, dict):
        return "未记录" if language == "zh" else "not recorded"
    kind = quantity.get("quantity_kind")
    unit = quantity.get("unit")
    if kind == "exact":
        return f"{_number(quantity.get('amount'))} {unit}"
    if kind == "bounded":
        separator = "–"
        return (
            f"{_number(quantity.get('lower_bound'))}{separator}"
            f"{_number(quantity.get('upper_bound'))} {unit}"
        )
    if kind == "ordinal":
        suffix = f" {unit}" if unit else ""
        return f"{quantity.get('ordinal')}{suffix}"
    if kind == "indivisible":
        suffix = f" {unit}" if unit else ""
        return f"{quantity.get('block')}{suffix}"
    return "未记录" if language == "zh" else "not recorded"


def _allocations_text(
    allocations: Any,
    resource_labels: dict[str, str],
    language: str,
    *,
    empty: str,
) -> str:
    if not isinstance(allocations, list) or not allocations:
        return empty
    parts = []
    for item in allocations:
        if not isinstance(item, dict):
            continue
        resource_id = str(item.get("resource_id", ""))
        label = resource_labels.get(resource_id, resource_id)
        parts.append(f"{label}: {_quantity_text(item.get('quantity'), language)}")
    separator = "；" if language == "zh" else "; "
    return separator.join(parts) if parts else empty


def _ledger_rows(decision: dict[str, Any], postures: set[str] | None = None) -> list[dict[str, Any]]:
    rows = [item for item in decision.get("allocation_ledger", []) if isinstance(item, dict)]
    if postures is not None:
        rows = [item for item in rows if item.get("posture") in postures]
    return rows


def _ledger_text(
    decision: dict[str, Any],
    candidate_labels: dict[str, str],
    resource_labels: dict[str, str],
    language: str,
    *,
    postures: set[str] | None = None,
    require_allocation: bool = False,
    empty: str,
) -> str:
    rows = _ledger_rows(decision, postures)
    if require_allocation:
        rows = [item for item in rows if item.get("current_allocations")]
    parts = []
    for item in rows:
        candidate_id = item.get("candidate_id", item.get("challenge_id", "none"))
        label = _candidate_label(candidate_id, candidate_labels, language)
        allocation_text = _allocations_text(
            item.get("current_allocations"),
            resource_labels,
            language,
            empty="零" if language == "zh" else "zero",
        )
        posture = str(item.get("posture", ""))
        parts.append(f"{label} [{posture}] — {allocation_text}")
    separator = "；" if language == "zh" else "; "
    return separator.join(parts) if parts else empty


def _items(values: Any, empty: str) -> str:
    if not isinstance(values, list) or not values:
        return empty
    return "；".join(str(item) for item in values)


def _render_zh(
    final: dict[str, Any],
    candidate_labels: dict[str, str],
    resource_labels: dict[str, str],
) -> str:
    decision = final["decision"]
    next_tranche = decision.get("next_tranche", {})
    target_id = next_tranche.get("target_id", "none")
    reserve = decision.get("reserve", {})
    reserve_text = "无"
    if reserve.get("status") == "reserved":
        reserve_text = (
            f"{_allocations_text(reserve.get('resource_allocations'), resource_labels, 'zh', empty='无')}；"
            f"{reserve.get('reason')}；释放条件：{reserve.get('release_trigger')}；"
            f"复核：{reserve.get('review_time')}"
        )
    start_condition = next_tranche.get("start_condition") or "可立即开始"
    return "\n".join(
        [
            f"# SRA 决策：{decision.get('allocation_outcome', '未记录')}",
            "",
            f"- 运行状态：{final.get('finalization_status', '未记录')}",
            f"- 当前底座：{_ledger_text(decision, candidate_labels, resource_labels, 'zh', require_allocation=True, empty='无')}",
            f"- 下一投入对象：{_candidate_label(target_id, candidate_labels, 'zh')}",
            f"- 下一投入批次：{_allocations_text(next_tranche.get('resource_allocations'), resource_labels, 'zh', empty='无')}",
            f"- 完成信号：{next_tranche.get('completion_signal', '未记录')}",
            f"- 启动条件：{start_condition}",
            f"- 判断理由：{next_tranche.get('reason', '未记录')}",
            f"- 投入上限：{_allocations_text(decision.get('investment_ceiling'), resource_labels, 'zh', empty='无')}",
            f"- 授权边界：{decision.get('authorization_horizon', '未记录')}",
            f"- 最低维护：{_ledger_text(decision, candidate_labels, resource_labels, 'zh', postures={'maintenance'}, empty='无')}",
            f"- 机动资源：{reserve_text}",
            f"- 明确延后：{_ledger_text(decision, candidate_labels, resource_labels, 'zh', postures={'defer'}, empty='无')}",
            f"- 明确停止：{_ledger_text(decision, candidate_labels, resource_labels, 'zh', postures={'stop'}, empty='无')}",
            f"- 重排触发：{_items(decision.get('rerank_triggers'), '未记录')}",
            f"- 缺失信息：{_items(decision.get('missing_information'), '无')}",
            f"- 最终来源：{final.get('final_source', '未记录')}",
            f"- 判断视角：{final.get('view_plan', '未记录')}",
            f"- 上下文边界：{final.get('observed_context_boundary', '未记录')}",
            f"- 证据上限：{decision.get('claim_ceiling', '未记录')}",
            "",
        ]
    )


def _render_en(
    final: dict[str, Any],
    candidate_labels: dict[str, str],
    resource_labels: dict[str, str],
) -> str:
    decision = final["decision"]
    next_tranche = decision.get("next_tranche", {})
    target_id = next_tranche.get("target_id", "none")
    reserve = decision.get("reserve", {})
    reserve_text = "none"
    if reserve.get("status") == "reserved":
        reserve_text = (
            f"{_allocations_text(reserve.get('resource_allocations'), resource_labels, 'en', empty='none')}; "
            f"{reserve.get('reason')}; release: {reserve.get('release_trigger')}; "
            f"review: {reserve.get('review_time')}"
        )
    start_condition = next_tranche.get("start_condition") or "may start now"
    return "\n".join(
        [
            f"# SRA Decision: {decision.get('allocation_outcome', 'not recorded')}",
            "",
            f"- Runtime status: {final.get('finalization_status', 'not recorded')}",
            f"- Current floor: {_ledger_text(decision, candidate_labels, resource_labels, 'en', require_allocation=True, empty='none')}",
            f"- Next target: {_candidate_label(target_id, candidate_labels, 'en')}",
            f"- Next tranche: {_allocations_text(next_tranche.get('resource_allocations'), resource_labels, 'en', empty='none')}",
            f"- Completion signal: {next_tranche.get('completion_signal', 'not recorded')}",
            f"- Start condition: {start_condition}",
            f"- Why: {next_tranche.get('reason', 'not recorded')}",
            f"- Investment ceiling: {_allocations_text(decision.get('investment_ceiling'), resource_labels, 'en', empty='none')}",
            f"- Authorization horizon: {decision.get('authorization_horizon', 'not recorded')}",
            f"- Maintenance: {_ledger_text(decision, candidate_labels, resource_labels, 'en', postures={'maintenance'}, empty='none')}",
            f"- Reserve: {reserve_text}",
            f"- Defer: {_ledger_text(decision, candidate_labels, resource_labels, 'en', postures={'defer'}, empty='none')}",
            f"- Stop: {_ledger_text(decision, candidate_labels, resource_labels, 'en', postures={'stop'}, empty='none')}",
            f"- Rerank triggers: {_items(decision.get('rerank_triggers'), 'not recorded')}",
            f"- Missing information: {_items(decision.get('missing_information'), 'none')}",
            f"- Final source: {final.get('final_source', 'not recorded')}",
            f"- View plan: {final.get('view_plan', 'not recorded')}",
            f"- Context boundary: {final.get('observed_context_boundary', 'not recorded')}",
            f"- Claim ceiling: {decision.get('claim_ceiling', 'not recorded')}",
            "",
        ]
    )


def render(run_dir: Path, language: str) -> tuple[dict[str, Any], str]:
    report = run_check(run_dir)
    blocking = [
        item["message"]
        for item in report.get("findings", [])
        if item.get("severity") == "block"
    ]
    if blocking:
        raise SraRuntimeError("run integrity failed: " + "; ".join(blocking))
    final_path = run_dir / "final-decision.json"
    if not final_path.is_file():
        raise SraRuntimeError(f"final decision does not exist: {final_path}")
    final = load_json(final_path)
    if not isinstance(final, dict) or final.get("schema_version") != FINAL_DECISION_SCHEMA:
        raise SraRuntimeError(f"invalid finalized decision: {final_path}")
    if not isinstance(final.get("decision"), dict):
        raise SraRuntimeError("final decision has no decision object")
    raw = _raw_input(run_dir)
    candidate_labels = _candidate_labels(raw)
    resource_labels = _resource_labels(raw)
    text = (
        _render_zh(final, candidate_labels, resource_labels)
        if language == "zh"
        else _render_en(final, candidate_labels, resource_labels)
    )
    return final, text


def main() -> int:
    args = parse_args()
    try:
        final, text = render(Path(args.dir), args.language)
    except SraRuntimeError as exc:
        print(f"BLOCK: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(final, ensure_ascii=False, indent=2))
    elif args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text, encoding="utf-8")
        print(f"rendered: {output_path}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
