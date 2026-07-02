"""Run the first VerifierForge closure loop.

This example is intentionally pure Python.  It models the same contract a Z3
backend would satisfy: produce structured pass/fail verifier output and typed
counterexamples.
"""

from __future__ import annotations

import json

from verifierforge import DomainProblem, ReasoningGraph, closure_step, propose_hypothesis
from verifierforge.contracts import to_jsonable


def main() -> None:
    problem = DomainProblem(
        name="ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=-2,
        universe_max=12,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=8, name="too_narrow")
    result = closure_step(problem, hypothesis, ReasoningGraph())

    print(json.dumps(
        {
            "before": hypothesis.expression(),
            "before_status": result.verifier_before.status,
            "counterexamples": to_jsonable(result.counterexamples),
            "after": result.repair_result.repaired.expression(),
            "after_status": result.receipt.status_after,
            "promoted": result.receipt.promoted,
            "training_row": to_jsonable(result.training_row),
        },
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
