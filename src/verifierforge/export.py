"""Export helpers for closure artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .closure import ClosureResult
from .contracts import Receipt, TrainingRow, stable_json, to_jsonable
from .validation import GateReport, gate_summary, validate_closure_result, validate_code_repair_result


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


def write_code_repair_bundle(directory: str | Path, result: object, report: GateReport | None = None) -> dict[str, Path]:
    """Write artifacts for one deterministic code repair result."""

    output_dir = Path(directory)
    output_dir.mkdir(parents=True, exist_ok=True)
    gate = report or validate_code_repair_result(result)
    paths = {
        "receipt": write_json(output_dir / "receipt.json", result.receipt),
        "training": write_training_jsonl(output_dir / "training.jsonl", [result.training_row]),
        "graph_delta": write_json(output_dir / "graph_delta.json", result.verification_before.graph_delta),
        "gate": write_json(output_dir / "gate.json", gate),
        "before_source": output_dir / "candidate_before.py",
        "after_source": output_dir / "candidate_after.py",
        "summary": write_json(
            output_dir / "summary.json",
            {
                "problem_id": result.problem.id,
                "before_id": result.hypothesis_before.id,
                "after_id": result.hypothesis_after.id,
                "status_before": result.verification_before.verifier_result.status,
                "status_after": result.verification_after.verifier_result.status,
                "promoted": result.receipt.promoted,
                "gate": gate_summary(gate),
                "counterexamples_before": to_jsonable(result.verification_before.counterexamples),
                "counterexamples_after": to_jsonable(result.verification_after.counterexamples),
            },
        ),
    }
    paths["before_source"].write_text(result.hypothesis_before.source, encoding="utf-8")
    paths["after_source"].write_text(result.hypothesis_after.source, encoding="utf-8")
    return paths
