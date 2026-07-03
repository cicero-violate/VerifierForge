"""Training row emission for repair-operator learning."""

from __future__ import annotations

from typing import Any

from .contracts import (
    Counterexample,
    DomainProblem,
    GraphDelta,
    IntegerRangeHypothesis,
    Receipt,
    TrainingRow,
    VerifierResult,
    stable_id,
    to_jsonable,
)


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


def emit_code_training_row(
    problem: Any,
    hypothesis: Any,
    verifier_result: VerifierResult,
    counterexamples: tuple[Counterexample, ...],
    graph_delta: GraphDelta,
) -> TrainingRow:
    """Create a JSONL-ready row for executable-code repair learning.

    This is a failure/verification row, not a promoted repaired row.  The target
    is the verifier contract the next candidate must satisfy.
    """

    row_input = {
        "problem": to_jsonable(problem),
        "hypothesis": to_jsonable(hypothesis),
        "verifier_result": to_jsonable(verifier_result),
        "counterexamples": to_jsonable(counterexamples),
        "graph_delta": to_jsonable(graph_delta),
    }
    target = {
        "desired_status": "pass",
        "repair_goal": "modify candidate source so all pytest tests pass",
    }
    return TrainingRow(
        id=stable_id(
            "training_row",
            {
                "task": "code_repair_operator",
                "hypothesis_id": hypothesis.id,
                "verifier_result_id": verifier_result.id,
                "graph_delta_id": graph_delta.id,
            },
        ),
        task="code_repair_operator",
        input=row_input,
        target=target,
        metadata={
            "hypothesis_id": hypothesis.id,
            "graph_delta_id": graph_delta.id,
            "verifier_result_id": verifier_result.id,
            "usable_for_training": verifier_result.status == "fail" and bool(counterexamples),
        },
    )


def emit_code_repair_training_row(
    problem: Any,
    hypothesis_before: Any,
    hypothesis_after: Any,
    receipt: Receipt,
    repair_obligation: Any,
) -> TrainingRow:
    """Create a JSONL-ready row for verified code repair learning."""

    row_input = {
        "problem": to_jsonable(problem),
        "hypothesis_before": to_jsonable(hypothesis_before),
        "verifier_before": receipt.payload["verifier_before"],
        "counterexamples_before": receipt.payload["counterexamples_before"],
        "repair_obligation": to_jsonable(repair_obligation),
    }
    target = {
        "hypothesis_after": to_jsonable(hypothesis_after),
        "verifier_after": receipt.payload["verifier_after"],
        "promoted": receipt.promoted,
        "status_after": receipt.status_after,
    }
    return TrainingRow(
        id=stable_id("training_row", {"receipt_id": receipt.id, "task": "code_verified_repair_operator"}),
        task="code_verified_repair_operator",
        input=row_input,
        target=target,
        metadata={
            "receipt_id": receipt.id,
            "graph_delta_id": receipt.graph_delta_id,
            "repair_obligation_id": receipt.repair_obligation_id,
            "usable_for_training": receipt.promoted,
        },
    )
