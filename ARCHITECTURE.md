# VerifierForge Architecture

## Purpose

VerifierForge is the minimal end-to-end kernel for verifier-owned error closure.

The project exists to prove that verifier failures can be converted into reusable reasoning structure:

```text
failure
→ typed counterexample
→ graph delta
→ repair obligation
→ verified repair
→ receipt
→ training row
```

## System tree

```text
VerifierForge/
  README.md
  ARCHITECTURE.md
  LICENSE
  pyproject.toml
  src/
    verifierforge/
      __init__.py
      closure.py
      contracts.py
      hypothesis.py
      obligations.py
      verifier.py
      counterexample.py
      graph_delta.py
      repair.py
      receipt.py
      training_row.py
  tests/
    test_closure_loop.py
  examples/
    z3_integer_loop.py
    integer_loop.py
```

## Closure function

```python
def closure_step(problem, hypothesis, graph=None):
    obligations = decompose(problem, hypothesis)
    verifier_before = verify(obligations)
    counterexamples = extract_counterexamples(verifier_before)
    graph_delta = build_graph_delta(hypothesis, obligations, verifier_before, counterexamples)
    repair_obligation = build_repair_obligation(hypothesis, counterexamples, graph_delta)
    repair_result = repair(problem, hypothesis, repair_obligation)
    receipt = verify_repair(problem, hypothesis, repair_result.repaired, verifier_before, graph_delta, repair_obligation)
    training_row = emit_training_row(problem, hypothesis, receipt)
    graph_after = merge_graph_delta(graph, graph_delta, receipt)
    return ClosureResult(...)
```

Core fixed point:

```text
G_{t+1} = G_t ⊕ Φ(V(A_t))
```

Repair target:

```text
R : (H_t, O_t, V_t, C_t) -> H_{t+1}
```

## Files

| File | Function | Responsibility |
| --- | --- | --- |
| `src/verifierforge/contracts.py` | dataclasses, `stable_id()`, `stable_json()` | Canonical schemas and deterministic ids. |
| `src/verifierforge/closure.py` | `closure_step()` | Orchestrates one complete verifier-owned closure step. |
| `src/verifierforge/hypothesis.py` | `propose_hypothesis()`, `normalize_hypothesis()` | Create or normalize candidate hypotheses. |
| `src/verifierforge/obligations.py` | `decompose()` | Split a hypothesis into coverage and soundness obligations. |
| `src/verifierforge/verifier.py` | `verify()` | Run the finite verifier and return structured results. |
| `src/verifierforge/counterexample.py` | `extract_counterexamples()` | Convert verifier failures into typed counterexample objects. |
| `src/verifierforge/graph_delta.py` | `build_graph_delta()`, `merge_graph_delta()` | Convert verifier output into graph updates and merge them. |
| `src/verifierforge/repair.py` | `build_repair_obligation()`, `repair()` | Convert counterexamples into repair tasks and repaired hypotheses. |
| `src/verifierforge/receipt.py` | `verify_repair()` | Re-run verification and emit immutable receipts. |
| `src/verifierforge/training_row.py` | `emit_training_row()` | Convert closure traces into JSONL-ready training rows. |
| `tests/test_closure_loop.py` | `test_one_verified_closure_*()` | Prove the full loop works for bounded fixtures. |
| `examples/z3_integer_loop.py` | `main()` | Demonstrate the integer closure path. |

## Current domain

The first domain is finite integer-range verification.

Problem:

```text
valid_values = {0, 1, ..., 10}
universe = {-2, -1, 0, ..., 12}
```

Hypothesis:

```text
lower <= x <= upper
```

Obligations:

```text
coverage:  every valid value must be accepted
soundness: every invalid universe value must be rejected
```

Counterexamples:

```text
false_negative: valid value rejected by hypothesis
false_positive: invalid value accepted by hypothesis
```

Promotion rule:

```text
repair_verified == true
```

## Data contract

Minimum closure record:

```json
{
  "problem": "...",
  "hypothesis": "...",
  "obligations": [],
  "verifier_result": {},
  "counterexamples": [],
  "graph_delta": {},
  "repair_obligation": {},
  "repaired_hypothesis": "...",
  "receipt": {},
  "training_row": {}
}
```

## Boundaries

VerifierForge should stay focused on:

- verifier feedback
- typed counterexamples
- graph deltas
- repair obligations
- receipts
- training-row emission

VerifierForge should avoid, until the closure loop is stronger:

- full model training
- large graph-transformer work
- production runtime integration
- broad multi-domain support
- LatticeForge coupling
