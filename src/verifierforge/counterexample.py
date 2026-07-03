"""Counterexample extraction from verifier results."""

from __future__ import annotations

from typing import Any

from .contracts import Counterexample, VerifierResult, stable_id


def _infer_kind(expected: Any, observed: Any) -> str:
    if isinstance(expected, bool) and isinstance(observed, bool):
        return "false_negative" if expected and not observed else "false_positive"
    return "test_failure"


def extract_counterexamples(verifier_result: VerifierResult) -> tuple[Counterexample, ...]:
    """Convert verifier failures into typed counterexample objects."""

    counterexamples: list[Counterexample] = []
    for result in verifier_result.obligation_results:
        for failure in result.failures:
            expected = failure.get("expected")
            observed = failure.get("observed")
            kind = str(failure.get("kind") or _infer_kind(expected, observed))
            value = failure.get("value")
            variable = str(failure.get("variable", "unknown"))
            hypothesis_id = str(failure.get("hypothesis_id", "unknown"))
            message = str(
                failure.get(
                    "message",
                    f"{kind}: {variable}={value} expected {expected} but observed {observed}.",
                )
            )
            payload = {
                "kind": kind,
                "obligation_id": result.obligation_id,
                "variable": variable,
                "value": value,
                "expected": expected,
                "observed": observed,
                "hypothesis_id": hypothesis_id,
                "message": message,
            }
            counterexamples.append(
                Counterexample(
                    id=stable_id("counterexample", payload),
                    kind=kind,  # type: ignore[arg-type]
                    obligation_id=result.obligation_id,
                    variable=variable,
                    value=value,
                    expected=expected,
                    observed=observed,
                    hypothesis_id=hypothesis_id,
                    message=message,
                )
            )
    return tuple(counterexamples)
