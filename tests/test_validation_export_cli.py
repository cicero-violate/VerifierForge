from __future__ import annotations

import json
from dataclasses import replace

from verifierforge import DomainProblem, ReasoningGraph, closure_step, propose_hypothesis, validate_closure_result
from verifierforge.cli import main, run_integer_demo
from verifierforge.export import write_closure_bundle, write_training_jsonl


def make_verified_result():
    problem = DomainProblem(
        name="ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=-2,
        universe_max=12,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=8, name="too_narrow")
    return closure_step(problem, hypothesis, ReasoningGraph())


def test_gate_accepts_promotable_closure() -> None:
    result = make_verified_result()

    report = validate_closure_result(result)

    assert report.accepted is True
    assert report.promotable is True
    assert report.metadata["error_count"] == 0
    assert json.loads(report.to_json())["promotable"] is True


def test_gate_rejects_promoted_failed_receipt() -> None:
    result = make_verified_result()
    bad_receipt = replace(result.receipt, status_after="fail", promoted=True)
    tampered = replace(result, receipt=bad_receipt)

    report = validate_closure_result(tampered)

    assert report.accepted is False
    assert report.promotable is False
    assert any(issue.code == "receipt.promoted_without_pass" for issue in report.issues)


def test_write_closure_bundle_exports_artifacts(tmp_path) -> None:
    result = make_verified_result()

    paths = write_closure_bundle(tmp_path / "bundle", result)

    assert set(paths) == {"receipt", "training", "graph_delta", "gate", "summary"}
    assert json.loads(paths["receipt"].read_text())["promoted"] is True
    rows = paths["training"].read_text().strip().splitlines()
    assert len(rows) == 1
    assert json.loads(rows[0])["metadata"]["usable_for_training"] is True
    assert json.loads(paths["gate"].read_text())["accepted"] is True


def test_write_training_jsonl_appends_rows(tmp_path) -> None:
    result = make_verified_result()
    out = tmp_path / "train.jsonl"

    write_training_jsonl(out, [result.training_row])
    write_training_jsonl(out, [result.training_row], append=True)

    assert len(out.read_text().strip().splitlines()) == 2


def test_cli_run_integer_exports_bundle(tmp_path, capsys) -> None:
    exit_code = main(["run-integer", "--backend", "finite", "--lower", "0", "--upper", "8", "--out-dir", str(tmp_path)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "gate accepted=True promotable=True" in captured.out
    assert (tmp_path / "receipt.json").exists()
    assert (tmp_path / "training.jsonl").exists()
    assert (tmp_path / "summary.json").exists()


def test_cli_json_summary(capsys) -> None:
    exit_code = main(["run-integer", "--backend", "finite", "--lower", "0", "--upper", "8", "--json"])
    captured = capsys.readouterr()

    assert exit_code == 0
    payload = json.loads(captured.out)
    assert payload["before"] == "0 <= x <= 8"
    assert payload["after"] == "0 <= x <= 10"
    assert payload["gate"]["promotable"] is True


def test_run_integer_demo_allows_custom_bounds() -> None:
    result = run_integer_demo(lower=-1, upper=12)

    assert result.verifier_before.status == "fail"
    assert result.receipt.status_after == "pass"
    assert result.receipt.promoted is True
