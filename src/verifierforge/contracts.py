"""Shared contracts for verifier-owned error closure.

The contracts are intentionally small and JSON-serializable.  The first
supported domain is a finite integer-range hypothesis, which gives us a fully
verifiable loop without external solver dependencies.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from hashlib import sha256
import json
from typing import Any, Literal


def to_jsonable(value: Any) -> Any:
    """Convert nested dataclasses/tuples into stable JSON-compatible values."""

    if is_dataclass(value):
        return to_jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in sorted(value.items(), key=lambda item: str(item[0]))}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


def stable_json(value: Any) -> str:
    """Return canonical JSON used for receipts, ids, and training rows."""

    return json.dumps(to_jsonable(value), sort_keys=True, separators=(",", ":"))


def stable_id(prefix: str, value: Any, *, length: int = 16) -> str:
    """Create a deterministic short id from canonical JSON content."""

    digest = sha256(stable_json(value).encode("utf-8")).hexdigest()[:length]
    return f"{prefix}_{digest}"


@dataclass(frozen=True)
class DomainProblem:
    """Finite integer classification problem.

    A value is valid iff it belongs to ``valid_values``.  A range hypothesis
    predicts validity by testing whether the value is inside [lower, upper].
    """

    name: str
    variable: str
    valid_values: tuple[int, ...]
    universe_min: int
    universe_max: int
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.valid_values:
            raise ValueError("valid_values must be non-empty")
        if self.universe_min > self.universe_max:
            raise ValueError("universe_min must be <= universe_max")
        low = min(self.valid_values)
        high = max(self.valid_values)
        if low < self.universe_min or high > self.universe_max:
            raise ValueError("universe must cover all valid values")

    @property
    def id(self) -> str:
        return stable_id("problem", self)

    @property
    def universe_values(self) -> tuple[int, ...]:
        return tuple(range(self.universe_min, self.universe_max + 1))

    @property
    def valid_set(self) -> frozenset[int]:
        return frozenset(self.valid_values)

    @property
    def is_contiguous_interval(self) -> bool:
        return self.valid_values == tuple(range(self.true_lower, self.true_upper + 1))

    @property
    def true_lower(self) -> int:
        return min(self.valid_values)

    @property
    def true_upper(self) -> int:
        return max(self.valid_values)


@dataclass(frozen=True)
class IntegerRangeHypothesis:
    """Candidate invariant represented as an inclusive integer interval."""

    name: str
    variable: str
    lower: int
    upper: int
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.lower > self.upper:
            raise ValueError("hypothesis lower bound must be <= upper bound")

    @property
    def id(self) -> str:
        return stable_id("hypothesis", self)

    def contains(self, value: int) -> bool:
        return self.lower <= value <= self.upper

    def expression(self) -> str:
        return f"{self.lower} <= {self.variable} <= {self.upper}"


ObligationKind = Literal["coverage", "soundness", "pytest"]
VerifierStatus = Literal["pass", "fail"]
CounterexampleKind = Literal["false_negative", "false_positive", "test_failure", "runtime_error", "timeout"]


@dataclass(frozen=True)
class ProofObligation:
    """A checkable obligation derived from a hypothesis."""

    id: str
    kind: ObligationKind
    description: str
    hypothesis: Any
    values: tuple[int, ...]
    spec: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ObligationResult:
    """Verifier result for one obligation."""

    obligation_id: str
    kind: ObligationKind
    status: VerifierStatus
    checked_values: int
    failures: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class VerifierResult:
    """Structured verifier output for an attempted hypothesis."""

    verifier: str
    status: VerifierStatus
    obligation_results: tuple[ObligationResult, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return stable_id("verifier_result", self)


@dataclass(frozen=True)
class Counterexample:
    """Typed failure extracted from verifier output."""

    id: str
    kind: CounterexampleKind
    obligation_id: str
    variable: str
    value: Any
    expected: Any
    observed: Any
    hypothesis_id: str
    message: str


@dataclass(frozen=True)
class GraphDelta:
    """Canonical graph update produced by verifier output."""

    id: str
    nodes: tuple[dict[str, Any], ...]
    edges: tuple[dict[str, Any], ...]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RepairObligation:
    """Task that tells the repair step what must change."""

    id: str
    kind: str
    description: str
    hypothesis_id: str
    counterexample_ids: tuple[str, ...]
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RepairResult:
    """Result of applying a repair obligation."""

    original: IntegerRangeHypothesis
    repaired: IntegerRangeHypothesis
    obligation: RepairObligation
    changed: bool


@dataclass(frozen=True)
class Receipt:
    """Immutable audit object for the closure step."""

    id: str
    problem_id: str
    hypothesis_before_id: str
    hypothesis_after_id: str
    verifier_before_id: str
    verifier_after_id: str
    graph_delta_id: str
    repair_obligation_id: str
    status_before: VerifierStatus
    status_after: VerifierStatus
    promoted: bool
    summary: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TrainingRow:
    """JSONL-ready row for teaching the repair operator."""

    id: str
    task: str
    input: dict[str, Any]
    target: dict[str, Any]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        return stable_json(self)


@dataclass(frozen=True)
class ReasoningGraph:
    """Small immutable reasoning graph accumulator."""

    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: tuple[dict[str, Any], ...] = ()

    def with_delta(self, delta: GraphDelta) -> "ReasoningGraph":
        nodes = dict(self.nodes)
        for node in delta.nodes:
            node_id = str(node["id"])
            nodes[node_id] = dict(node)
        return ReasoningGraph(nodes=nodes, edges=self.edges + tuple(dict(edge) for edge in delta.edges))
