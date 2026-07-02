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
  src/
    verifierforge/
      __init__.py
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
```

## Closure function

```python
def closure_step(problem, hypothesis, verifier, graph):
    obligations = decompose(hypothesis)
    verifier_result = verify(problem, obligations, verifier)
    counterexamples = extract_counterexamples(verifier_result)
    delta = build_graph_delta(hypothesis, obligations, verifier_result, counterexamples)
    repair_obligation = build_repair_obligation(hypothesis, counterexamples, delta)
    repaired_hypothesis = repair(problem, hypothesis, repair_obligation)
    receipt = verify_repair(problem, repaired_hypothesis, verifier, delta)
    training_row = emit_training_row(problem, hypothesis, receipt)
    next_graph = merge_graph_delta(graph, delta, receipt)
    return next_graph, repaired_hypothesis, receipt, training_row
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
| `src/verifierforge/hypothesis.py` | `propose_hypothesis()` | Create or normalize candidate hypotheses. |
| `src/verifierforge/obligations.py` | `decompose()` | Split a hypothesis into proof obligations. |
| `src/verifierforge/verifier.py` | `verify()` | Run the selected verifier and return structured results. |
| `src/verifierforge/counterexample.py` | `extract_counterexamples()` | Convert verifier failures into typed counterexample objects. |
| `src/verifierforge/graph_delta.py` | `build_graph_delta()` | Convert verifier output into canonical graph updates. |
| `src/verifierforge/repair.py` | `build_repair_obligation()`, `repair()` | Convert counterexamples into repair tasks and repaired hypotheses. |
| `src/verifierforge/receipt.py` | `verify_repair()` | Emit immutable receipts for attempts, failures, repairs, and verification status. |
| `src/verifierforge/training_row.py` | `emit_training_row()` | Convert verified closure traces into JSONL-ready training rows. |
| `tests/test_closure_loop.py` | `test_one_verified_closure()` | Prove the full loop works for one bounded fixture. |
| `examples/z3_integer_loop.py` | `main()` | Demonstrate the integer/Z3 closure path. |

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

## Promotion rule

A trace may be promoted only when:

```text
schema_valid == true
verifier_ran == true
repair_attempted == true
receipt_emitted == true
training_row_emitted == true
```

A repaired hypothesis may be promoted only when:

```text
repair_verified == true
```

## Boundaries

VerifierForge should stay focused on:

- verifier feedback
- typed counterexamples
- graph deltas
- repair obligations
- receipts
- training-row emission

VerifierForge should avoid, until the closure loop is proven:

- full model training
- large graph-transformer work
- production runtime integration
- broad multi-domain support
- LatticeForge coupling
