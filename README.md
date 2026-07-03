# VerifierForge

VerifierForge is a focused research kernel for verifier-owned error closure.

Its purpose is to prove the smallest useful loop where a failed hypothesis becomes typed structure, a repair obligation, a verified correction, and a reusable training row.

## Core loop

```text
Hypothesis
→ Proof obligations
→ Verifier
→ Counterexample
→ Graph delta
→ Repair obligation
→ Repaired hypothesis
→ Receipt
→ Training row
```

Mathematically:

```text
G_{t+1} = G_t ⊕ Φ(V(A_t))
```

Where:

- `A_t` is the attempted answer, proof, program, or action.
- `V(A_t)` is the verifier output.
- `Φ` converts verifier output into typed graph deltas.
- `⊕` merges the delta into the reasoning graph.

## Current implementation

The first implementation is a pure-Python finite integer-range verifier. It needs no external solver.

Example failure and repair:

```text
problem valid values: 0..10
hypothesis before:   0 <= x <= 8
counterexamples:     x = 9, x = 10
hypothesis after:    0 <= x <= 10
repair status:       pass
promoted:            true
```

## Repository role

VerifierForge is not the production runtime. It is the proof engine.

| Repo | Role |
| --- | --- |
| `VerifierForge` | Prototype the verifier-to-repair-to-training closure. |
| `LatticeForge` | Absorb stable contracts after the loop proves useful. |

## Package layout

```text
src/verifierforge/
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
```

## Run

```bash
python -m compileall -q src tests examples
python -m pytest -q
PYTHONPATH=src python examples/z3_integer_loop.py
```


## Local environment

A local `.env` can set default CLI behavior:

```text
PYTHONPATH=src
VERIFIERFORGE_BACKEND=z3
VERIFIERFORGE_OUT_DIR=runs/integer-demo
```

The CLI loads `.env` automatically when present. Generated `runs/` outputs are ignored by Git.

## Verifier backends

VerifierForge now depends on a backend contract, not one solver.

```text
VerifierBackend.verify(obligations) -> VerifierResult
```

Available backends:

| Backend | Dependency | Role |
| --- | --- | --- |
| `finite` | none | Deterministic finite integer verifier. |
| `z3` | optional `z3-solver` | Symbolic SMT counterexample backend for integer ranges. |
| `pytest` | pytest | Executable Python-code verifier backend. |

Z3 symbolic interval mode checks:

```text
coverage:  S(x) ∧ ¬H(x)
soundness: H(x) ∧ ¬S(x)
```

For contiguous integer specs, this is unbounded symbolic checking rather than finite universe enumeration.

Install optional Z3 support when needed:

```bash
pip install -e .[z3]
```

Use a backend from the CLI:

```bash
PYTHONPATH=src python -m verifierforge.cli run-integer --backend finite
PYTHONPATH=src python -m verifierforge.cli run-integer --backend z3
PYTHONPATH=src python -m verifierforge.cli run-code --variant bad
PYTHONPATH=src python -m verifierforge.cli run-code --variant good
PYTHONPATH=src python -m verifierforge.cli repair-code --variant bad
```

## Code verifier

The pytest backend verifies executable Python candidates:

```text
PythonCodeHypothesis
→ PytestCodeProblem
→ ProofObligation(kind="pytest")
→ PytestCodeVerifierBackend
→ VerifierResult
→ Counterexample(kind="test_failure")
→ GraphDelta
→ TrainingRow(task="code_repair_operator")
```

The current code verifier is a bounded execution harness using a temporary directory and timeout. It is not a security sandbox.

## Graph CEGIS merge

The graph-transformer CEGIS prototypes were merged into:

```text
src/verifierforge/graph_cegis.py
```

Merged sources:

```text
src/graph_transformer/src/graph_transformer_cegis/prototype.py
src/graph_transformer/src/graph_transformer_cegis/prototype_v6_diffs.py
```

Run the merged generated-diff demo:

```bash
PYTHONPATH=src python -m verifierforge.cli run-graph-cegis --out-dir runs/graph-cegis-demo
```

Expected summary:

```text
monotonic_pass_rate=True
final_gain=1.0
training_rows=6
receipts=30
generated_patch_records=30
```

Artifacts:

```text
results.json
receipts.jsonl
patches.jsonl
sparse_diff_reasoner.pt
```

This branch demonstrates:

```text
pytest verifier failure
→ typed graph deltas
→ training rows
→ promoted patch actions
→ sparse graph reasoner
→ generated unified diffs
→ heldout pass-rate gain
```

## Code repair

The first deterministic code repair path is deliberately bounded:

```text
bad candidate: return a - b
patch:         return a + b
rereun pytest: pass
receipt:      promoted=true
training row: code_verified_repair_operator
```

This proves the executable-code closure shape:

```text
pytest failure
→ counterexample
→ repair obligation
→ source patch
→ rerun pytest
→ receipt
→ gate report
→ training row
```

Run it:

```bash
PYTHONPATH=src python -m verifierforge.cli repair-code --variant bad --out-dir runs/code-repair-demo
```

Bundle outputs:

```text
receipt.json
training.jsonl
graph_delta.json
gate.json
summary.json
candidate_before.py
candidate_after.py
```

## CLI

Run the default closure demo:

```bash
PYTHONPATH=src python -m verifierforge.cli run-integer
```

Export a closure bundle:

```bash
PYTHONPATH=src python -m verifierforge.cli run-integer --lower 0 --upper 8 --out-dir runs/integer-demo
PYTHONPATH=src python -m verifierforge.cli run-code --variant bad --out-dir runs/code-demo
```

Bundle outputs:

```text
receipt.json
training.jsonl
graph_delta.json
gate.json
summary.json
```

## Initial invariant

No model training should start until the project can emit one complete verified closure receipt:

```text
input
→ hypothesis
→ obligations
→ verifier result
→ counterexample object
→ graph delta
→ repair obligation
→ repaired hypothesis
→ receipt
→ JSONL training row
```

This invariant is now represented by `tests/test_closure_loop.py`.

## License

Apache License 2.0. See `LICENSE`.
