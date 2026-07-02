"""Verifier dispatch for proof obligations."""

from __future__ import annotations

from .backends import VerifierBackend, resolve_backend
from .contracts import ProofObligation, VerifierResult


def verify(
    obligations: tuple[ProofObligation, ...],
    *,
    backend: VerifierBackend | str | None = None,
    verifier: str | None = None,
) -> VerifierResult:
    """Verify obligations through a backend.

    ``verifier`` is retained as a compatibility alias for the original finite
    verifier name.  New code should pass ``backend``.
    """

    selected = resolve_backend(backend or verifier)
    return selected.verify(obligations)
