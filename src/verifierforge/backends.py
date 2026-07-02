"""Verifier backend abstractions.

The closure pipeline should depend on a verifier contract, not one solver.
This module defines that contract and provides two integer-range backends:

- ``FiniteIntegerVerifierBackend``: always available, brute-force over the
  finite universe carried by each proof obligation.
- ``Z3IntegerRangeVerifierBackend``: optional, lazy-imports ``z3`` and uses SMT
  queries to find symbolic counterexamples when ``z3-solver`` is installed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from .contracts import ObligationResult, ProofObligation, VerifierResult


@runtime_checkable
class VerifierBackend(Protocol):
    """Verifier interface consumed by the closure loop."""

    name: str

    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult:
        """Verify proof obligations and return structured verifier output."""


@dataclass(frozen=True)
class FiniteIntegerVerifierBackend:
    """Deterministic finite-domain verifier."""

    name: str = "finite_integer_range"

    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult:
        results: list[ObligationResult] = []
        for obligation in obligations:
            failures: list[dict[str, object]] = []
            expected = obligation.kind == "coverage"
            for value in obligation.values:
                observed = obligation.hypothesis.contains(value)
                if observed != expected:
                    failures.append(
                        {
                            "variable": obligation.hypothesis.variable,
                            "value": value,
                            "expected": expected,
                            "observed": observed,
                            "hypothesis_id": obligation.hypothesis.id,
                            "hypothesis_expression": obligation.hypothesis.expression(),
                            "backend": self.name,
                        }
                    )
            results.append(
                ObligationResult(
                    obligation_id=obligation.id,
                    kind=obligation.kind,
                    status="fail" if failures else "pass",
                    checked_values=len(obligation.values),
                    failures=tuple(failures),
                )
            )

        status = "fail" if any(result.status == "fail" for result in results) else "pass"
        return VerifierResult(
            verifier=self.name,
            status=status,
            obligation_results=tuple(results),
            metadata={"backend": self.name, "obligation_count": len(results)},
        )


@dataclass(frozen=True)
class Z3IntegerRangeVerifierBackend:
    """Optional Z3 verifier for integer-range obligations.

    It currently targets the same contiguous finite integer-range contract as
    the first VerifierForge domain.  This preserves identical counterexample
    schemas while upgrading the search primitive from value enumeration to SMT.
    """

    name: str = "z3_integer_range"

    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult:
        try:
            import z3  # type: ignore
        except ModuleNotFoundError as exc:  # pragma: no cover - depends on host env
            raise RuntimeError("Z3 backend requires optional dependency: z3-solver") from exc

        results: list[ObligationResult] = []
        for obligation in obligations:
            x = z3.Int(obligation.hypothesis.variable)
            hypothesis_formula = z3.And(x >= obligation.hypothesis.lower, x <= obligation.hypothesis.upper)

            if obligation.kind == "coverage":
                if not obligation.values:
                    failures: list[dict[str, object]] = []
                    checked_values = 0
                else:
                    spec_formula = z3.Or([x == value for value in obligation.values])
                    query = z3.And(spec_formula, z3.Not(hypothesis_formula))
                    failures = self._model_failure(z3, x, obligation, query, expected=True)
                    checked_values = len(obligation.values)
            elif obligation.kind == "soundness":
                if not obligation.values:
                    failures = []
                    checked_values = 0
                else:
                    invalid_formula = z3.Or([x == value for value in obligation.values])
                    query = z3.And(invalid_formula, hypothesis_formula)
                    failures = self._model_failure(z3, x, obligation, query, expected=False)
                    checked_values = len(obligation.values)
            else:  # pragma: no cover - Literal guard
                raise ValueError(f"unsupported obligation kind: {obligation.kind}")

            results.append(
                ObligationResult(
                    obligation_id=obligation.id,
                    kind=obligation.kind,
                    status="fail" if failures else "pass",
                    checked_values=checked_values,
                    failures=tuple(failures),
                )
            )

        status = "fail" if any(result.status == "fail" for result in results) else "pass"
        return VerifierResult(
            verifier=self.name,
            status=status,
            obligation_results=tuple(results),
            metadata={"backend": self.name, "obligation_count": len(results)},
        )

    def _model_failure(self, z3_module, x, obligation: ProofObligation, query, *, expected: bool) -> list[dict[str, object]]:
        solver = z3_module.Solver()
        solver.add(query)
        result = solver.check()
        if result == z3_module.unsat:
            return []
        if result == z3_module.unknown:
            return [
                {
                    "variable": obligation.hypothesis.variable,
                    "value": None,
                    "expected": expected,
                    "observed": None,
                    "hypothesis_id": obligation.hypothesis.id,
                    "hypothesis_expression": obligation.hypothesis.expression(),
                    "backend": self.name,
                    "solver_status": "unknown",
                    "reason": str(solver.reason_unknown()),
                }
            ]

        model = solver.model()
        value = model[x]
        if value is None:
            raise RuntimeError("Z3 returned sat without assigning the hypothesis variable")
        counterexample_value = int(value.as_long())
        observed = obligation.hypothesis.contains(counterexample_value)
        return [
            {
                "variable": obligation.hypothesis.variable,
                "value": counterexample_value,
                "expected": expected,
                "observed": observed,
                "hypothesis_id": obligation.hypothesis.id,
                "hypothesis_expression": obligation.hypothesis.expression(),
                "backend": self.name,
                "solver_status": "sat",
            }
        ]


def resolve_backend(backend: VerifierBackend | str | None = None) -> VerifierBackend:
    """Resolve backend names to backend instances."""

    if backend is None:
        return FiniteIntegerVerifierBackend()
    if isinstance(backend, str):
        normalized = backend.strip().lower().replace("-", "_")
        if normalized in {"finite", "finite_integer", "finite_integer_range"}:
            return FiniteIntegerVerifierBackend()
        if normalized in {"z3", "z3_integer", "z3_integer_range"}:
            return Z3IntegerRangeVerifierBackend()
        raise ValueError(f"unknown verifier backend: {backend}")
    return backend
