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
      backends.py
      code.py
      graph_cegis.py
      hypothesis.py
      obligations.py
      verifier.py
      counterexample.py
      graph_delta.py
      repair.py
      receipt.py
      training_row.py
      validation.py
      export.py
      cli.py
  tests/
    test_closure_loop.py
  examples/
    z3_integer_loop.py
    integer_loop.py
```

## Backend boundary

The closure loop depends on this interface:

```python
class VerifierBackend(Protocol):
    name: str
    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult: ...
```

Current backends:

```text
FiniteIntegerVerifierBackend  # always available
Z3IntegerRangeVerifierBackend # optional z3-solver dependency
PytestCodeVerifierBackend   # executable Python tests
```

This keeps future verifier integrations isolated:

```text
Finite -> Z3 -> Pytest -> Lean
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
| `src/verifierforge/backends.py` | `VerifierBackend`, `FiniteIntegerVerifierBackend`, `Z3IntegerRangeVerifierBackend`, `PytestCodeVerifierBackend` | Backend contract and verifier implementations. |
| `src/verifierforge/code.py` | `verify_code_candidate()` | Code-candidate contracts and pytest verification trace. |
| `src/verifierforge/graph_cegis.py` | `run_three_cycle_diff_demo()` | Merged sparse graph-transformer CEGIS prototype with generated unified diffs. |
| `src/verifierforge/closure.py` | `closure_step()` | Orchestrates one complete verifier-owned closure step. |
| `src/verifierforge/hypothesis.py` | `propose_hypothesis()`, `normalize_hypothesis()` | Create or normalize candidate hypotheses. |
| `src/verifierforge/obligations.py` | `decompose()` | Split a hypothesis into coverage and soundness obligations. |
| `src/verifierforge/verifier.py` | `verify()` | Run the finite verifier and return structured results. |
| `src/verifierforge/counterexample.py` | `extract_counterexamples()` | Convert verifier failures into typed counterexample objects. |
| `src/verifierforge/graph_delta.py` | `build_graph_delta()`, `merge_graph_delta()` | Convert verifier output into graph updates and merge them. |
| `src/verifierforge/repair.py` | `build_repair_obligation()`, `repair()` | Convert counterexamples into repair tasks and repaired hypotheses. |
| `src/verifierforge/receipt.py` | `verify_repair()` | Re-run verification and emit immutable receipts. |
| `src/verifierforge/training_row.py` | `emit_training_row()` | Convert closure traces into JSONL-ready training rows. |
| `src/verifierforge/validation.py` | `validate_closure_result()` | Enforce structural gates before promotion/export. |
| `src/verifierforge/export.py` | `write_closure_bundle()` | Write receipt, training row, graph delta, gate report, and summary artifacts. |
| `src/verifierforge/cli.py` | `main()` | Run the integer closure from the command line. |
| `tests/test_closure_loop.py` | `test_one_verified_closure_*()` | Prove the full loop works for bounded fixtures. |
| `examples/z3_integer_loop.py` | `main()` | Demonstrate the integer closure path. |

## Merged graph CEGIS prototype

The imported prototype branch now exists as first-class package code:

```text
prototype.py + prototype_v6_diffs.py
→ src/verifierforge/graph_cegis.py
```

It preserves the key loop:

```text
GraphBuilder
→ TinySparseGraphReasoner
→ predict_action()
→ generate_unified_diff()
→ apply_unified_diff()
→ verify_suite(pytest)
→ Receipt + GraphDelta + training row
```

The verified demo cycles from no promoted actions to all six promoted patch actions.

## Code repair closure

The deterministic repair branch adds the missing executable-code closure step:

```text
verify_code_candidate(before)
build_code_repair_obligation()
repair_code_source()
verify_code_candidate(after)
Receipt(status_before, status_after, promoted)
validate_code_repair_result()
emit_code_repair_training_row()
```

The first strategy is intentionally narrow:

```text
return a - b -> return a + b
```

Promotion rule:

```text
changed == true
verifier_after.status == pass
gate.accepted == true
```

## Executable code mode

The pytest/code verifier branch uses the same verifier result and counterexample shape:

```text
PythonCodeHypothesis(source)
PytestCodeProblem(test_source)
build_pytest_obligation()
PytestCodeVerifierBackend.verify()
extract_counterexamples()
build_graph_delta()
emit_code_training_row()
```

Failure kinds:

```text
test_failure
runtime_error
timeout
```

Boundary:

```text
The pytest backend is a bounded execution harness, not a security sandbox.
```

## Symbolic Z3 mode

For contiguous integer specs, `decompose()` marks obligations with:

```text
spec_kind = integer_interval
valid_lower = min(valid_values)
valid_upper = max(valid_values)
```

The Z3 backend then asks for counterexamples directly:

```text
coverage query:  S(x) ∧ ¬H(x)
soundness query: H(x) ∧ ¬S(x)
```

Where:

```text
S(x) = valid_lower <= x <= valid_upper
H(x) = hypothesis.lower <= x <= hypothesis.upper
```

This catches failures outside the finite test universe. Non-contiguous specs use finite-set SMT mode bounded by the declared universe.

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

## Validation gate

A closure trace is accepted only when structural contracts hold:

```text
receipt ids present
receipt.status_before == verifier_before.status
receipt.graph_delta_id == graph_delta.id
repair_obligation.counterexample_ids == extracted counterexamples
training_row.metadata.receipt_id == receipt.id
training_row.metadata.usable_for_training == receipt.promoted
failed verifier output emits counterexamples
merged graph contains receipt node
```

A trace is promotable only when:

```text
gate.accepted == true
receipt.promoted == true
receipt.status_after == pass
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
