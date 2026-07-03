"""Command line entrypoint for VerifierForge."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Sequence

from .closure import ClosureResult, closure_step
from .backends import resolve_backend
from .code import code_repair_step, code_repair_summary, code_summary, demo_code_hypothesis, demo_code_problem, verify_code_candidate
from .contracts import DomainProblem, ReasoningGraph, stable_json, to_jsonable
from .export import write_closure_bundle, write_code_repair_bundle
from .hypothesis import propose_hypothesis
from .validation import gate_summary, validate_closure_result, validate_code_repair_result


def run_integer_demo(
    *,
    lower: int,
    upper: int,
    universe_min: int = -2,
    universe_max: int = 12,
    valid_min: int = 0,
    valid_max: int = 10,
    backend: str = "finite",
) -> ClosureResult:
    """Run the default finite integer closure demo."""

    problem = DomainProblem(
        name="integer_range_demo",
        variable="x",
        valid_values=tuple(range(valid_min, valid_max + 1)),
        universe_min=universe_min,
        universe_max=universe_max,
    )
    hypothesis = propose_hypothesis(problem, lower=lower, upper=upper, name="cli_hypothesis")
    return closure_step(problem, hypothesis, ReasoningGraph(), backend=resolve_backend(backend))


def load_dotenv(path: str | Path = ".env") -> None:
    """Load simple KEY=VALUE pairs into the process environment if absent."""

    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verifierforge", description="Run verifier-owned closure demos.")
    subcommands = parser.add_subparsers(dest="command")

    run = subcommands.add_parser("run-integer", help="Run finite integer-range closure.")
    run.add_argument("--lower", type=int, default=0, help="Initial hypothesis lower bound.")
    run.add_argument("--upper", type=int, default=8, help="Initial hypothesis upper bound.")
    run.add_argument("--valid-min", type=int, default=0, help="Minimum valid value.")
    run.add_argument("--valid-max", type=int, default=10, help="Maximum valid value.")
    run.add_argument("--universe-min", type=int, default=-2, help="Minimum finite universe value.")
    run.add_argument("--universe-max", type=int, default=12, help="Maximum finite universe value.")
    run.add_argument("--backend", choices=("finite", "z3"), default=os.getenv("VERIFIERFORGE_BACKEND", "finite"), help="Verifier backend to use.")
    env_out_dir = os.getenv("VERIFIERFORGE_OUT_DIR")
    run.add_argument("--out-dir", type=Path, default=Path(env_out_dir) if env_out_dir else None, help="Optional directory for receipt/training/graph/gate artifacts.")
    run.add_argument("--json", action="store_true", help="Print full JSON summary instead of compact text.")


    code = subcommands.add_parser("run-code", help="Run pytest/code verifier demo.")
    code.add_argument("--variant", choices=("bad", "good"), default="bad", help="Demo candidate variant.")
    code.add_argument("--out-dir", type=Path, default=None, help="Optional directory for code verification artifacts.")
    code.add_argument("--json", action="store_true", help="Print JSON summary.")


    repair = subcommands.add_parser("repair-code", help="Run deterministic pytest/code repair demo.")
    repair.add_argument("--variant", choices=("bad", "good"), default="bad", help="Demo candidate variant.")
    repair.add_argument("--out-dir", type=Path, default=None, help="Optional directory for code repair artifacts.")
    repair.add_argument("--json", action="store_true", help="Print JSON summary.")


    graph = subcommands.add_parser("run-graph-cegis", help="Run merged sparse graph-transformer CEGIS demo.")
    graph.add_argument("--out-dir", type=Path, default=Path("runs/graph-cegis-demo"), help="Output directory for graph CEGIS artifacts.")
    graph.add_argument("--keep-runs", action="store_true", help="Keep temporary pytest case directories inside the output bundle.")
    graph.add_argument("--json", action="store_true", help="Print JSON summary.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        args = parser.parse_args(["run-integer"])

    if args.command == "run-graph-cegis":
        from .graph_cegis import run_three_cycle_diff_demo

        results = run_three_cycle_diff_demo(args.out_dir, keep_runs=args.keep_runs)
        if args.json:
            print(json.dumps(results, indent=2, sort_keys=True))
        else:
            print(f"graph_cegis prototype={results['prototype']}")
            print(f"monotonic_pass_rate={results['monotonic_pass_rate']} final_gain={results['final_gain']}")
            print(f"training_rows={results['training_rows']} receipts={results['receipts']} patches={results['generated_patch_records']}")
            print(f"out_dir={args.out_dir}")
        return 0 if results.get("monotonic_pass_rate") else 1

    if args.command == "run-code":
        problem = demo_code_problem()
        hypothesis = demo_code_hypothesis(variant=args.variant)
        code_result = verify_code_candidate(problem, hypothesis)
        summary = code_summary(code_result)
        if args.out_dir:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            (args.out_dir / "summary.json").write_text(stable_json(summary) + "\n", encoding="utf-8")
            (args.out_dir / "training.jsonl").write_text(code_result.training_row.to_json() + "\n", encoding="utf-8")
            (args.out_dir / "graph_delta.json").write_text(stable_json(code_result.graph_delta) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            print(f"code variant={args.variant} status={code_result.verifier_result.status}")
            print(f"counterexamples={len(code_result.counterexamples)}")
            print(f"training_row={code_result.training_row.id}")
            if args.out_dir:
                print(f"out_dir={args.out_dir}")
        return 0 if code_result.verifier_result.status == "pass" else 1

    if args.command == "repair-code":
        problem = demo_code_problem()
        hypothesis = demo_code_hypothesis(variant=args.variant)
        repair_result = code_repair_step(problem, hypothesis)
        report = validate_code_repair_result(repair_result)
        summary = {**code_repair_summary(repair_result), "gate": gate_summary(report)}
        if args.out_dir:
            write_code_repair_bundle(args.out_dir, repair_result, report)
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            print(f"code repair variant={args.variant} before={repair_result.verification_before.verifier_result.status} after={repair_result.verification_after.verifier_result.status}")
            print(f"strategy={summary['repair_strategy']} changed={summary['changed']}")
            print(f"promoted={repair_result.receipt.promoted} gate accepted={report.accepted} promotable={report.promotable} errors={report.metadata['error_count']}")
            if args.out_dir:
                print(f"out_dir={args.out_dir}")
        return 0 if report.accepted else 1

    if args.command != "run-integer":  # pragma: no cover - argparse blocks this
        parser.error(f"unknown command: {args.command}")

    result = run_integer_demo(
        lower=args.lower,
        upper=args.upper,
        universe_min=args.universe_min,
        universe_max=args.universe_max,
        valid_min=args.valid_min,
        valid_max=args.valid_max,
        backend=args.backend,
    )
    report = validate_closure_result(result)
    written = write_closure_bundle(args.out_dir, result, report) if args.out_dir else {}

    summary = {
        "before": result.hypothesis_before.expression(),
        "before_status": result.verifier_before.status,
        "counterexample_count": len(result.counterexamples),
        "after": result.repair_result.repaired.expression(),
        "after_status": result.receipt.status_after,
        "promoted": result.receipt.promoted,
        "backend": result.verifier_before.verifier,
        "gate": gate_summary(report),
        "written": {key: str(path) for key, path in written.items()},
    }

    if args.json:
        print(json.dumps({**summary, "counterexamples": to_jsonable(result.counterexamples)}, indent=2, sort_keys=True))
    else:
        print(f"before={summary['before']} status={summary['before_status']}")
        print(f"counterexamples={summary['counterexample_count']}")
        print(f"after={summary['after']} status={summary['after_status']} promoted={summary['promoted']}")
        print(f"gate accepted={report.accepted} promotable={report.promotable} errors={report.metadata['error_count']}")
        if written:
            print(f"out_dir={args.out_dir}")
    return 0 if report.accepted else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
