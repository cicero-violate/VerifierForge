from __future__ import annotations

import json

from verifierforge import code_repair_step, validate_code_repair_result
from verifierforge.code import code_repair_summary, demo_code_hypothesis, demo_code_problem, repair_code_source
from verifierforge.cli import main
from verifierforge.export import write_code_repair_bundle


def test_repair_code_source_patches_subtraction() -> None:
    source = "def add(a, b):\n    return a - b\n"
    repaired, strategy, changed = repair_code_source(source, repair_obligation=None)  # type: ignore[arg-type]

    assert changed is True
    assert strategy == "replace_subtraction_with_addition"
    assert "return a + b" in repaired


def test_code_repair_step_promotes_bad_add_candidate() -> None:
    result = code_repair_step(demo_code_problem(), demo_code_hypothesis(variant="bad"))
    report = validate_code_repair_result(result)

    assert result.verification_before.verifier_result.status == "fail"
    assert result.verification_after.verifier_result.status == "pass"
    assert result.receipt.promoted is True
    assert result.training_row.task == "code_verified_repair_operator"
    assert result.training_row.metadata["usable_for_training"] is True
    assert report.accepted is True
    assert report.promotable is True
    assert report.metadata["error_count"] == 0
    assert "return a + b" in result.hypothesis_after.source


def test_code_repair_step_does_not_promote_good_candidate_without_change() -> None:
    result = code_repair_step(demo_code_problem(), demo_code_hypothesis(variant="good"))
    report = validate_code_repair_result(result)

    assert result.verification_before.verifier_result.status == "pass"
    assert result.verification_after.verifier_result.status == "pass"
    assert result.receipt.promoted is False
    assert result.hypothesis_after.metadata["repair_strategy"] == "no_patch_available"
    assert report.accepted is True
    assert report.promotable is False


def test_code_repair_summary_jsonable() -> None:
    result = code_repair_step(demo_code_problem(), demo_code_hypothesis(variant="bad"))
    summary = code_repair_summary(result)

    assert summary["status_before"] == "fail"
    assert summary["status_after"] == "pass"
    assert summary["promoted"] is True
    json.dumps(summary, sort_keys=True)


def test_write_code_repair_bundle_exports_artifacts(tmp_path) -> None:
    result = code_repair_step(demo_code_problem(), demo_code_hypothesis(variant="bad"))
    paths = write_code_repair_bundle(tmp_path, result)

    assert set(paths) == {"receipt", "training", "graph_delta", "gate", "before_source", "after_source", "summary"}
    assert json.loads(paths["receipt"].read_text())["promoted"] is True
    assert json.loads(paths["gate"].read_text())["promotable"] is True
    assert "return a - b" in paths["before_source"].read_text()
    assert "return a + b" in paths["after_source"].read_text()


def test_cli_repair_code_bad_promotes(capsys) -> None:
    exit_code = main(["repair-code", "--variant", "bad"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "code repair variant=bad before=fail after=pass" in captured.out
    assert "promoted=True" in captured.out
    assert "gate accepted=True promotable=True" in captured.out


def test_cli_repair_code_good_accepted_not_promoted(capsys) -> None:
    exit_code = main(["repair-code", "--variant", "good"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "code repair variant=good before=pass after=pass" in captured.out
    assert "promoted=False" in captured.out
    assert "gate accepted=True promotable=False" in captured.out


def test_cli_repair_code_export(tmp_path) -> None:
    exit_code = main(["repair-code", "--variant", "bad", "--out-dir", str(tmp_path)])

    assert exit_code == 0
    assert (tmp_path / "receipt.json").exists()
    assert (tmp_path / "training.jsonl").exists()
    assert (tmp_path / "candidate_before.py").exists()
    assert (tmp_path / "candidate_after.py").exists()
