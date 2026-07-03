"""Proof obligation decomposition."""

from __future__ import annotations

from .contracts import DomainProblem, IntegerRangeHypothesis, ProofObligation, stable_id


def decompose(problem: DomainProblem, hypothesis: IntegerRangeHypothesis) -> tuple[ProofObligation, ...]:
    """Split a range hypothesis into coverage and soundness obligations."""

    if problem.variable != hypothesis.variable:
        raise ValueError("problem and hypothesis variables must match")

    invalid_values = tuple(value for value in problem.universe_values if value not in problem.valid_set)
    spec = {
        "problem_id": problem.id,
        "variable": problem.variable,
        "spec_kind": "integer_interval" if problem.is_contiguous_interval else "finite_set",
        "valid_values": tuple(problem.valid_values),
        "valid_lower": problem.true_lower,
        "valid_upper": problem.true_upper,
        "universe_min": problem.universe_min,
        "universe_max": problem.universe_max,
    }

    coverage = ProofObligation(
        id=stable_id(
            "obligation",
            {
                "kind": "coverage",
                "problem_id": problem.id,
                "hypothesis_id": hypothesis.id,
            },
        ),
        kind="coverage",
        description="Every valid value must be accepted by the hypothesis interval.",
        hypothesis=hypothesis,
        values=tuple(problem.valid_values),
        spec=spec,
    )
    soundness = ProofObligation(
        id=stable_id(
            "obligation",
            {
                "kind": "soundness",
                "problem_id": problem.id,
                "hypothesis_id": hypothesis.id,
            },
        ),
        kind="soundness",
        description="Every invalid value in the finite universe must be rejected by the hypothesis interval.",
        hypothesis=hypothesis,
        values=invalid_values,
        spec=spec,
    )
    return (coverage, soundness)
