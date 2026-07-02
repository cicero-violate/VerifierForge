"""Counterexample extraction from verifier results."""

from __future__ import annotations

from .contracts import Counterexample, VerifierResult, stable_id


def extract_counterexamples(verifier_result: VerifierResult) -> tuple[Counterexample, ...]:
    """Convert verifier failures into typed counterexample objects."""

    counterexamples: list[Counterexample] = []
    for result in verifier_result.obligation_results:
        for failure in result.failures:
            expected = bool(failure["expected"])
            observed = bool(failure["observed"])
            kind = "false_negative" if expected and not observed else "false_positive"
            value = int(failure["value"])
            variable = str(failure["variable"])
            hypothesis_id = str(failure["hypothesis_id"])
            message = (
                f"{kind}: {variable}={value} expected {expected} "
                f"but hypothesis observed {observed}."
            )
            payload = {
                "kind": kind,
                "obligation_id": result.obligation_id,
                "variable": variable,
                "value": value,
                "expected": expected,
                "observed": observed,
                "hypothesis_id": hypothesis_id,
            }
            counterexamples.append(
                Counterexample(
                    id=stable_id("counterexample", payload),
                    kind=kind,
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
