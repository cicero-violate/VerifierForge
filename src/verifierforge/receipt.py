"""Receipt emission for verified repairs."""

from __future__ import annotations

from .contracts import (
    DomainProblem,
    GraphDelta,
    IntegerRangeHypothesis,
    Receipt,
    RepairObligation,
    VerifierResult,
    stable_id,
    to_jsonable,
)
from .counterexample import extract_counterexamples
from .obligations import decompose
from .verifier import verify


def verify_repair(
    problem: DomainProblem,
    hypothesis_before: IntegerRangeHypothesis,
    hypothesis_after: IntegerRangeHypothesis,
    verifier_before: VerifierResult,
    graph_delta: GraphDelta,
    repair_obligation: RepairObligation,
    *,
    verifier_name: str = "finite_integer_range",
) -> Receipt:
    """Re-run verification after repair and emit an immutable receipt."""

    after_obligations = decompose(problem, hypothesis_after)
    verifier_after = verify(after_obligations, verifier=verifier_name)
    remaining_counterexamples = extract_counterexamples(verifier_after)
    promoted = verifier_after.status == "pass"
    payload = {
        "problem": to_jsonable(problem),
        "hypothesis_before": to_jsonable(hypothesis_before),
        "hypothesis_after": to_jsonable(hypothesis_after),
        "repair_obligation": to_jsonable(repair_obligation),
        "verifier_before": to_jsonable(verifier_before),
        "verifier_after": to_jsonable(verifier_after),
        "remaining_counterexamples": to_jsonable(remaining_counterexamples),
    }
    receipt_id = stable_id(
        "receipt",
        {
            "problem_id": problem.id,
            "before": hypothesis_before.id,
            "after": hypothesis_after.id,
            "verifier_before": verifier_before.id,
            "verifier_after": verifier_after.id,
            "graph_delta_id": graph_delta.id,
            "repair_obligation_id": repair_obligation.id,
        },
    )
    return Receipt(
        id=receipt_id,
        problem_id=problem.id,
        hypothesis_before_id=hypothesis_before.id,
        hypothesis_after_id=hypothesis_after.id,
        verifier_before_id=verifier_before.id,
        verifier_after_id=verifier_after.id,
        graph_delta_id=graph_delta.id,
        repair_obligation_id=repair_obligation.id,
        status_before=verifier_before.status,
        status_after=verifier_after.status,
        promoted=promoted,
        summary="repair verified" if promoted else "repair attempted but verifier still failed",
        payload=payload,
    )
