from __future__ import annotations

import json

from verifierforge import DomainProblem, ReasoningGraph, closure_step, propose_hypothesis


def test_one_verified_closure_repairs_false_negative() -> None:
    problem = DomainProblem(
        name="ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=-2,
        universe_max=12,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=8, name="too_narrow")

    result = closure_step(problem, hypothesis, ReasoningGraph())

    assert result.verifier_before.status == "fail"
    assert result.counterexamples
    assert any(item.kind == "false_negative" for item in result.counterexamples)
    assert result.repair_result.repaired.lower == 0
    assert result.repair_result.repaired.upper == 10
    assert result.receipt.status_after == "pass"
    assert result.receipt.promoted is True
    assert result.training_row.metadata["usable_for_training"] is True
    assert result.graph_after.nodes[result.receipt.id]["type"] == "Receipt"
    json.loads(result.training_row.to_json())


def test_one_verified_closure_repairs_false_positive() -> None:
    problem = DomainProblem(
        name="ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=-2,
        universe_max=12,
    )
    hypothesis = propose_hypothesis(problem, lower=-1, upper=10, name="too_wide")

    result = closure_step(problem, hypothesis)

    assert result.verifier_before.status == "fail"
    assert any(item.kind == "false_positive" for item in result.counterexamples)
    assert result.repair_result.repaired.lower == 0
    assert result.repair_result.repaired.upper == 10
    assert result.receipt.status_after == "pass"
    assert result.receipt.promoted is True


def test_non_contiguous_problem_does_not_promote_interval_repair() -> None:
    problem = DomainProblem(
        name="even_small",
        variable="x",
        valid_values=(0, 2, 4),
        universe_min=0,
        universe_max=4,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=2, name="non_contiguous_bad")

    result = closure_step(problem, hypothesis)

    assert result.receipt.status_after == "fail"
    assert result.receipt.promoted is False
    assert result.training_row.metadata["usable_for_training"] is False
