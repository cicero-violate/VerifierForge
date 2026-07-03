from __future__ import annotations

import json

import pytest

pytest.importorskip("torch")

from verifierforge.graph_cegis import (  # noqa: E402
    HELDOUT_TASKS,
    TRAIN_TASKS,
    TinySparseGraphReasoner,
    apply_unified_diff,
    generate_unified_diff,
    model_parameter_count,
    run_three_cycle_diff_demo,
    synthesize_source_from_template,
    try_generate_and_apply,
)


def test_generate_and_apply_unified_diff_for_train_task() -> None:
    task = TRAIN_TASKS[0]

    patch = generate_unified_diff(task, task.patch_action)
    applied = apply_unified_diff(task.broken_source, patch.diff_text)

    assert patch.task_id == task.task_id
    assert patch.template_action == task.patch_action
    assert "range(n + 1)" in patch.diff_text
    assert applied == patch.patched_source
    assert applied == task.fixed_source


def test_try_generate_and_apply_unknown_action_fails_closed() -> None:
    task = TRAIN_TASKS[0]

    source, diff_text, error = try_generate_and_apply(task, "not_a_patch")

    assert source == task.broken_source
    assert diff_text is None
    assert error is not None


def test_synthesize_template_supports_heldout_equivalent_bug_class() -> None:
    task = HELDOUT_TASKS[0]

    source = synthesize_source_from_template(task, task.patch_action)

    assert "range(n + 1)" in source


def test_tiny_sparse_graph_reasoner_size_is_stable() -> None:
    model = TinySparseGraphReasoner()

    assert model_parameter_count(model) == 6406
    assert model.hidden_dim == 32


def test_run_three_cycle_diff_demo_produces_monotonic_gain(tmp_path) -> None:
    results = run_three_cycle_diff_demo(tmp_path, keep_runs=False)

    assert results["prototype"] == "graph_transformer_cegis_v6_generated_diffs"
    assert results["monotonic_pass_rate"] is True
    assert results["final_gain"] == 1.0
    assert results["training_rows"] == 6
    assert results["generated_patch_records"] == 30
    assert (tmp_path / "results.json").exists()
    assert (tmp_path / "receipts.jsonl").exists()
    assert (tmp_path / "patches.jsonl").exists()
    assert json.loads((tmp_path / "results.json").read_text())["final_gain"] == 1.0
