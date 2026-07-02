"""Graph delta creation and merge helpers."""

from __future__ import annotations

from .contracts import (
    Counterexample,
    GraphDelta,
    IntegerRangeHypothesis,
    ProofObligation,
    ReasoningGraph,
    Receipt,
    VerifierResult,
    stable_id,
    to_jsonable,
)


def build_graph_delta(
    hypothesis: IntegerRangeHypothesis,
    obligations: tuple[ProofObligation, ...],
    verifier_result: VerifierResult,
    counterexamples: tuple[Counterexample, ...],
) -> GraphDelta:
    """Convert verifier output into canonical graph nodes and edges."""

    nodes: list[dict[str, object]] = [
        {
            "id": hypothesis.id,
            "type": "Hypothesis",
            "expression": hypothesis.expression(),
            "payload": to_jsonable(hypothesis),
        },
        {
            "id": verifier_result.id,
            "type": "VerifierResult",
            "status": verifier_result.status,
            "payload": to_jsonable(verifier_result),
        },
    ]
    edges: list[dict[str, object]] = [
        {
            "source": hypothesis.id,
            "target": verifier_result.id,
            "type": "checked_by",
        }
    ]

    for obligation in obligations:
        nodes.append(
            {
                "id": obligation.id,
                "type": "ProofObligation",
                "kind": obligation.kind,
                "description": obligation.description,
            }
        )
        edges.append({"source": hypothesis.id, "target": obligation.id, "type": "decomposes_to"})
        edges.append({"source": obligation.id, "target": verifier_result.id, "type": "verified_in"})

    for counterexample in counterexamples:
        nodes.append(
            {
                "id": counterexample.id,
                "type": "Counterexample",
                "kind": counterexample.kind,
                "value": counterexample.value,
                "message": counterexample.message,
                "payload": to_jsonable(counterexample),
            }
        )
        edges.append(
            {
                "source": counterexample.obligation_id,
                "target": counterexample.id,
                "type": "failed_on",
            }
        )
        edges.append(
            {
                "source": counterexample.id,
                "target": hypothesis.id,
                "type": "refutes",
            }
        )

    delta_payload = {
        "hypothesis_id": hypothesis.id,
        "verifier_result_id": verifier_result.id,
        "counterexample_ids": [item.id for item in counterexamples],
    }
    return GraphDelta(
        id=stable_id("graph_delta", delta_payload),
        nodes=tuple(nodes),
        edges=tuple(edges),
        metadata={
            "hypothesis_id": hypothesis.id,
            "verifier_result_id": verifier_result.id,
            "counterexample_count": len(counterexamples),
        },
    )


def merge_graph_delta(
    graph: ReasoningGraph | None,
    delta: GraphDelta,
    receipt: Receipt | None = None,
) -> ReasoningGraph:
    """Merge a graph delta into an immutable graph accumulator."""

    next_graph = (graph or ReasoningGraph()).with_delta(delta)
    if receipt is None:
        return next_graph

    receipt_node = {
        "id": receipt.id,
        "type": "Receipt",
        "promoted": receipt.promoted,
        "summary": receipt.summary,
        "payload": to_jsonable(receipt),
    }
    receipt_delta = GraphDelta(
        id=stable_id("graph_delta", {"receipt_id": receipt.id}),
        nodes=(receipt_node,),
        edges=(
            {"source": delta.id, "target": receipt.id, "type": "recorded_by"},
            {"source": receipt.hypothesis_after_id, "target": receipt.id, "type": "repair_recorded_by"},
        ),
        metadata={"receipt_id": receipt.id},
    )
    return next_graph.with_delta(receipt_delta)
