"""End-to-end verifier-owned closure step."""

from __future__ import annotations

from dataclasses import dataclass

from .backends import VerifierBackend, resolve_backend
from .contracts import (
    Counterexample,
    DomainProblem,
    GraphDelta,
    IntegerRangeHypothesis,
    ProofObligation,
    ReasoningGraph,
    Receipt,
    RepairObligation,
    RepairResult,
    TrainingRow,
    VerifierResult,
)
from .counterexample import extract_counterexamples
from .graph_delta import build_graph_delta, merge_graph_delta
from .obligations import decompose
from .receipt import verify_repair
from .repair import build_repair_obligation, repair
from .training_row import emit_training_row
from .verifier import verify


@dataclass(frozen=True)
class ClosureResult:
    """Full trace of one closure step."""

    problem: DomainProblem
    hypothesis_before: IntegerRangeHypothesis
    obligations: tuple[ProofObligation, ...]
    verifier_before: VerifierResult
    counterexamples: tuple[Counterexample, ...]
    graph_delta: GraphDelta
    repair_obligation: RepairObligation
    repair_result: RepairResult
    receipt: Receipt
    training_row: TrainingRow
    graph_after: ReasoningGraph


def closure_step(
    problem: DomainProblem,
    hypothesis: IntegerRangeHypothesis,
    graph: ReasoningGraph | None = None,
    *,
    verifier_name: str = "finite_integer_range",
    backend: VerifierBackend | str | None = None,
) -> ClosureResult:
    """Run one end-to-end counterexample-guided repair step."""

    selected_backend = resolve_backend(backend or verifier_name)
    obligations = decompose(problem, hypothesis)
    verifier_before = verify(obligations, backend=selected_backend)
    counterexamples = extract_counterexamples(verifier_before)
    graph_delta = build_graph_delta(hypothesis, obligations, verifier_before, counterexamples)
    repair_obligation = build_repair_obligation(hypothesis, counterexamples, graph_delta)
    repair_result = repair(problem, hypothesis, repair_obligation)
    receipt = verify_repair(
        problem,
        hypothesis,
        repair_result.repaired,
        verifier_before,
        graph_delta,
        repair_obligation,
        backend=selected_backend,
    )
    training_row = emit_training_row(problem, hypothesis, receipt)
    graph_after = merge_graph_delta(graph, graph_delta, receipt)
    return ClosureResult(
        problem=problem,
        hypothesis_before=hypothesis,
        obligations=obligations,
        verifier_before=verifier_before,
        counterexamples=counterexamples,
        graph_delta=graph_delta,
        repair_obligation=repair_obligation,
        repair_result=repair_result,
        receipt=receipt,
        training_row=training_row,
        graph_after=graph_after,
    )
