"""Validation gates for closure traces.

A closure trace is useful only if it is structurally valid.  These gates do not
prove the domain theorem; the verifier does that.  They prove the trace is safe
to promote/export as a training artifact.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from .closure import ClosureResult
from .contracts import GraphDelta, Receipt, TrainingRow, stable_id, stable_json, to_jsonable

IssueSeverity = Literal["error", "warning"]


@dataclass(frozen=True)
class ValidationIssue:
    """One structural validation issue."""

    code: str
    message: str
    severity: IssueSeverity = "error"
    path: str = ""


@dataclass(frozen=True)
class GateReport:
    """Validation result for a closure trace."""

    id: str
    accepted: bool
    promotable: bool
    issues: tuple[ValidationIssue, ...]
    metadata: dict[str, Any]

    def to_json(self) -> str:
        return stable_json(self)


def _issue(code: str, message: str, *, path: str = "", severity: IssueSeverity = "error") -> ValidationIssue:
    return ValidationIssue(code=code, message=message, path=path, severity=severity)


def validate_graph_delta(delta: GraphDelta) -> tuple[ValidationIssue, ...]:
    """Validate graph-delta shape and edge references."""

    issues: list[ValidationIssue] = []
    if not delta.id:
        issues.append(_issue("graph_delta.missing_id", "graph delta id is empty", path="graph_delta.id"))
    if not delta.nodes:
        issues.append(_issue("graph_delta.no_nodes", "graph delta must contain at least one node", path="graph_delta.nodes"))

    node_ids: set[str] = set()
    for index, node in enumerate(delta.nodes):
        node_id = node.get("id")
        node_type = node.get("type")
        if not isinstance(node_id, str) or not node_id:
            issues.append(_issue("graph_delta.node_missing_id", "node id must be a non-empty string", path=f"graph_delta.nodes[{index}].id"))
            continue
        if node_id in node_ids:
            issues.append(_issue("graph_delta.duplicate_node", f"duplicate node id: {node_id}", path=f"graph_delta.nodes[{index}].id"))
        node_ids.add(node_id)
        if not isinstance(node_type, str) or not node_type:
            issues.append(_issue("graph_delta.node_missing_type", "node type must be a non-empty string", path=f"graph_delta.nodes[{index}].type"))

    for index, edge in enumerate(delta.edges):
        source = edge.get("source")
        target = edge.get("target")
        edge_type = edge.get("type")
        if not isinstance(source, str) or not source:
            issues.append(_issue("graph_delta.edge_missing_source", "edge source must be a non-empty string", path=f"graph_delta.edges[{index}].source"))
        if not isinstance(target, str) or not target:
            issues.append(_issue("graph_delta.edge_missing_target", "edge target must be a non-empty string", path=f"graph_delta.edges[{index}].target"))
        if not isinstance(edge_type, str) or not edge_type:
            issues.append(_issue("graph_delta.edge_missing_type", "edge type must be a non-empty string", path=f"graph_delta.edges[{index}].type"))
        if isinstance(source, str) and source and source not in node_ids:
            issues.append(_issue("graph_delta.edge_source_external", f"edge source is not a delta node: {source}", path=f"graph_delta.edges[{index}].source", severity="warning"))
        if isinstance(target, str) and target and target not in node_ids:
            issues.append(_issue("graph_delta.edge_target_external", f"edge target is not a delta node: {target}", path=f"graph_delta.edges[{index}].target", severity="warning"))

    return tuple(issues)


def validate_receipt(receipt: Receipt) -> tuple[ValidationIssue, ...]:
    """Validate receipt promotion semantics."""

    issues: list[ValidationIssue] = []
    required_ids = {
        "id": receipt.id,
        "problem_id": receipt.problem_id,
        "hypothesis_before_id": receipt.hypothesis_before_id,
        "hypothesis_after_id": receipt.hypothesis_after_id,
        "verifier_before_id": receipt.verifier_before_id,
        "verifier_after_id": receipt.verifier_after_id,
        "graph_delta_id": receipt.graph_delta_id,
        "repair_obligation_id": receipt.repair_obligation_id,
    }
    for field_name, value in required_ids.items():
        if not value:
            issues.append(_issue("receipt.missing_id", f"receipt field {field_name} is empty", path=f"receipt.{field_name}"))

    if receipt.promoted and receipt.status_after != "pass":
        issues.append(_issue("receipt.promoted_without_pass", "receipt cannot be promoted unless status_after is pass", path="receipt.promoted"))
    if receipt.status_after == "fail" and receipt.promoted:
        issues.append(_issue("receipt.failed_but_promoted", "failed repair cannot be promoted", path="receipt.status_after"))
    return tuple(issues)


def validate_training_row(row: TrainingRow, receipt: Receipt) -> tuple[ValidationIssue, ...]:
    """Validate row/receipt alignment and JSONL serializability."""

    issues: list[ValidationIssue] = []
    if row.metadata.get("receipt_id") != receipt.id:
        issues.append(_issue("training_row.receipt_mismatch", "training row receipt_id does not match receipt", path="training_row.metadata.receipt_id"))
    if row.metadata.get("graph_delta_id") != receipt.graph_delta_id:
        issues.append(_issue("training_row.graph_delta_mismatch", "training row graph_delta_id does not match receipt", path="training_row.metadata.graph_delta_id"))
    if bool(row.metadata.get("usable_for_training")) != bool(receipt.promoted):
        issues.append(_issue("training_row.usable_mismatch", "usable_for_training must equal receipt.promoted", path="training_row.metadata.usable_for_training"))
    try:
        row.to_json()
    except TypeError as exc:  # pragma: no cover - defensive boundary
        issues.append(_issue("training_row.not_json_serializable", str(exc), path="training_row"))
    return tuple(issues)


def validate_closure_result(result: ClosureResult) -> GateReport:
    """Validate one full closure trace and return a promotion gate report."""

    issues: list[ValidationIssue] = []
    issues.extend(validate_graph_delta(result.graph_delta))
    issues.extend(validate_receipt(result.receipt))
    issues.extend(validate_training_row(result.training_row, result.receipt))

    if result.receipt.status_before != result.verifier_before.status:
        issues.append(_issue("closure.status_before_mismatch", "receipt status_before must match verifier_before status", path="receipt.status_before"))
    if result.receipt.graph_delta_id != result.graph_delta.id:
        issues.append(_issue("closure.graph_delta_mismatch", "receipt graph_delta_id must match graph delta", path="receipt.graph_delta_id"))
    if result.receipt.repair_obligation_id != result.repair_obligation.id:
        issues.append(_issue("closure.repair_obligation_mismatch", "receipt repair_obligation_id must match repair obligation", path="receipt.repair_obligation_id"))

    counterexample_ids = tuple(item.id for item in result.counterexamples)
    if result.repair_obligation.counterexample_ids != counterexample_ids:
        issues.append(_issue("closure.counterexample_id_mismatch", "repair obligation counterexample ids must match extracted counterexamples", path="repair_obligation.counterexample_ids"))

    delta_count = result.graph_delta.metadata.get("counterexample_count")
    if delta_count != len(result.counterexamples):
        issues.append(_issue("closure.counterexample_count_mismatch", "graph delta counterexample_count must match extracted counterexamples", path="graph_delta.metadata.counterexample_count"))

    if result.verifier_before.status == "fail" and not result.counterexamples:
        issues.append(_issue("closure.fail_without_counterexample", "failed verifier result must emit at least one counterexample", path="counterexamples"))
    if result.verifier_before.status == "pass" and result.counterexamples:
        issues.append(_issue("closure.pass_with_counterexample", "passing verifier result must not emit counterexamples", path="counterexamples"))

    if result.receipt.id not in result.graph_after.nodes:
        issues.append(_issue("closure.receipt_not_in_graph", "merged graph must contain receipt node", path="graph_after.nodes"))

    errors = tuple(issue for issue in issues if issue.severity == "error")
    accepted = not errors
    promotable = accepted and result.receipt.promoted and result.receipt.status_after == "pass"
    report_payload = {
        "receipt_id": result.receipt.id,
        "accepted": accepted,
        "promotable": promotable,
        "issue_codes": [issue.code for issue in issues],
    }
    return GateReport(
        id=stable_id("gate", report_payload),
        accepted=accepted,
        promotable=promotable,
        issues=tuple(issues),
        metadata={
            "receipt_id": result.receipt.id,
            "graph_delta_id": result.graph_delta.id,
            "issue_count": len(issues),
            "error_count": len(errors),
            "warning_count": len(issues) - len(errors),
        },
    )


def gate_summary(report: GateReport) -> dict[str, Any]:
    """Return a compact user/log-facing summary for a gate report."""

    return {
        "id": report.id,
        "accepted": report.accepted,
        "promotable": report.promotable,
        "metadata": dict(report.metadata),
        "issues": to_jsonable(report.issues),
    }


def validate_code_repair_result(result: Any) -> GateReport:
    """Validate a deterministic code repair closure trace."""

    issues: list[ValidationIssue] = []
    issues.extend(validate_graph_delta(result.verification_before.graph_delta))
    issues.extend(validate_receipt(result.receipt))
    issues.extend(validate_training_row(result.training_row, result.receipt))

    if result.receipt.status_before != result.verification_before.verifier_result.status:
        issues.append(_issue("code_repair.status_before_mismatch", "receipt status_before must match verifier_before", path="receipt.status_before"))
    if result.receipt.status_after != result.verification_after.verifier_result.status:
        issues.append(_issue("code_repair.status_after_mismatch", "receipt status_after must match verifier_after", path="receipt.status_after"))
    if result.receipt.hypothesis_before_id != result.hypothesis_before.id:
        issues.append(_issue("code_repair.before_id_mismatch", "receipt before id must match code hypothesis", path="receipt.hypothesis_before_id"))
    if result.receipt.hypothesis_after_id != result.hypothesis_after.id:
        issues.append(_issue("code_repair.after_id_mismatch", "receipt after id must match repaired code hypothesis", path="receipt.hypothesis_after_id"))
    if result.receipt.repair_obligation_id != result.repair_obligation.id:
        issues.append(_issue("code_repair.repair_obligation_mismatch", "receipt repair obligation id must match", path="receipt.repair_obligation_id"))
    if result.repair_obligation.counterexample_ids != tuple(item.id for item in result.verification_before.counterexamples):
        issues.append(_issue("code_repair.counterexample_id_mismatch", "repair obligation counterexamples must match verifier failures", path="repair_obligation.counterexample_ids"))
    if result.verification_before.verifier_result.status == "fail" and not result.verification_before.counterexamples:
        issues.append(_issue("code_repair.fail_without_counterexample", "failed code verifier output must emit counterexamples", path="verification_before.counterexamples"))
    if result.receipt.promoted and result.verification_after.verifier_result.status != "pass":
        issues.append(_issue("code_repair.promoted_without_after_pass", "code repair cannot promote unless repaired candidate passes", path="receipt.promoted"))

    errors = tuple(issue for issue in issues if issue.severity == "error")
    accepted = not errors
    promotable = accepted and result.receipt.promoted and result.receipt.status_after == "pass"
    report_payload = {
        "receipt_id": result.receipt.id,
        "accepted": accepted,
        "promotable": promotable,
        "issue_codes": [issue.code for issue in issues],
    }
    return GateReport(
        id=stable_id("gate", report_payload),
        accepted=accepted,
        promotable=promotable,
        issues=tuple(issues),
        metadata={
            "receipt_id": result.receipt.id,
            "graph_delta_id": result.receipt.graph_delta_id,
            "issue_count": len(issues),
            "error_count": len(errors),
            "warning_count": len(issues) - len(errors),
        },
    )
