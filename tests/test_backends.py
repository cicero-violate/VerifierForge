from __future__ import annotations

import pytest

from verifierforge import (
    DomainProblem,
    FiniteIntegerVerifierBackend,
    ReasoningGraph,
    Z3IntegerRangeVerifierBackend,
    closure_step,
    propose_hypothesis,
    resolve_backend,
)
from verifierforge.cli import main, run_integer_demo
from verifierforge.obligations import decompose
from verifierforge.verifier import verify


def make_problem() -> DomainProblem:
    return DomainProblem(
        name="ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=-2,
        universe_max=12,
    )


def test_resolve_backend_defaults_to_finite() -> None:
    backend = resolve_backend()

    assert isinstance(backend, FiniteIntegerVerifierBackend)
    assert backend.name == "finite_integer_range"


def test_resolve_backend_accepts_aliases() -> None:
    assert isinstance(resolve_backend("finite"), FiniteIntegerVerifierBackend)
    assert isinstance(resolve_backend("finite-integer-range"), FiniteIntegerVerifierBackend)
    assert isinstance(resolve_backend("z3"), Z3IntegerRangeVerifierBackend)


def test_verify_uses_backend_contract() -> None:
    problem = make_problem()
    hypothesis = propose_hypothesis(problem, lower=0, upper=8)
    obligations = decompose(problem, hypothesis)

    result = verify(obligations, backend=FiniteIntegerVerifierBackend())

    assert result.verifier == "finite_integer_range"
    assert result.status == "fail"
    assert result.metadata["backend"] == "finite_integer_range"


def test_closure_accepts_backend_instance() -> None:
    problem = make_problem()
    hypothesis = propose_hypothesis(problem, lower=0, upper=8)

    result = closure_step(problem, hypothesis, ReasoningGraph(), backend=FiniteIntegerVerifierBackend())

    assert result.verifier_before.verifier == "finite_integer_range"
    assert result.receipt.promoted is True


def test_cli_backend_finite(capsys) -> None:
    exit_code = main(["run-integer", "--backend", "finite", "--lower", "0", "--upper", "8"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "gate accepted=True promotable=True" in captured.out


def test_run_integer_demo_backend_name() -> None:
    result = run_integer_demo(lower=0, upper=8, backend="finite")

    assert result.verifier_before.verifier == "finite_integer_range"


def test_unknown_backend_rejected() -> None:
    with pytest.raises(ValueError, match="unknown verifier backend"):
        resolve_backend("not-a-backend")


def test_z3_backend_is_optional() -> None:
    try:
        import z3  # type: ignore  # noqa: F401
    except ModuleNotFoundError:
        problem = make_problem()
        hypothesis = propose_hypothesis(problem, lower=0, upper=8)
        obligations = decompose(problem, hypothesis)
        with pytest.raises(RuntimeError, match="z3-solver"):
            Z3IntegerRangeVerifierBackend().verify(obligations)
    else:
        problem = make_problem()
        hypothesis = propose_hypothesis(problem, lower=0, upper=8)
        obligations = decompose(problem, hypothesis)
        result = Z3IntegerRangeVerifierBackend().verify(obligations)
        assert result.status == "fail"
        assert result.verifier == "z3_integer_range"


def test_z3_symbolic_interval_detects_out_of_universe_false_positive() -> None:
    pytest.importorskip("z3")
    problem = DomainProblem(
        name="symbolic_ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=0,
        universe_max=10,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=11, name="too_wide_symbolic")

    result = closure_step(problem, hypothesis, backend=Z3IntegerRangeVerifierBackend())

    assert result.verifier_before.status == "fail"
    assert result.verifier_before.metadata["verification_modes"] == ("symbolic_interval",)
    assert any(item.kind == "false_positive" for item in result.counterexamples)
    assert result.repair_result.repaired.upper == 10
    assert result.receipt.status_after == "pass"
    assert result.receipt.promoted is True


def test_finite_backend_only_checks_declared_universe_boundary() -> None:
    problem = DomainProblem(
        name="finite_ten_range",
        variable="x",
        valid_values=tuple(range(0, 11)),
        universe_min=0,
        universe_max=10,
    )
    hypothesis = propose_hypothesis(problem, lower=0, upper=11, name="too_wide_outside_universe")
    obligations = decompose(problem, hypothesis)

    result = FiniteIntegerVerifierBackend().verify(obligations)

    assert result.status == "pass"
    assert result.metadata["backend"] == "finite_integer_range"
