"""Training row emission for repair-operator learning."""

from __future__ import annotations

from .contracts import DomainProblem, IntegerRangeHypothesis, Receipt, TrainingRow, stable_id, to_jsonable


def emit_training_row(
    problem: DomainProblem,
    hypothesis_before: IntegerRangeHypothesis,
    receipt: Receipt,
) -> TrainingRow:
    """Create a JSONL-ready row from a verified closure receipt."""

    hypothesis_after = receipt.payload["hypothesis_after"]
    target = {
        "repaired_hypothesis": hypothesis_after,
        "promoted": receipt.promoted,
        "status_after": receipt.status_after,
    }
    row_input = {
        "problem": to_jsonable(problem),
        "hypothesis": to_jsonable(hypothesis_before),
        "verifier_before": receipt.payload["verifier_before"],
        "repair_obligation": receipt.payload["repair_obligation"],
    }
    return TrainingRow(
        id=stable_id("training_row", {"receipt_id": receipt.id, "task": "repair_operator"}),
        task="repair_operator",
        input=row_input,
        target=target,
        metadata={
            "receipt_id": receipt.id,
            "graph_delta_id": receipt.graph_delta_id,
            "usable_for_training": receipt.promoted,
        },
    )
