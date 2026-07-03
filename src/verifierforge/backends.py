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
                            "verification_mode": "finite_enumeration",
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
    """Optional symbolic verifier for integer-range obligations.

    Contiguous specs are checked as interval implications over unbounded
    integers.  Non-contiguous specs fall back to SMT over the finite universe.
    Both paths emit the same typed counterexample schema.
    """

    name: str = "z3_integer_range"

    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult:
        try:
            import z3  # type: ignore
        except ModuleNotFoundError as exc:  # pragma: no cover - depends on host env
            raise RuntimeError("Z3 backend requires optional dependency: z3-solver") from exc

        results: list[ObligationResult] = []
        modes: list[str] = []
        for obligation in obligations:
            x = z3.Int(obligation.hypothesis.variable)
            hypothesis_formula = z3.And(x >= obligation.hypothesis.lower, x <= obligation.hypothesis.upper)
            spec_formula, domain_formula, mode = self._spec_and_domain(z3, x, obligation)
            modes.append(mode)

            if obligation.kind == "coverage":
                query = z3.And(domain_formula, spec_formula, z3.Not(hypothesis_formula))
                failures = self._model_failure(z3, x, obligation, query, expected=True, mode=mode)
            elif obligation.kind == "soundness":
                query = z3.And(domain_formula, hypothesis_formula, z3.Not(spec_formula))
                failures = self._model_failure(z3, x, obligation, query, expected=False, mode=mode)
            else:  # pragma: no cover - Literal guard
                raise ValueError(f"unsupported obligation kind: {obligation.kind}")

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
            metadata={
                "backend": self.name,
                "obligation_count": len(results),
                "verification_modes": tuple(sorted(set(modes))),
            },
        )

    def _spec_and_domain(self, z3_module, x, obligation: ProofObligation):
        spec_kind = str(obligation.spec.get("spec_kind", "finite_set"))
        if spec_kind == "integer_interval":
            valid_lower = int(obligation.spec["valid_lower"])
            valid_upper = int(obligation.spec["valid_upper"])
            return (
                z3_module.And(x >= valid_lower, x <= valid_upper),
                z3_module.BoolVal(True),
                "symbolic_interval",
            )

        universe_min = int(obligation.spec.get("universe_min", min(obligation.values) if obligation.values else 0))
        universe_max = int(obligation.spec.get("universe_max", max(obligation.values) if obligation.values else 0))
        valid_values = tuple(int(value) for value in obligation.spec.get("valid_values", ()))
        if valid_values:
            spec_formula = z3_module.Or([x == value for value in valid_values])
        else:
            spec_formula = z3_module.BoolVal(False)
        domain_formula = z3_module.And(x >= universe_min, x <= universe_max)
        return spec_formula, domain_formula, "finite_set_smt"

    def _model_failure(
        self,
        z3_module,
        x,
        obligation: ProofObligation,
        query,
        *,
        expected: bool,
        mode: str,
    ) -> list[dict[str, object]]:
        solver = z3_module.Solver()
        solver.add(query)
        result = solver.check()
        if result == z3_module.unsat:
            return []
        if result == z3_module.unknown:
            raise RuntimeError(f"Z3 returned unknown: {solver.reason_unknown()}")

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
                "verification_mode": mode,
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
