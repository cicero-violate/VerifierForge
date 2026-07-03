"""Executable Python-code verification contracts.

This module keeps code verification inside the same VerifierForge shape:
code candidate -> pytest obligation -> verifier result -> typed counterexample.
It intentionally does not claim automatic code repair yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .contracts import (
    Counterexample,
    GraphDelta,
    ProofObligation,
    TrainingRow,
    VerifierResult,
    stable_id,
    to_jsonable,
)
from .counterexample import extract_counterexamples
from .graph_delta import build_graph_delta
from .training_row import emit_code_training_row
from .verifier import verify


@dataclass(frozen=True)
class PythonCodeHypothesis:
    """Candidate Python module source."""

    name: str
    module_name: str
    source: str
    metadata: dict[str, Any] | None = None

    @property
    def id(self) -> str:
        return stable_id("code_hypothesis", self)

    def expression(self) -> str:
        return f"python module {self.module_name}"


@dataclass(frozen=True)
class PytestCodeProblem:
    """Pytest specification for a Python code candidate."""

    name: str
    module_name: str
    test_source: str
    metadata: dict[str, Any] | None = None

    @property
    def id(self) -> str:
        return stable_id("code_problem", self)


@dataclass(frozen=True)
class CodeVerificationResult:
    """Verifier-only trace for executable code."""

    problem: PytestCodeProblem
    hypothesis: PythonCodeHypothesis
    obligation: ProofObligation
    verifier_result: VerifierResult
    counterexamples: tuple[Counterexample, ...]
    graph_delta: GraphDelta
    training_row: TrainingRow


def _validate_module_name(module_name: str) -> None:
    if not module_name.isidentifier():
        raise ValueError("module_name must be a valid Python identifier")


def build_pytest_obligation(problem: PytestCodeProblem, hypothesis: PythonCodeHypothesis) -> ProofObligation:
    """Build a pytest obligation for a code candidate."""

    _validate_module_name(problem.module_name)
    _validate_module_name(hypothesis.module_name)
    if problem.module_name != hypothesis.module_name:
        raise ValueError("problem and hypothesis module_name must match")

    spec = {
        "spec_kind": "pytest_code",
        "problem_id": problem.id,
        "module_name": problem.module_name,
        "source": hypothesis.source,
        "test_source": problem.test_source,
    }
    return ProofObligation(
        id=stable_id(
            "obligation",
            {
                "kind": "pytest",
                "problem_id": problem.id,
                "hypothesis_id": hypothesis.id,
            },
        ),
        kind="pytest",
        description="Candidate Python module must pass the supplied pytest tests.",
        hypothesis=hypothesis,  # type: ignore[arg-type]
        values=(),
        spec=spec,
    )


def verify_code_candidate(
    problem: PytestCodeProblem,
    hypothesis: PythonCodeHypothesis,
    *,
    backend: str = "pytest",
) -> CodeVerificationResult:
    """Run code verification and emit graph/training artifacts."""

    obligation = build_pytest_obligation(problem, hypothesis)
    verifier_result = verify((obligation,), backend=backend)
    counterexamples = extract_counterexamples(verifier_result)
    graph_delta = build_graph_delta(hypothesis, (obligation,), verifier_result, counterexamples)  # type: ignore[arg-type]
    training_row = emit_code_training_row(problem, hypothesis, verifier_result, counterexamples, graph_delta)
    return CodeVerificationResult(
        problem=problem,
        hypothesis=hypothesis,
        obligation=obligation,
        verifier_result=verifier_result,
        counterexamples=counterexamples,
        graph_delta=graph_delta,
        training_row=training_row,
    )


def demo_code_problem() -> PytestCodeProblem:
    """Return the default pytest demo problem."""

    return PytestCodeProblem(
        name="add_function",
        module_name="candidate",
        test_source="""
from candidate import add


def test_add_positive_numbers():
    assert add(2, 3) == 5


def test_add_negative_numbers():
    assert add(-2, -3) == -5
""".lstrip(),
    )


def demo_code_hypothesis(*, variant: str = "bad") -> PythonCodeHypothesis:
    """Return a good or bad demo candidate."""

    if variant == "good":
        source = """
def add(a, b):
    return a + b
""".lstrip()
    elif variant == "bad":
        source = """
def add(a, b):
    return a - b
""".lstrip()
    else:
        raise ValueError("variant must be 'good' or 'bad'")

    return PythonCodeHypothesis(
        name=f"add_function_{variant}",
        module_name="candidate",
        source=source,
        metadata={"variant": variant},
    )


def code_summary(result: CodeVerificationResult) -> dict[str, Any]:
    """Compact summary for logs and CLI output."""

    return {
        "problem_id": result.problem.id,
        "hypothesis_id": result.hypothesis.id,
        "status": result.verifier_result.status,
        "counterexample_count": len(result.counterexamples),
        "counterexamples": to_jsonable(result.counterexamples),
        "graph_delta_id": result.graph_delta.id,
        "training_row_id": result.training_row.id,
    }
