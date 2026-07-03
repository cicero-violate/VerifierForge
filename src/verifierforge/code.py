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
    Receipt,
    RepairObligation,
    TrainingRow,
    VerifierResult,
    stable_id,
    to_jsonable,
)
from .counterexample import extract_counterexamples
from .graph_delta import build_graph_delta
from .training_row import emit_code_repair_training_row, emit_code_training_row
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
class CodeRepairResult:
    """End-to-end deterministic code repair trace."""

    problem: PytestCodeProblem
    hypothesis_before: PythonCodeHypothesis
    verification_before: CodeVerificationResult
    repair_obligation: RepairObligation
    hypothesis_after: PythonCodeHypothesis
    verification_after: CodeVerificationResult
    receipt: Receipt
    training_row: TrainingRow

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


def build_code_repair_obligation(verification: CodeVerificationResult) -> RepairObligation:
    """Create a repair obligation from pytest counterexamples."""

    payload = {
        "problem_id": verification.problem.id,
        "hypothesis_id": verification.hypothesis.id,
        "verifier_result_id": verification.verifier_result.id,
        "graph_delta_id": verification.graph_delta.id,
        "failure_messages": tuple(item.message for item in verification.counterexamples),
        "strategy_family": "deterministic_source_patch",
    }
    return RepairObligation(
        id=stable_id("repair_obligation", payload),
        kind="python_code_repair",
        description="Patch candidate Python source so supplied pytest tests pass.",
        hypothesis_id=verification.hypothesis.id,
        counterexample_ids=tuple(item.id for item in verification.counterexamples),
        payload=payload,
    )


def repair_code_source(source: str, repair_obligation: RepairObligation) -> tuple[str, str, bool]:
    """Apply one bounded deterministic patch strategy.

    This is intentionally small.  It proves the repair/receipt loop for a known
    class of arithmetic operator bugs without claiming general code repair.
    """

    patches = (
        ("return a - b", "return a + b", "replace_subtraction_with_addition"),
        ("return b - a", "return a + b", "replace_reverse_subtraction_with_addition"),
        ("return a * b", "return a + b", "replace_multiplication_with_addition"),
    )
    for before, after, strategy in patches:
        if before in source:
            return source.replace(before, after, 1), strategy, True
    return source, "no_patch_available", False


def code_repair_step(
    problem: PytestCodeProblem,
    hypothesis: PythonCodeHypothesis,
    *,
    backend: str = "pytest",
) -> CodeRepairResult:
    """Run one deterministic code repair closure step."""

    verification_before = verify_code_candidate(problem, hypothesis, backend=backend)
    repair_obligation = build_code_repair_obligation(verification_before)
    repaired_source, strategy, changed = repair_code_source(hypothesis.source, repair_obligation)
    hypothesis_after = PythonCodeHypothesis(
        name=f"{hypothesis.name}.repaired",
        module_name=hypothesis.module_name,
        source=repaired_source,
        metadata={
            **(hypothesis.metadata or {}),
            "repaired_from": hypothesis.id,
            "repair_obligation_id": repair_obligation.id,
            "repair_strategy": strategy,
            "changed": changed,
        },
    )
    verification_after = verify_code_candidate(problem, hypothesis_after, backend=backend)
    promoted = verification_after.verifier_result.status == "pass" and changed
    receipt_payload = {
        "problem": to_jsonable(problem),
        "hypothesis_before": to_jsonable(hypothesis),
        "hypothesis_after": to_jsonable(hypothesis_after),
        "repair_obligation": to_jsonable(repair_obligation),
        "verifier_before": to_jsonable(verification_before.verifier_result),
        "verifier_after": to_jsonable(verification_after.verifier_result),
        "counterexamples_before": to_jsonable(verification_before.counterexamples),
        "counterexamples_after": to_jsonable(verification_after.counterexamples),
        "repair_strategy": strategy,
        "changed": changed,
    }
    receipt = Receipt(
        id=stable_id(
            "receipt",
            {
                "problem_id": problem.id,
                "before": hypothesis.id,
                "after": hypothesis_after.id,
                "verifier_before": verification_before.verifier_result.id,
                "verifier_after": verification_after.verifier_result.id,
                "graph_delta_id": verification_before.graph_delta.id,
                "repair_obligation_id": repair_obligation.id,
            },
        ),
        problem_id=problem.id,
        hypothesis_before_id=hypothesis.id,
        hypothesis_after_id=hypothesis_after.id,
        verifier_before_id=verification_before.verifier_result.id,
        verifier_after_id=verification_after.verifier_result.id,
        graph_delta_id=verification_before.graph_delta.id,
        repair_obligation_id=repair_obligation.id,
        status_before=verification_before.verifier_result.status,
        status_after=verification_after.verifier_result.status,
        promoted=promoted,
        summary="code repair verified" if promoted else "code repair attempted but not promoted",
        payload=receipt_payload,
    )
    training_row = emit_code_repair_training_row(problem, hypothesis, hypothesis_after, receipt, repair_obligation)
    return CodeRepairResult(
        problem=problem,
        hypothesis_before=hypothesis,
        verification_before=verification_before,
        repair_obligation=repair_obligation,
        hypothesis_after=hypothesis_after,
        verification_after=verification_after,
        receipt=receipt,
        training_row=training_row,
    )


def code_repair_summary(result: CodeRepairResult) -> dict[str, Any]:
    """Compact summary for code repair closure output."""

    return {
        "problem_id": result.problem.id,
        "before_id": result.hypothesis_before.id,
        "after_id": result.hypothesis_after.id,
        "status_before": result.verification_before.verifier_result.status,
        "status_after": result.verification_after.verifier_result.status,
        "counterexample_count_before": len(result.verification_before.counterexamples),
        "counterexample_count_after": len(result.verification_after.counterexamples),
        "repair_strategy": result.hypothesis_after.metadata.get("repair_strategy") if result.hypothesis_after.metadata else None,
        "changed": result.hypothesis_after.metadata.get("changed") if result.hypothesis_after.metadata else None,
        "promoted": result.receipt.promoted,
        "receipt_id": result.receipt.id,
        "training_row_id": result.training_row.id,
    }
