"""Command line entrypoint for VerifierForge."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Sequence

from .closure import ClosureResult, closure_step
from .backends import resolve_backend
from .contracts import DomainProblem, ReasoningGraph, to_jsonable
from .export import write_closure_bundle
from .hypothesis import propose_hypothesis
from .validation import gate_summary, validate_closure_result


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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        args = parser.parse_args(["run-integer"])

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
