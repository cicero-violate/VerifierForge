"""VerifierForge: verifier-owned error closure research kernel."""

from .closure import ClosureResult, closure_step
from .contracts import (
    Counterexample,
    DomainProblem,
    GraphDelta,
    IntegerRangeHypothesis,
    ObligationResult,
    ProofObligation,
    ReasoningGraph,
    Receipt,
    RepairObligation,
    RepairResult,
    TrainingRow,
    VerifierResult,
)
from .hypothesis import normalize_hypothesis, propose_hypothesis
from .validation import GateReport, ValidationIssue, validate_closure_result

__all__ = [
    "ClosureResult",
    "Counterexample",
    "DomainProblem",
    "GateReport",
    "GraphDelta",
    "IntegerRangeHypothesis",
    "ObligationResult",
    "ProofObligation",
    "ReasoningGraph",
    "Receipt",
    "RepairObligation",
    "RepairResult",
    "TrainingRow",
    "ValidationIssue",
    "VerifierResult",
    "closure_step",
    "normalize_hypothesis",
    "propose_hypothesis",
    "validate_closure_result",
]

__version__ = "0.1.0"
