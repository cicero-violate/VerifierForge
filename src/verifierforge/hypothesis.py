"""Hypothesis construction and normalization."""

from __future__ import annotations

from .contracts import DomainProblem, IntegerRangeHypothesis


def propose_hypothesis(
    problem: DomainProblem,
    *,
    lower: int | None = None,
    upper: int | None = None,
    name: str | None = None,
) -> IntegerRangeHypothesis:
    """Create an integer-range hypothesis for ``problem``.

    Defaults intentionally produce the tight true interval for convenience;
    tests/examples pass deliberately imperfect bounds to exercise repair.
    """

    return IntegerRangeHypothesis(
        name=name or f"{problem.name}.hypothesis",
        variable=problem.variable,
        lower=problem.true_lower if lower is None else lower,
        upper=problem.true_upper if upper is None else upper,
        metadata={"problem_id": problem.id},
    )


def normalize_hypothesis(hypothesis: IntegerRangeHypothesis) -> IntegerRangeHypothesis:
    """Return a canonical hypothesis object.

    The current representation is already canonical once bounds are ordered.
    This function exists as a stable boundary for future parser-based inputs.
    """

    return IntegerRangeHypothesis(
        name=hypothesis.name,
        variable=hypothesis.variable,
        lower=int(hypothesis.lower),
        upper=int(hypothesis.upper),
        metadata=dict(hypothesis.metadata),
    )
