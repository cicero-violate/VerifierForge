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

## Repository role

VerifierForge is not the production runtime. It is the proof engine.

| Repo | Role |
| --- | --- |
| `VerifierForge` | Prototype the verifier-to-repair-to-training closure. |
| `LatticeForge` | Absorb stable contracts after the loop proves useful. |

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

## Planned package

```text
src/verifierforge/
  hypothesis.py
  obligations.py
  verifier.py
  counterexample.py
  graph_delta.py
  repair.py
  receipt.py
  training_row.py
```

## License

Apache License 2.0. See `LICENSE`.
