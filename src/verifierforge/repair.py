"""Repair obligation creation and deterministic repair."""

from __future__ import annotations

from .contracts import (
    Counterexample,
    DomainProblem,
    GraphDelta,
    IntegerRangeHypothesis,
    RepairObligation,
    RepairResult,
    stable_id,
)


def build_repair_obligation(
    hypothesis: IntegerRangeHypothesis,
    counterexamples: tuple[Counterexample, ...],
    delta: GraphDelta,
) -> RepairObligation:
    """Create one repair task from typed counterexamples."""

    false_negatives = [item.value for item in counterexamples if item.kind == "false_negative"]
    false_positives = [item.value for item in counterexamples if item.kind == "false_positive"]
    payload = {
        "graph_delta_id": delta.id,
        "false_negative_values": false_negatives,
        "false_positive_values": false_positives,
        "current_lower": hypothesis.lower,
        "current_upper": hypothesis.upper,
    }
    return RepairObligation(
        id=stable_id("repair_obligation", {"hypothesis_id": hypothesis.id, **payload}),
        kind="integer_interval_repair",
        description="Adjust the interval so valid values are covered and invalid values are rejected.",
        hypothesis_id=hypothesis.id,
        counterexample_ids=tuple(item.id for item in counterexamples),
        payload=payload,
    )


def repair(
    problem: DomainProblem,
    hypothesis: IntegerRangeHypothesis,
    repair_obligation: RepairObligation,
) -> RepairResult:
    """Repair a range hypothesis against the finite problem contract.

    The minimal interval representation can exactly express contiguous valid
    ranges.  For non-contiguous valid sets the repaired interval may still fail
    soundness; the verifier will prevent promotion.
    """

    repaired = IntegerRangeHypothesis(
        name=f"{hypothesis.name}.repaired",
        variable=hypothesis.variable,
        lower=problem.true_lower,
        upper=problem.true_upper,
        metadata={
            **dict(hypothesis.metadata),
            "repaired_from": hypothesis.id,
            "repair_obligation_id": repair_obligation.id,
        },
    )
    return RepairResult(
        original=hypothesis,
        repaired=repaired,
        obligation=repair_obligation,
        changed=(hypothesis.lower, hypothesis.upper) != (repaired.lower, repaired.upper),
    )
