from __future__ import annotations

import json

from verifierforge import PytestCodeVerifierBackend, resolve_backend, verify_code_candidate
from verifierforge.cli import main
from verifierforge.code import build_pytest_obligation, demo_code_hypothesis, demo_code_problem
from verifierforge.counterexample import extract_counterexamples
from verifierforge.verifier import verify


def test_resolve_backend_accepts_pytest_aliases() -> None:
    assert isinstance(resolve_backend("pytest"), PytestCodeVerifierBackend)
    assert isinstance(resolve_backend("code"), PytestCodeVerifierBackend)


def test_pytest_code_backend_fails_bad_candidate() -> None:
    problem = demo_code_problem()
    hypothesis = demo_code_hypothesis(variant="bad")
    obligation = build_pytest_obligation(problem, hypothesis)

    result = verify((obligation,), backend="pytest")
    counterexamples = extract_counterexamples(result)

    assert result.status == "fail"
    assert result.verifier == "pytest_code"
    assert counterexamples
    assert counterexamples[0].kind == "test_failure"
    assert "assert" in counterexamples[0].message or "FAILED" in counterexamples[0].message


def test_pytest_code_backend_passes_good_candidate() -> None:
    problem = demo_code_problem()
    hypothesis = demo_code_hypothesis(variant="good")
    obligation = build_pytest_obligation(problem, hypothesis)

    result = verify((obligation,), backend="pytest")

    assert result.status == "pass"
    assert result.obligation_results[0].failures == ()


def test_verify_code_candidate_emits_graph_and_training_row() -> None:
    result = verify_code_candidate(demo_code_problem(), demo_code_hypothesis(variant="bad"))

    assert result.verifier_result.status == "fail"
    assert result.counterexamples
    assert result.graph_delta.metadata["counterexample_count"] == len(result.counterexamples)
    assert result.training_row.task == "code_repair_operator"
    assert result.training_row.metadata["usable_for_training"] is True
    json.loads(result.training_row.to_json())


def test_cli_run_code_bad_returns_failure(capsys) -> None:
    exit_code = main(["run-code", "--variant", "bad"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "code variant=bad status=fail" in captured.out
    assert "counterexamples=1" in captured.out


def test_cli_run_code_good_returns_success(capsys) -> None:
    exit_code = main(["run-code", "--variant", "good"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "code variant=good status=pass" in captured.out


def test_cli_run_code_exports_artifacts(tmp_path) -> None:
    exit_code = main(["run-code", "--variant", "bad", "--out-dir", str(tmp_path)])

    assert exit_code == 1
    assert (tmp_path / "summary.json").exists()
    assert (tmp_path / "training.jsonl").exists()
    assert (tmp_path / "graph_delta.json").exists()
    assert json.loads((tmp_path / "summary.json").read_text())["status"] == "fail"
