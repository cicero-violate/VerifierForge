"""Finite verifier for integer-range obligations."""

from __future__ import annotations

from .contracts import ObligationResult, ProofObligation, VerifierResult


def verify(
    obligations: tuple[ProofObligation, ...],
    *,
    verifier: str = "finite_integer_range",
) -> VerifierResult:
    """Check obligations and emit structured failures.

    ``coverage`` expects all listed values to be accepted.
    ``soundness`` expects all listed values to be rejected.
    """

    results: list[ObligationResult] = []
    for obligation in obligations:
        failures: list[dict[str, object]] = []
        expected = obligation.kind == "coverage"
        for value in obligation.values:
            observed = obligation.hypothesis.contains(value)
            if observed != expected:
                failures.append(
                    {
                        "variable": obligation.hypothesis.variable,
                        "value": value,
                        "expected": expected,
                        "observed": observed,
                        "hypothesis_id": obligation.hypothesis.id,
                        "hypothesis_expression": obligation.hypothesis.expression(),
                    }
                )
        results.append(
            ObligationResult(
                obligation_id=obligation.id,
                kind=obligation.kind,
                status="fail" if failures else "pass",
                checked_values=len(obligation.values),
                failures=tuple(failures),
            )
        )

    status = "fail" if any(result.status == "fail" for result in results) else "pass"
    return VerifierResult(
        verifier=verifier,
        status=status,
        obligation_results=tuple(results),
        metadata={"obligation_count": len(results)},
    )
