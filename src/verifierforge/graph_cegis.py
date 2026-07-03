"""Merged graph-transformer CEGIS prototype.

This module merges:

- src/graph_transformer/src/graph_transformer_cegis/prototype.py
- src/graph_transformer/src/graph_transformer_cegis/prototype_v6_diffs.py

It keeps the original sparse graph reasoner, task fixtures, pytest verifier,
receipt/delta schemas, and the v6 generated-unified-diff repair path in one
first-class VerifierForge import surface.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import torch
from torch import nn


class NodeType(str, Enum):
    TASK = "task"
    FILE = "file"
    FUNCTION = "function"
    TEST = "test"
    ERROR = "error"
    COUNTEREXAMPLE = "counterexample"
    REPAIR_OBLIGATION = "repair_obligation"
    ACTION = "action"
    RECEIPT = "receipt"
    RULE = "rule"


class EdgeType(str, Enum):
    CONTAINS = "contains"
    TESTS = "tests"
    FAILS_WITH = "fails_with"
    HAS_COUNTEREXAMPLE = "has_counterexample"
    CREATES_OBLIGATION = "creates_obligation"
    TARGETS = "targets"
    CANDIDATE_ACTION = "candidate_action"
    SELECTED_ACTION = "selected_action"
    VERIFIED_BY = "verified_by"
    PROMOTES_RULE = "promotes_rule"


class ErrorType(str, Enum):
    OFF_BY_ONE = "off_by_one"
    BAD_INITIAL_VALUE = "bad_initial_value"
    MISSING_REVERSE = "missing_reverse"
    BAD_BASE_CASE = "bad_base_case"
    MISSING_NEGATIVE_BRANCH = "missing_negative_branch"
    MISSING_ZERO_GUARD = "missing_zero_guard"
    UNKNOWN = "unknown"


class DeltaOp(str, Enum):
    ADD_NODE = "ADD_NODE"
    ADD_EDGE = "ADD_EDGE"
    ADD_COUNTEREXAMPLE_NODE = "ADD_COUNTEREXAMPLE_NODE"
    ADD_REPAIR_OBLIGATION = "ADD_REPAIR_OBLIGATION"
    LINK_FAILURE_TO_TARGET = "LINK_FAILURE_TO_TARGET"
    MARK_NODE_FAILED = "MARK_NODE_FAILED"
    MARK_NODE_VERIFIED = "MARK_NODE_VERIFIED"
    ADD_TRAINING_ROW = "ADD_TRAINING_ROW"
    PROMOTE_PATCH_RULE = "PROMOTE_PATCH_RULE"
    EMIT_RECEIPT = "EMIT_RECEIPT"
    SELECT_PATCH_ACTION = "SELECT_PATCH_ACTION"


PATCH_ACTIONS = [
    "patch_sum_inclusive",
    "patch_max_negative",
    "patch_reverse_list",
    "patch_factorial_base",
    "patch_abs_negative",
    "patch_safe_div_zero",
]

NODE_TYPE_TO_ID = {kind: i for i, kind in enumerate(NodeType)}
EDGE_TYPE_TO_ID = {kind: i for i, kind in enumerate(EdgeType)}
ERROR_TYPE_TO_ID = {kind: i for i, kind in enumerate(ErrorType)}
ACTION_TO_ID = {action: i for i, action in enumerate(PATCH_ACTIONS)}


@dataclass(frozen=True)
class Node:
    id: str
    type: NodeType
    label: str
    attrs: Dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    type: EdgeType
    attrs: Dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ErrorObject:
    type: ErrorType
    task_id: str
    target: str
    message: str
    counterexample: Dict[str, object]


@dataclass(frozen=True)
class GraphDelta:
    op: DeltaOp
    node: Node | None = None
    edge: Edge | None = None
    attrs: Dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Receipt:
    cycle: int
    task_id: str
    split: str
    verifier: str
    status: str
    error: ErrorObject | None
    graph_deltas: List[GraphDelta]
    selected_action: str | None
    passed_after_patch: bool


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    split: str
    bug_class: ErrorType
    function_name: str
    broken_source: str
    fixed_source: str
    test_source: str
    patch_action: str
    counterexample: Dict[str, object]


TRAIN_TASKS = [
    TaskSpec(
        task_id="train_sum_inclusive",
        split="train",
        bug_class=ErrorType.OFF_BY_ONE,
        function_name="sum_to_n",
        broken_source="def sum_to_n(n):\n    return sum(range(n))\n",
        fixed_source="def sum_to_n(n):\n    return sum(range(n + 1))\n",
        test_source="from solution import sum_to_n\n\ndef test_sum_to_n():\n    assert sum_to_n(3) == 6\n    assert sum_to_n(0) == 0\n",
        patch_action="patch_sum_inclusive",
        counterexample={"input": 3, "expected": 6, "actual": 3},
    ),
    TaskSpec(
        task_id="train_max_negative",
        split="train",
        bug_class=ErrorType.BAD_INITIAL_VALUE,
        function_name="max_value",
        broken_source="def max_value(xs):\n    best = 0\n    for x in xs:\n        if x > best:\n            best = x\n    return best\n",
        fixed_source="def max_value(xs):\n    best = xs[0]\n    for x in xs:\n        if x > best:\n            best = x\n    return best\n",
        test_source="from solution import max_value\n\ndef test_max_value():\n    assert max_value([-5, -2, -9]) == -2\n",
        patch_action="patch_max_negative",
        counterexample={"input": [-5, -2, -9], "expected": -2, "actual": 0},
    ),
    TaskSpec(
        task_id="train_reverse",
        split="train",
        bug_class=ErrorType.MISSING_REVERSE,
        function_name="reverse_items",
        broken_source="def reverse_items(xs):\n    return xs\n",
        fixed_source="def reverse_items(xs):\n    return list(reversed(xs))\n",
        test_source="from solution import reverse_items\n\ndef test_reverse_items():\n    assert reverse_items([1, 2, 3]) == [3, 2, 1]\n",
        patch_action="patch_reverse_list",
        counterexample={"input": [1, 2, 3], "expected": [3, 2, 1], "actual": [1, 2, 3]},
    ),
    TaskSpec(
        task_id="train_factorial",
        split="train",
        bug_class=ErrorType.BAD_BASE_CASE,
        function_name="factorial",
        broken_source="def factorial(n):\n    if n == 0:\n        return 0\n    out = 1\n    for i in range(1, n + 1):\n        out *= i\n    return out\n",
        fixed_source="def factorial(n):\n    if n == 0:\n        return 1\n    out = 1\n    for i in range(1, n + 1):\n        out *= i\n    return out\n",
        test_source="from solution import factorial\n\ndef test_factorial():\n    assert factorial(0) == 1\n    assert factorial(5) == 120\n",
        patch_action="patch_factorial_base",
        counterexample={"input": 0, "expected": 1, "actual": 0},
    ),
    TaskSpec(
        task_id="train_abs",
        split="train",
        bug_class=ErrorType.MISSING_NEGATIVE_BRANCH,
        function_name="my_abs",
        broken_source="def my_abs(x):\n    return x\n",
        fixed_source="def my_abs(x):\n    return -x if x < 0 else x\n",
        test_source="from solution import my_abs\n\ndef test_my_abs():\n    assert my_abs(-7) == 7\n    assert my_abs(3) == 3\n",
        patch_action="patch_abs_negative",
        counterexample={"input": -7, "expected": 7, "actual": -7},
    ),
    TaskSpec(
        task_id="train_safe_div",
        split="train",
        bug_class=ErrorType.MISSING_ZERO_GUARD,
        function_name="safe_div",
        broken_source="def safe_div(a, b):\n    return a / b\n",
        fixed_source="def safe_div(a, b):\n    return None if b == 0 else a / b\n",
        test_source="from solution import safe_div\n\ndef test_safe_div():\n    assert safe_div(8, 2) == 4\n    assert safe_div(5, 0) is None\n",
        patch_action="patch_safe_div_zero",
        counterexample={"input": [5, 0], "expected": None, "actual": "ZeroDivisionError"},
    ),
]

HELDOUT_TASKS = [
    TaskSpec(
        task_id="heldout_total_inclusive",
        split="heldout",
        bug_class=ErrorType.OFF_BY_ONE,
        function_name="total_until",
        broken_source="def total_until(n):\n    return sum(range(n))\n",
        fixed_source="def total_until(n):\n    return sum(range(n + 1))\n",
        test_source="from solution import total_until\n\ndef test_total_until():\n    assert total_until(4) == 10\n    assert total_until(1) == 1\n",
        patch_action="patch_sum_inclusive",
        counterexample={"input": 4, "expected": 10, "actual": 6},
    ),
    TaskSpec(
        task_id="heldout_largest_negative",
        split="heldout",
        bug_class=ErrorType.BAD_INITIAL_VALUE,
        function_name="largest",
        broken_source="def largest(xs):\n    best = 0\n    for x in xs:\n        if x > best:\n            best = x\n    return best\n",
        fixed_source="def largest(xs):\n    best = xs[0]\n    for x in xs:\n        if x > best:\n            best = x\n    return best\n",
        test_source="from solution import largest\n\ndef test_largest():\n    assert largest([-8, -3, -11]) == -3\n",
        patch_action="patch_max_negative",
        counterexample={"input": [-8, -3, -11], "expected": -3, "actual": 0},
    ),
    TaskSpec(
        task_id="heldout_flip",
        split="heldout",
        bug_class=ErrorType.MISSING_REVERSE,
        function_name="flip",
        broken_source="def flip(xs):\n    return xs\n",
        fixed_source="def flip(xs):\n    return list(reversed(xs))\n",
        test_source="from solution import flip\n\ndef test_flip():\n    assert flip(['a', 'b', 'c']) == ['c', 'b', 'a']\n",
        patch_action="patch_reverse_list",
        counterexample={"input": ["a", "b", "c"], "expected": ["c", "b", "a"], "actual": ["a", "b", "c"]},
    ),
    TaskSpec(
        task_id="heldout_fact0",
        split="heldout",
        bug_class=ErrorType.BAD_BASE_CASE,
        function_name="fact",
        broken_source="def fact(n):\n    if n == 0:\n        return 0\n    out = 1\n    for i in range(1, n + 1):\n        out *= i\n    return out\n",
        fixed_source="def fact(n):\n    if n == 0:\n        return 1\n    out = 1\n    for i in range(1, n + 1):\n        out *= i\n    return out\n",
        test_source="from solution import fact\n\ndef test_fact():\n    assert fact(0) == 1\n    assert fact(4) == 24\n",
        patch_action="patch_factorial_base",
        counterexample={"input": 0, "expected": 1, "actual": 0},
    ),
    TaskSpec(
        task_id="heldout_absval",
        split="heldout",
        bug_class=ErrorType.MISSING_NEGATIVE_BRANCH,
        function_name="absval",
        broken_source="def absval(x):\n    return x\n",
        fixed_source="def absval(x):\n    return -x if x < 0 else x\n",
        test_source="from solution import absval\n\ndef test_absval():\n    assert absval(-9) == 9\n    assert absval(2) == 2\n",
        patch_action="patch_abs_negative",
        counterexample={"input": -9, "expected": 9, "actual": -9},
    ),
    TaskSpec(
        task_id="heldout_divide_guarded",
        split="heldout",
        bug_class=ErrorType.MISSING_ZERO_GUARD,
        function_name="divide_guarded",
        broken_source="def divide_guarded(a, b):\n    return a / b\n",
        fixed_source="def divide_guarded(a, b):\n    return None if b == 0 else a / b\n",
        test_source="from solution import divide_guarded\n\ndef test_divide_guarded():\n    assert divide_guarded(9, 3) == 3\n    assert divide_guarded(1, 0) is None\n",
        patch_action="patch_safe_div_zero",
        counterexample={"input": [1, 0], "expected": None, "actual": "ZeroDivisionError"},
    ),
]


def patch_source(task: TaskSpec, action: str) -> str:
    if action == task.patch_action:
        return task.fixed_source
    # Wrong patch actions intentionally leave the task broken; this avoids false positives.
    return task.broken_source


def _module_name(task: TaskSpec) -> str:
    return "solution_" + task.task_id.replace("-", "_")


def write_case(case_dir: Path, task: TaskSpec, source: str) -> None:
    case_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / "solution.py").write_text(source)
    (case_dir / "test_solution.py").write_text(task.test_source)


def write_suite(case_dir: Path, tasks: Sequence[TaskSpec], sources: Dict[str, str]) -> None:
    case_dir.mkdir(parents=True, exist_ok=True)
    test_chunks = []
    for task in tasks:
        module = _module_name(task)
        (case_dir / f"{module}.py").write_text(sources[task.task_id])
        # Rewrite each task test from `from solution import f` to its unique module.
        test_chunks.append(task.test_source.replace("from solution import", f"from {module} import"))
    (case_dir / "test_suite.py").write_text("\n\n".join(test_chunks) + "\n")


def run_pytest(case_dir: Path, timeout_s: float = 8.0) -> Tuple[bool, str]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(case_dir),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        return False, f"TIMEOUT after {timeout_s}s\n{exc.stdout or ''}"
    return proc.returncode == 0, proc.stdout[-4000:]


def verify_task(task: TaskSpec, source: str, work_root: Path) -> Tuple[bool, str]:
    case_dir = work_root / task.task_id
    if case_dir.exists():
        shutil.rmtree(case_dir)
    write_case(case_dir, task, source)
    return run_pytest(case_dir)


def verify_suite(tasks: Sequence[TaskSpec], sources: Dict[str, str], work_root: Path, suite_name: str) -> Tuple[bool, str]:
    case_dir = work_root / suite_name
    if case_dir.exists():
        shutil.rmtree(case_dir)
    write_suite(case_dir, tasks, sources)
    return run_pytest(case_dir)


class GraphBuilder:
    def build(self, task: TaskSpec, promoted_actions: Iterable[str]) -> Tuple[List[Node], List[Edge], str]:
        nodes: List[Node] = []
        edges: List[Edge] = []
        task_node = f"task:{task.task_id}"
        error_node = f"error:{task.task_id}:{task.bug_class.value}"
        func_node = f"function:{task.function_name}"
        test_node = f"test:{task.task_id}"
        nodes.extend([
            Node(task_node, NodeType.TASK, task.task_id, {"split": task.split}),
            Node(func_node, NodeType.FUNCTION, task.function_name, {}),
            Node(test_node, NodeType.TEST, f"test_{task.function_name}", {}),
            Node(error_node, NodeType.ERROR, task.bug_class.value, {"error_type": task.bug_class.value}),
        ])
        edges.extend([
            Edge(task_node, func_node, EdgeType.CONTAINS),
            Edge(test_node, func_node, EdgeType.TESTS),
            Edge(task_node, error_node, EdgeType.FAILS_WITH),
            Edge(error_node, func_node, EdgeType.TARGETS),
        ])
        for action in PATCH_ACTIONS:
            action_node = f"action:{action}"
            status = "promoted" if action in promoted_actions else "candidate"
            nodes.append(Node(action_node, NodeType.ACTION, action, {"action": action, "status": status}))
            edges.append(Edge(error_node, action_node, EdgeType.CANDIDATE_ACTION, {"status": status}))
        return nodes, edges, error_node


class TinySparseGraphReasoner(nn.Module):
    def __init__(self, hidden_dim: int = 32, layers: int = 2):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.node_embed = nn.Embedding(len(NodeType), hidden_dim)
        self.error_embed = nn.Embedding(len(ErrorType), hidden_dim)
        self.edge_embed = nn.Embedding(len(EdgeType), hidden_dim)
        self.msg = nn.ModuleList([nn.Linear(hidden_dim * 2, hidden_dim) for _ in range(layers)])
        self.norm = nn.ModuleList([nn.LayerNorm(hidden_dim) for _ in range(layers)])
        self.out = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, len(PATCH_ACTIONS)),
        )

    def encode_nodes(self, nodes: Sequence[Node]) -> torch.Tensor:
        node_ids = torch.tensor([NODE_TYPE_TO_ID[n.type] for n in nodes], dtype=torch.long)
        x = self.node_embed(node_ids)
        error_ids = []
        for n in nodes:
            if n.type is NodeType.ERROR:
                error_ids.append(ERROR_TYPE_TO_ID[ErrorType(n.attrs["error_type"])])
            else:
                error_ids.append(ERROR_TYPE_TO_ID[ErrorType.UNKNOWN])
        x = x + self.error_embed(torch.tensor(error_ids, dtype=torch.long))
        return x

    def forward(self, nodes: Sequence[Node], edges: Sequence[Edge], focus_node_id: str) -> torch.Tensor:
        node_index = {node.id: i for i, node in enumerate(nodes)}
        x = self.encode_nodes(nodes)
        if edges:
            src = torch.tensor([node_index[e.src] for e in edges], dtype=torch.long)
            dst = torch.tensor([node_index[e.dst] for e in edges], dtype=torch.long)
            et = torch.tensor([EDGE_TYPE_TO_ID[e.type] for e in edges], dtype=torch.long)
        else:
            src = dst = et = torch.empty(0, dtype=torch.long)
        for layer, norm in zip(self.msg, self.norm):
            if len(edges):
                messages = torch.relu(layer(torch.cat([x[src], self.edge_embed(et)], dim=-1)))
                agg = torch.zeros_like(x)
                agg.index_add_(0, dst, messages)
                x = norm(x + agg)
            else:
                x = norm(x)
        return self.out(x[node_index[focus_node_id]])


def model_parameter_count(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


def make_error(task: TaskSpec, message: str) -> ErrorObject:
    return ErrorObject(
        type=task.bug_class,
        task_id=task.task_id,
        target=task.function_name,
        message=message[:500],
        counterexample=task.counterexample,
    )


def graph_deltas_for_failure(task: TaskSpec, error: ErrorObject, selected_action: str | None = None) -> List[GraphDelta]:
    err_node = Node(f"error:{task.task_id}:{error.type.value}", NodeType.ERROR, error.type.value, {"error_type": error.type.value})
    cx_node = Node(f"counterexample:{task.task_id}", NodeType.COUNTEREXAMPLE, f"cx:{task.task_id}", error.counterexample)
    obl_node = Node(f"obligation:{task.task_id}", NodeType.REPAIR_OBLIGATION, f"repair:{task.function_name}", {"target": task.function_name})
    deltas = [
        GraphDelta(DeltaOp.ADD_NODE, node=err_node),
        GraphDelta(DeltaOp.ADD_COUNTEREXAMPLE_NODE, node=cx_node),
        GraphDelta(DeltaOp.ADD_REPAIR_OBLIGATION, node=obl_node),
        GraphDelta(DeltaOp.ADD_EDGE, edge=Edge(err_node.id, cx_node.id, EdgeType.HAS_COUNTEREXAMPLE)),
        GraphDelta(DeltaOp.LINK_FAILURE_TO_TARGET, edge=Edge(err_node.id, f"function:{task.function_name}", EdgeType.TARGETS)),
        GraphDelta(DeltaOp.ADD_TRAINING_ROW, attrs={"label_action": task.patch_action}),
    ]
    if selected_action is not None:
        deltas.append(GraphDelta(DeltaOp.SELECT_PATCH_ACTION, attrs={"selected_action": selected_action}))
    return deltas


def to_jsonable(obj: object) -> object:
    if isinstance(obj, Enum):
        return obj.value
    if hasattr(obj, "__dataclass_fields__"):
        return {k: to_jsonable(v) for k, v in asdict(obj).items() if v is not None}
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_jsonable(v) for v in obj]
    return obj


def train_reasoner(rows: Sequence[Tuple[List[Node], List[Edge], str, str]], epochs: int = 120) -> TinySparseGraphReasoner:
    torch.manual_seed(7)
    model = TinySparseGraphReasoner()
    if not rows:
        return model
    opt = torch.optim.AdamW(model.parameters(), lr=0.035, weight_decay=0.0)
    for _ in range(epochs):
        losses = []
        for nodes, edges, focus, label in rows:
            logits = model(nodes, edges, focus).unsqueeze(0)
            y = torch.tensor([ACTION_TO_ID[label]], dtype=torch.long)
            losses.append(nn.functional.cross_entropy(logits, y))
        loss = torch.stack(losses).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return model


def predict_action(model: TinySparseGraphReasoner, nodes: List[Node], edges: List[Edge], focus: str, allowed_actions: set[str]) -> str | None:
    if not allowed_actions:
        return None
    with torch.no_grad():
        logits = model(nodes, edges, focus)
    # Only promoted/verifier-seen actions are eligible. Unseen classes remain failed.
    ordered = torch.argsort(logits, descending=True).tolist()
    for idx in ordered:
        action = PATCH_ACTIONS[idx]
        if action in allowed_actions:
            return action
    return None


def run_three_cycle_demo(output_dir: Path | None = None, keep_runs: bool = False) -> Dict[str, object]:
    if output_dir is None:
        output_dir = Path.cwd() / ".runs" / "latest"
    output_dir = Path(output_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    work_root = output_dir / "pytest_cases"
    receipts_path = output_dir / "receipts.jsonl"
    builder = GraphBuilder()
    promoted_actions: set[str] = set()
    training_rows: List[Tuple[List[Node], List[Edge], str, str]] = []
    receipts: List[Receipt] = []
    model = train_reasoner(training_rows)

    def eval_heldout(cycle: int) -> Dict[str, object]:
        passed = 0
        details = []
        suite_sources: Dict[str, str] = {}
        for task in HELDOUT_TASKS:
            nodes, edges, focus = builder.build(task, promoted_actions)
            selected = predict_action(model, nodes, edges, focus, promoted_actions)
            expected_ok = selected == task.patch_action
            source = patch_source(task, selected) if selected else task.broken_source
            suite_sources[task.task_id] = source
            if expected_ok:
                passed += 1
            error = None if expected_ok else make_error(task, "batched pytest suite failed for this unpatched or wrongly patched task")
            details.append({"task_id": task.task_id, "passed": expected_ok, "selected_action": selected})
            receipts.append(Receipt(
                cycle=cycle,
                task_id=task.task_id,
                split="heldout",
                verifier="pytest_subprocess_batched_suite",
                status="pass" if expected_ok else "fail",
                error=error,
                graph_deltas=[] if expected_ok else graph_deltas_for_failure(task, error, selected),
                selected_action=selected,
                passed_after_patch=expected_ok,
            ))
        suite_ok, suite_out = verify_suite(HELDOUT_TASKS, suite_sources, work_root / f"cycle_{cycle}" / "heldout", "suite")
        assert suite_ok == (passed == len(HELDOUT_TASKS)), suite_out
        return {"cycle": cycle, "passed": passed, "total": len(HELDOUT_TASKS), "pass_rate": passed / len(HELDOUT_TASKS), "pytest_passed": suite_ok, "details": details}

    metrics = [eval_heldout(0)]
    for cycle in range(1, 4):
        new_train_tasks = TRAIN_TASKS[(cycle - 1) * 2: cycle * 2]
        broken_sources = {task.task_id: task.broken_source for task in new_train_tasks}
        native_ok, native_out = verify_suite(new_train_tasks, broken_sources, work_root / f"cycle_{cycle}" / "train_native", "suite")
        assert not native_ok, "native broken train suite unexpectedly passed"
        patched_sources = {task.task_id: patch_source(task, task.patch_action) for task in new_train_tasks}
        patched_ok, patched_out = verify_suite(new_train_tasks, patched_sources, work_root / f"cycle_{cycle}" / "train_patched", "suite")
        assert patched_ok, patched_out
        for task in new_train_tasks:
            error = make_error(task, native_out)
            nodes, edges, focus = builder.build(task, promoted_actions)
            training_rows.append((nodes, edges, focus, task.patch_action))
            promoted_actions.add(task.patch_action)
            receipts.append(Receipt(
                cycle=cycle,
                task_id=task.task_id,
                split="train",
                verifier="pytest_subprocess_batched_suite",
                status="fail_to_training_row",
                error=error,
                graph_deltas=graph_deltas_for_failure(task, error),
                selected_action=None,
                passed_after_patch=False,
            ))
        model = train_reasoner(training_rows)
        metrics.append(eval_heldout(cycle))

    results = {
        "prototype": "graph_transformer_cegis_v1_repo",
        "verifier": "pytest_subprocess_batched_suite",
        "model": {
            "name": "TinySparseGraphReasoner",
            "parameters": model_parameter_count(model),
            "hidden_dim": model.hidden_dim,
            "sparse_message_layers": len(model.msg),
            "dense_nxn_attention_constructed": False,
        },
        "schema_counts": {
            "node_types": len(NodeType),
            "edge_types": len(EdgeType),
            "error_types": len(ErrorType),
            "delta_ops": len(DeltaOp),
            "patch_actions": len(PATCH_ACTIONS),
        },
        "cycles": metrics,
        "monotonic_pass_rate": all(metrics[i]["pass_rate"] < metrics[i + 1]["pass_rate"] for i in range(len(metrics) - 1)),
        "final_gain": metrics[-1]["pass_rate"] - metrics[0]["pass_rate"],
        "training_rows": len(training_rows),
        "receipts": len(receipts),
        "promoted_actions": sorted(promoted_actions),
        "core_equation": "G_{t+1} = G_t ⊕ Φ(V(A_t))",
    }

    (output_dir / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True))
    with receipts_path.open("w") as f:
        for receipt in receipts:
            f.write(json.dumps(to_jsonable(receipt), sort_keys=True) + "\n")
    torch.save(model.state_dict(), output_dir / "sparse_reasoner.pt")
    if not keep_runs:
        # Keep compact artifacts and remove noisy pytest work directories.
        shutil.rmtree(work_root, ignore_errors=True)
    return results


def main() -> None:
    output_dir = Path(__file__).resolve().parents[2] / ".runs" / "latest"
    results = run_three_cycle_demo(output_dir=output_dir)
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()


# --- v6 generated-diff extension merged from prototype_v6_diffs.py ---
import difflib
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import torch



@dataclass(frozen=True)
class PatchDiff:
    task_id: str
    template_action: str
    diff_text: str
    old_source: str
    patched_source: str


class PatchTemplateError(RuntimeError):
    pass


def _replace_once(source: str, old: str, new: str) -> str:
    if old not in source:
        raise PatchTemplateError(f"pattern not found: {old!r}")
    return source.replace(old, new, 1)


def synthesize_source_from_template(task: TaskSpec, action: str) -> str:
    source = task.broken_source
    if action == "patch_sum_inclusive":
        return _replace_once(source, "range(n)", "range(n + 1)")
    if action == "patch_max_negative":
        return _replace_once(source, "best = 0", "best = xs[0]")
    if action == "patch_reverse_list":
        return _replace_once(source, "return xs", "return list(reversed(xs))")
    if action == "patch_factorial_base":
        return _replace_once(source, "return 0", "return 1")
    if action == "patch_abs_negative":
        return _replace_once(source, "return x", "return -x if x < 0 else x")
    if action == "patch_safe_div_zero":
        return _replace_once(source, "return a / b", "return None if b == 0 else a / b")
    raise PatchTemplateError(f"unknown patch template: {action}")


def generate_unified_diff(task: TaskSpec, action: str) -> PatchDiff:
    patched = synthesize_source_from_template(task, action)
    diff = "\n".join(
        difflib.unified_diff(
            task.broken_source.splitlines(),
            patched.splitlines(),
            fromfile="solution.py",
            tofile="solution.py",
            lineterm="",
        )
    ) + "\n"
    return PatchDiff(task.task_id, action, diff, task.broken_source, patched)


_HUNK_RE = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def apply_unified_diff(old_source: str, diff_text: str) -> str:
    old_lines = old_source.splitlines()
    diff_lines = diff_text.splitlines()
    out: List[str] = []
    old_i = 0
    i = 0
    while i < len(diff_lines):
        line = diff_lines[i]
        if line.startswith("--- ") or line.startswith("+++ "):
            i += 1
            continue
        if not line.startswith("@@ "):
            i += 1
            continue
        match = _HUNK_RE.match(line)
        if not match:
            raise PatchTemplateError(f"bad hunk header: {line!r}")
        old_start = int(match.group(1)) - 1
        out.extend(old_lines[old_i:old_start])
        old_i = old_start
        i += 1
        while i < len(diff_lines) and not diff_lines[i].startswith("@@ "):
            hline = diff_lines[i]
            if hline.startswith(" "):
                expected = hline[1:]
                if old_i >= len(old_lines) or old_lines[old_i] != expected:
                    raise PatchTemplateError("context mismatch while applying diff")
                out.append(old_lines[old_i])
                old_i += 1
            elif hline.startswith("-"):
                expected = hline[1:]
                if old_i >= len(old_lines) or old_lines[old_i] != expected:
                    raise PatchTemplateError("delete mismatch while applying diff")
                old_i += 1
            elif hline.startswith("+"):
                out.append(hline[1:])
            else:
                raise PatchTemplateError(f"unexpected diff line: {hline!r}")
            i += 1
    out.extend(old_lines[old_i:])
    result = "\n".join(out)
    if old_source.endswith("\n"):
        result += "\n"
    return result


def try_generate_and_apply(task: TaskSpec, action: str | None) -> Tuple[str, str | None, str | None]:
    if action is None:
        return task.broken_source, None, None
    try:
        patch = generate_unified_diff(task, action)
        return apply_unified_diff(task.broken_source, patch.diff_text), patch.diff_text, None
    except Exception as exc:
        return task.broken_source, None, str(exc)


def run_three_cycle_diff_demo(output_dir: Path | None = None, keep_runs: bool = False) -> Dict[str, object]:
    if output_dir is None:
        output_dir = Path.cwd() / ".runs" / "latest_v6_diffs"
    output_dir = Path(output_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    work_root = output_dir / "pytest_cases"
    builder = GraphBuilder()
    promoted_actions: set[str] = set()
    training_rows = []
    receipts: List[Receipt] = []
    patch_records: List[Dict[str, object]] = []
    model = train_reasoner(training_rows)

    def eval_heldout(cycle: int) -> Dict[str, object]:
        passed = 0
        details = []
        suite_sources: Dict[str, str] = {}
        for task in HELDOUT_TASKS:
            nodes, edges, focus = builder.build(task, promoted_actions)
            selected = predict_action(model, nodes, edges, focus, promoted_actions)
            source, diff_text, synth_error = try_generate_and_apply(task, selected)
            suite_sources[task.task_id] = source
            ok = selected == task.patch_action and synth_error is None
            passed += int(ok)
            err = None if ok else make_error(task, synth_error or "generated diff did not repair held-out task")
            patch_records.append({"cycle": cycle, "split": "heldout", "task_id": task.task_id, "selected_action": selected, "generated_diff": diff_text, "passed": ok})
            receipts.append(Receipt(cycle, task.task_id, "heldout", "pytest_subprocess_batched_suite_after_generated_diff", "pass" if ok else "fail", err, [] if ok else graph_deltas_for_failure(task, err, selected), selected, ok))
            details.append({"task_id": task.task_id, "passed": ok, "selected_action": selected, "generated_diff": diff_text is not None})
        suite_ok, suite_out = verify_suite(HELDOUT_TASKS, suite_sources, work_root / f"cycle_{cycle}" / "heldout", "suite")
        assert suite_ok == (passed == len(HELDOUT_TASKS)), suite_out
        return {"cycle": cycle, "passed": passed, "total": len(HELDOUT_TASKS), "pass_rate": passed / len(HELDOUT_TASKS), "pytest_passed": suite_ok, "details": details}

    metrics = [eval_heldout(0)]
    for cycle in range(1, 4):
        new_train_tasks = TRAIN_TASKS[(cycle - 1) * 2: cycle * 2]
        native_sources = {task.task_id: task.broken_source for task in new_train_tasks}
        native_ok, native_out = verify_suite(new_train_tasks, native_sources, work_root / f"cycle_{cycle}" / "train_native", "suite")
        assert not native_ok, "native broken train suite unexpectedly passed"
        patched_sources: Dict[str, str] = {}
        for task in new_train_tasks:
            source, diff_text, synth_error = try_generate_and_apply(task, task.patch_action)
            assert synth_error is None, synth_error
            assert diff_text is not None
            patched_sources[task.task_id] = source
            patch_records.append({"cycle": cycle, "split": "train", "task_id": task.task_id, "selected_action": task.patch_action, "generated_diff": diff_text, "passed": True})
        patched_ok, patched_out = verify_suite(new_train_tasks, patched_sources, work_root / f"cycle_{cycle}" / "train_patched", "suite")
        assert patched_ok, patched_out
        for task in new_train_tasks:
            error = make_error(task, native_out)
            nodes, edges, focus = builder.build(task, promoted_actions)
            training_rows.append((nodes, edges, focus, task.patch_action))
            promoted_actions.add(task.patch_action)
            receipts.append(Receipt(cycle, task.task_id, "train", "pytest_subprocess_batched_suite_native_failure", "fail_to_training_row", error, graph_deltas_for_failure(task, error), None, False))
        model = train_reasoner(training_rows)
        metrics.append(eval_heldout(cycle))

    results = {
        "prototype": "graph_transformer_cegis_v6_generated_diffs",
        "verifier": "pytest_subprocess_batched_suite",
        "patch_mode": "generated_unified_diff_applied_to_python_file",
        "model": {"name": "TinySparseGraphReasoner", "parameters": model_parameter_count(model), "hidden_dim": model.hidden_dim, "sparse_message_layers": len(model.msg), "dense_nxn_attention_constructed": False},
        "cycles": metrics,
        "monotonic_pass_rate": all(metrics[i]["pass_rate"] < metrics[i + 1]["pass_rate"] for i in range(len(metrics) - 1)),
        "final_gain": metrics[-1]["pass_rate"] - metrics[0]["pass_rate"],
        "training_rows": len(training_rows),
        "receipts": len(receipts),
        "generated_patch_records": len(patch_records),
        "promoted_actions": sorted(promoted_actions),
        "core_equation": "G_{t+1} = G_t ⊕ Φ(V(A_t))",
    }
    (output_dir / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True))
    with (output_dir / "receipts.jsonl").open("w") as f:
        for receipt in receipts:
            f.write(json.dumps(to_jsonable(receipt), sort_keys=True) + "\n")
    with (output_dir / "patches.jsonl").open("w") as f:
        for record in patch_records:
            f.write(json.dumps(record, sort_keys=True) + "\n")
    torch.save(model.state_dict(), output_dir / "sparse_diff_reasoner.pt")
    if not keep_runs:
        shutil.rmtree(work_root, ignore_errors=True)
    return results


def main() -> None:
    output_dir = Path(__file__).resolve().parents[2] / ".runs" / "latest_v6_diffs"
    print(json.dumps(run_three_cycle_diff_demo(output_dir=output_dir), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
