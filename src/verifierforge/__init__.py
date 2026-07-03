"""VerifierForge: verifier-owned error closure research kernel."""

from .backends import FiniteIntegerVerifierBackend, PytestCodeVerifierBackend, VerifierBackend, Z3IntegerRangeVerifierBackend, resolve_backend
from .closure import ClosureResult, closure_step
from .code import CodeRepairResult, CodeVerificationResult, PytestCodeProblem, PythonCodeHypothesis, code_repair_step, verify_code_candidate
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
from .validation import GateReport, ValidationIssue, validate_closure_result, validate_code_repair_result

__all__ = [
    "ClosureResult",
    "FiniteIntegerVerifierBackend",
    "CodeRepairResult",
    "CodeVerificationResult",
    "Counterexample",
    "DomainProblem",
    "GateReport",
    "GraphDelta",
    "IntegerRangeHypothesis",
    "ObligationResult",
    "ProofObligation",
    "PytestCodeProblem",
    "PytestCodeVerifierBackend",
    "PythonCodeHypothesis",
    "ReasoningGraph",
    "Receipt",
    "RepairObligation",
    "RepairResult",
    "TrainingRow",
    "ValidationIssue",
    "VerifierBackend",
    "VerifierResult",
    "Z3IntegerRangeVerifierBackend",
    "closure_step",
    "code_repair_step",
    "normalize_hypothesis",
    "propose_hypothesis",
    "resolve_backend",
    "validate_closure_result",
    "validate_code_repair_result",
    "verify_code_candidate",
]

__version__ = "0.1.0"
