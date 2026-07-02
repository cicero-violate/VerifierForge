"""Export helpers for closure artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .closure import ClosureResult
from .contracts import Receipt, TrainingRow, stable_json, to_jsonable
from .validation import GateReport, gate_summary, validate_closure_result


def write_json(path: str | Path, value: object) -> Path:
    """Write canonical JSON to ``path`` and return the resolved path."""

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(stable_json(value) + "\n", encoding="utf-8")
    return output


def write_training_jsonl(path: str | Path, rows: Iterable[TrainingRow], *, append: bool = False) -> Path:
    """Write JSONL training rows."""

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append else "w"
    with output.open(mode, encoding="utf-8") as handle:
        for row in rows:
            handle.write(row.to_json())
            handle.write("\n")
    return output


def write_receipt(path: str | Path, receipt: Receipt) -> Path:
    """Write a receipt as canonical JSON."""

    return write_json(path, receipt)


def write_closure_bundle(directory: str | Path, result: ClosureResult, report: GateReport | None = None) -> dict[str, Path]:
    """Write the primary artifacts for one closure result."""

    output_dir = Path(directory)
    output_dir.mkdir(parents=True, exist_ok=True)
    gate = report or validate_closure_result(result)
    paths = {
        "receipt": write_json(output_dir / "receipt.json", result.receipt),
        "training": write_training_jsonl(output_dir / "training.jsonl", [result.training_row]),
        "graph_delta": write_json(output_dir / "graph_delta.json", result.graph_delta),
        "gate": write_json(output_dir / "gate.json", gate),
        "summary": write_json(
            output_dir / "summary.json",
            {
                "problem_id": result.problem.id,
                "before": result.hypothesis_before.expression(),
                "after": result.repair_result.repaired.expression(),
                "status_before": result.verifier_before.status,
                "status_after": result.receipt.status_after,
                "promoted": result.receipt.promoted,
                "gate": gate_summary(gate),
                "counterexamples": to_jsonable(result.counterexamples),
            },
        ),
    }
    return paths
