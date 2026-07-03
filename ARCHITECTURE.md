# VerifierForge Architecture

## 0. Verdict

VerifierForge is a verifier-owned error-closure kernel.

It converts failures into typed structure, repair obligations, verified repairs, receipts, training rows, and eventually model updates.

Core fixed point:

```text
G_{t+1} = G_t ⊕ Φ(V(A_t))
```

Operational loop:

```text
Hypothesis / Candidate
→ Obligations
→ Verifier
→ Counterexample
→ GraphDelta
→ RepairObligation
→ RepairCandidate
→ Verifier rerun
→ Receipt
→ PromotionGate
→ TrainingRow / Dataset
→ Model or Strategy update
```

Current implemented branches:

```text
finite integer verifier closure
Z3 symbolic integer verifier closure
pytest/code verifier
bounded deterministic code repair closure
merged graph-transformer CEGIS generated-diff demo
```

---

## 1. Repository tree

```text
VerifierForge/
  README.md
  ARCHITECTURE.md
  LICENSE
  pyproject.toml
  .gitignore
  .env                         # local only, ignored
  .venv/                       # local only, ignored
  runs/                        # generated artifacts, ignored

  src/
    verifierforge/
      __init__.py

      # canonical contracts
      contracts.py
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

      # verifier backends
      backends.py

      # executable-code branch
      code.py

      # merged graph-transformer CEGIS prototype
      graph_cegis.py

      # planned next modules
      strategy_registry.py       # planned
      failure_signature.py       # planned
      patch_ranking.py           # planned
      promotion_ledger.py        # planned
      dataset_builder.py         # planned
      training_loop.py           # planned
      graph_contracts.py         # planned
      eval_dashboard.py          # planned
      rlvr.py                    # planned, gated
      ood.py                     # planned, gated
      latticeforge_adapter.py    # planned

  tests/
    test_closure_loop.py
    test_validation_export_cli.py
    test_backends.py
    test_code_backend.py
    test_code_repair.py
    test_graph_cegis_merge.py

    # planned
    test_strategy_registry.py
    test_failure_signature.py
    test_patch_ranking.py
    test_promotion_ledger.py
    test_dataset_builder.py
    test_training_loop.py
    test_graph_contracts.py
    test_eval_dashboard.py
    test_rlvr.py
    test_ood.py
    test_latticeforge_adapter.py

  examples/
    integer_loop.py
    z3_integer_loop.py
```

---

## 2. Current implemented files

| File | Primary `fn()` / Class | Status | Responsibility |
| --- | --- | --- | --- |
| `contracts.py` | `DomainProblem`, `IntegerRangeHypothesis`, `ProofObligation`, `VerifierResult`, `Counterexample`, `GraphDelta`, `RepairObligation`, `Receipt`, `TrainingRow`, `ReasoningGraph` | implemented | Canonical schemas and deterministic ids. |
| `hypothesis.py` | `propose_hypothesis()`, `normalize_hypothesis()` | implemented | Create/normalize integer hypotheses. |
| `obligations.py` | `decompose()` | implemented | Convert integer problem + hypothesis into coverage/soundness obligations. |
| `verifier.py` | `verify()` | implemented | Dispatch proof obligations to a selected backend. |
| `backends.py` | `VerifierBackend`, `FiniteIntegerVerifierBackend`, `Z3IntegerRangeVerifierBackend`, `PytestCodeVerifierBackend`, `resolve_backend()` | implemented | Verifier backend contract and current verifier implementations. |
| `counterexample.py` | `extract_counterexamples()` | implemented | Convert backend failures into typed counterexample objects. |
| `graph_delta.py` | `build_graph_delta()`, `merge_graph_delta()` | implemented | Convert verifier output into graph updates and merge them into the reasoning graph. |
| `repair.py` | `build_repair_obligation()`, `repair()` | implemented | Integer-range repair obligation and deterministic interval repair. |
| `receipt.py` | `verify_repair()` | implemented | Re-run verifier after integer repair and emit receipt. |
| `training_row.py` | `emit_training_row()`, `emit_code_training_row()`, `emit_code_repair_training_row()` | implemented | Convert closure traces into JSONL-ready training rows. |
| `validation.py` | `validate_closure_result()`, `validate_code_repair_result()` | implemented | Validate structural gates before promotion/export. |
| `export.py` | `write_closure_bundle()`, `write_code_repair_bundle()` | implemented | Write receipt/training/graph/gate/summary artifacts. |
| `code.py` | `verify_code_candidate()`, `code_repair_step()` | implemented | Pytest/code verification and bounded deterministic repair closure. |
| `graph_cegis.py` | `run_three_cycle_diff_demo()` | implemented | Merged sparse graph-transformer CEGIS prototype with generated unified diffs. |
| `cli.py` | `main()` | implemented | CLI entrypoints for integer, code, code-repair, and graph CEGIS demos. |

---

## 3. Current executable functions

### 3.1 Integer closure

```python
def closure_step(problem, hypothesis, graph=None, *, backend=None) -> ClosureResult:
    selected_backend = resolve_backend(backend)
    obligations = decompose(problem, hypothesis)
    verifier_before = verify(obligations, backend=selected_backend)
    counterexamples = extract_counterexamples(verifier_before)
    graph_delta = build_graph_delta(hypothesis, obligations, verifier_before, counterexamples)
    repair_obligation = build_repair_obligation(hypothesis, counterexamples, graph_delta)
    repair_result = repair(problem, hypothesis, repair_obligation)
    receipt = verify_repair(problem, hypothesis, repair_result.repaired, verifier_before, graph_delta, repair_obligation)
    training_row = emit_training_row(problem, hypothesis, receipt)
    graph_after = merge_graph_delta(graph, graph_delta, receipt)
    return ClosureResult(...)
```

### 3.2 Verifier backend boundary

```python
class VerifierBackend(Protocol):
    name: str

    def verify(self, obligations: tuple[ProofObligation, ...]) -> VerifierResult:
        ...
```

Current backends:

```text
finite   → FiniteIntegerVerifierBackend
z3       → Z3IntegerRangeVerifierBackend
pytest   → PytestCodeVerifierBackend
```

### 3.3 Pytest/code verification

```python
def verify_code_candidate(problem, hypothesis, *, backend="pytest") -> CodeVerificationResult:
    obligation = build_pytest_obligation(problem, hypothesis)
    verifier_result = verify((obligation,), backend=backend)
    counterexamples = extract_counterexamples(verifier_result)
    graph_delta = build_graph_delta(hypothesis, (obligation,), verifier_result, counterexamples)
    training_row = emit_code_training_row(problem, hypothesis, verifier_result, counterexamples, graph_delta)
    return CodeVerificationResult(...)
```

### 3.4 Deterministic code repair closure

```python
def code_repair_step(problem, hypothesis, *, backend="pytest") -> CodeRepairResult:
    verification_before = verify_code_candidate(problem, hypothesis, backend=backend)
    repair_obligation = build_code_repair_obligation(verification_before)
    repaired_source, strategy, changed = repair_code_source(hypothesis.source, repair_obligation)
    hypothesis_after = PythonCodeHypothesis(..., source=repaired_source)
    verification_after = verify_code_candidate(problem, hypothesis_after, backend=backend)
    promoted = verification_after.verifier_result.status == "pass" and changed
    receipt = Receipt(..., promoted=promoted)
    training_row = emit_code_repair_training_row(problem, hypothesis, hypothesis_after, receipt, repair_obligation)
    return CodeRepairResult(...)
```

Current bounded strategy:

```text
return a - b -> return a + b
```

### 3.5 Graph CEGIS generated-diff demo

```python
def run_three_cycle_diff_demo(output_dir=None, keep_runs=False) -> dict:
    builder = GraphBuilder()
    promoted_actions = set()
    training_rows = []
    model = train_reasoner(training_rows)

    for cycle in range(0, 4):
        evaluate heldout tasks using promoted actions
        verify failures with pytest suite
        convert failures to graph deltas
        add train rows from verified patches
        train TinySparseGraphReasoner
        generate/apply unified diffs

    write results.json, receipts.jsonl, patches.jsonl, sparse_diff_reasoner.pt
    return results
```

Expected result:

```text
monotonic_pass_rate=True
final_gain=1.0
training_rows=6
receipts=30
generated_patch_records=30
```

---

## 4. Current CLI

```bash
PYTHONPATH=src python -m verifierforge.cli run-integer --backend finite
PYTHONPATH=src python -m verifierforge.cli run-integer --backend z3
PYTHONPATH=src python -m verifierforge.cli run-code --variant bad
PYTHONPATH=src python -m verifierforge.cli run-code --variant good
PYTHONPATH=src python -m verifierforge.cli repair-code --variant bad
PYTHONPATH=src python -m verifierforge.cli run-graph-cegis --out-dir runs/graph-cegis-demo
```

---

## 5. Promotion rules

### 5.1 Integer repair promotion

```text
schema_valid == true
verifier_before.status == fail
counterexamples emitted
repair_obligation emitted
verifier_after.status == pass
receipt.promoted == true
gate.accepted == true
gate.promotable == true
```

### 5.2 Code repair promotion

```text
verification_before.status == fail
counterexamples emitted
repair_obligation emitted
source changed
verification_after.status == pass
receipt.promoted == true
gate.accepted == true
gate.promotable == true
```

### 5.3 Graph CEGIS promotion

```text
pytest suite verifies patched task
patch action is linked to failure signature
training row is emitted
promoted_actions includes verified action
heldout pass-rate improves under promoted action set
```

---

## 6. Planned system layers

Next layers, in order:

```text
1. repair strategy registry
2. multiple code repair strategies
3. failure signature classifier
4. patch candidate ranking
5. receipt promotion ledger
6. dataset builder
7. graph transformer integration with VerifierForge contracts
8. real model training loop
9. evaluation dashboard
10. RLVR autogenerate, gated
11. OOD evaluation, gated
12. LatticeForge integration
```

Reason:

```text
Do not generate more data before promotion rules and dataset contracts are stable.
Do not train before dataset builder and eval dashboard exist.
Do not integrate LatticeForge before VerifierForge contracts stabilize.
```

---

## 7. Repair strategy registry

### Purpose

Replace hardcoded repair logic with registered strategies.

Current:

```text
repair_code_source() hardcodes return a - b -> return a + b
```

Target:

```text
FailureSignature
→ StrategyRegistry.select()
→ PatchCandidate[]
→ verifier rerun
→ promote only if pass
```

### Planned file

```text
src/verifierforge/strategy_registry.py
```

### Planned fn()

```python
class RepairStrategy(Protocol):
    name: str
    family: str

    def matches(self, signature: FailureSignature, hypothesis: PythonCodeHypothesis) -> bool:
        ...

    def generate(self, signature: FailureSignature, hypothesis: PythonCodeHypothesis) -> list[PatchCandidate]:
        ...


class StrategyRegistry:
    def register(self, strategy: RepairStrategy) -> None:
        ...

    def candidates(self, signature: FailureSignature, hypothesis: PythonCodeHypothesis) -> list[PatchCandidate]:
        ...
```

### Required tests

```text
test_registry_registers_default_strategies
test_registry_returns_only_matching_strategies
test_registry_is_deterministic
test_registry_fails_closed_when_no_strategy_matches
```

---

## 8. Multiple code repair strategies

### Purpose

Expand beyond one hardcoded arithmetic repair.

Initial strategy set:

```text
ReplaceSubtractionWithAddition
ReplaceReverseSubtractionWithAddition
ReplaceMultiplicationWithAddition
FixInclusiveRange
FixNegativeMaxInitializer
FixMissingReverse
FixFactorialZeroBaseCase
FixAbsNegativeBranch
FixSafeDivZeroGuard
```

These already exist partially in `graph_cegis.py` as patch templates. They should be promoted into reusable VerifierForge strategies.

### Planned fn()

```python
def default_code_repair_strategies() -> list[RepairStrategy]:
    return [
        ReplaceSubtractionWithAddition(),
        FixInclusiveRange(),
        FixNegativeMaxInitializer(),
        FixMissingReverse(),
        FixFactorialZeroBaseCase(),
        FixAbsNegativeBranch(),
        FixSafeDivZeroGuard(),
    ]
```

### Promotion boundary

```text
candidate patch generated
pytest rerun passes
receipt emitted
ledger records promotion
strategy success count increases
regression suite still passes
```

---

## 9. Failure signature classifier

### Purpose

Turn raw verifier output into stable failure signatures.

Raw failure:

```text
pytest stdout / traceback / assertion diff / exception
```

Typed signature:

```text
FailureSignature(kind, target_function, observed, expected, exception, source_span, tokens)
```

### Planned file

```text
src/verifierforge/failure_signature.py
```

### Planned types

```python
@dataclass(frozen=True)
class FailureSignature:
    id: str
    kind: str
    backend: str
    target: str | None
    message: str
    expected: object | None
    observed: object | None
    exception_type: str | None
    source_span: SourceSpan | None
    features: dict[str, object]
```

### Planned fn()

```python
def classify_failure(counterexample: Counterexample, hypothesis: PythonCodeHypothesis) -> FailureSignature:
    ...


def classify_pytest_failure(stdout: str, stderr: str, source: str) -> FailureSignature:
    ...
```

### Initial classifier rules

```text
AssertionError with numeric expected/actual → assertion_numeric_mismatch
ZeroDivisionError → missing_zero_guard
expected reversed list vs original list → missing_reverse
expected negative max but observed 0 → bad_initial_value
expected n-inclusive sum but observed exclusive sum → off_by_one_range
expected abs(-x)=x but observed -x → missing_negative_branch
```

---

## 10. Patch candidate ranking

### Purpose

Generate multiple patch candidates and rank them before verifier rerun.

Ranking formula:

```text
S(p) = αM + βL + γH - δD - εR - ζF
```

Where:

```text
M = failure-signature match score
L = source locality score
H = historical strategy success rate
D = diff size
R = risk score
F = previous failure penalty
```

### Planned file

```text
src/verifierforge/patch_ranking.py
```

### Planned types

```python
@dataclass(frozen=True)
class PatchCandidate:
    id: str
    strategy: str
    source_before: str
    source_after: str
    diff_text: str
    metadata: dict[str, object]

@dataclass(frozen=True)
class RankedPatch:
    candidate: PatchCandidate
    score: float
    reasons: tuple[str, ...]
```

### Planned fn()

```python
def rank_patch_candidates(candidates, signature, ledger) -> list[RankedPatch]:
    ...
```

---

## 11. Receipt promotion ledger

### Purpose

Receipts currently exist as objects/files. The ledger makes promotion history queryable and append-only.

### Planned file

```text
src/verifierforge/promotion_ledger.py
```

### Ledger events

```text
VerifierRunStarted
VerifierRunFinished
CounterexampleEmitted
GraphDeltaEmitted
RepairObligationCreated
PatchCandidateGenerated
PatchCandidateRanked
PatchCandidateVerified
ReceiptEmitted
PromotionAccepted
PromotionRejected
TrainingRowEmitted
DatasetBuilt
ModelTrainStarted
ModelTrainFinished
EvalFinished
```

### Planned fn()

```python
class PromotionLedger:
    def append(self, event: LedgerEvent) -> None:
        ...

    def receipts(self, *, promoted: bool | None = None) -> list[Receipt]:
        ...

    def strategy_stats(self, strategy_name: str) -> StrategyStats:
        ...

    def export_jsonl(self, path: Path) -> Path:
        ...
```

### Invariant

```text
No training row enters the dataset unless backed by a receipt.
No receipt is promoted unless the verifier rerun passed.
No strategy is promoted unless its patch passed verification.
```

---

## 12. Dataset builder

### Purpose

Convert promoted receipts into stable datasets.

### Planned file

```text
src/verifierforge/dataset_builder.py
```

### Dataset types

```text
repair_operator_sft.jsonl
code_verified_repair_operator.jsonl
graph_delta_prediction.jsonl
strategy_selection.jsonl
patch_ranking.jsonl
rlvr_rollouts.jsonl
```

### Planned fn()

```python
def build_dataset(ledger: PromotionLedger, dataset_kind: str, output_path: Path) -> DatasetBuildReceipt:
    receipts = ledger.receipts(promoted=True)
    rows = [convert_receipt_to_row(r, dataset_kind) for r in receipts]
    validate_rows(rows)
    write_jsonl(output_path, rows)
    return DatasetBuildReceipt(...)
```

### Dataset acceptance gate

```text
all rows JSONL-serializable
all rows have receipt_id
all receipt ids exist in ledger
all rows have verifier_after.status == pass
all rows have promoted == true
schema version is pinned
```

---

## 13. Real model training loop

### Purpose

Train only after verifier/receipt/dataset gates are stable.

### Planned file

```text
src/verifierforge/training_loop.py
```

### Training targets

```text
failure_signature_classifier
strategy_selector
patch_ranker
graph_delta_predictor
repair_operator
small graph reasoner
```

### Planned fn()

```python
def train_model(dataset_path: Path, config: TrainingConfig) -> TrainingReceipt:
    validate_dataset(dataset_path)
    train_split, eval_split = split_dataset(dataset_path)
    model = fit(train_split, config)
    metrics = evaluate(model, eval_split)
    receipt = TrainingReceipt(...)
    return receipt
```

### Promotion rule

```text
new_model_eval >= previous_model_eval + threshold
and regression_suite_passes == true
and verifier_acceptance_rate does not fall
and OOD eval does not regress beyond tolerance
```

---

## 14. Graph transformer integration with VerifierForge contracts

### Purpose

`graph_cegis.py` has its own graph objects. These should be aligned with VerifierForge canonical contracts.

Current:

```text
graph_cegis.Node
graph_cegis.Edge
graph_cegis.GraphDelta
graph_cegis.Receipt
```

Target:

```text
verifierforge.contracts.GraphDelta
verifierforge.contracts.Receipt
verifierforge.contracts.TrainingRow
```

### Planned file

```text
src/verifierforge/graph_contracts.py
```

### Planned fn()

```python
def graph_cegis_delta_to_contract(delta: graph_cegis.GraphDelta) -> contracts.GraphDelta:
    ...


def receipt_to_graph_training_row(receipt: Receipt) -> TrainingRow:
    ...


def build_graph_tensor_batch(rows: list[TrainingRow]) -> GraphTensorBatch:
    ...
```

### Graph transformer target

```text
typed nodes:
  Hypothesis
  ProofObligation
  VerifierResult
  Counterexample
  RepairObligation
  PatchCandidate
  Receipt
  Strategy
  TrainingRow

edges:
  decomposes_to
  verified_by
  failed_on
  emits_delta
  creates_repair
  generates_patch
  rerun_verified_by
  promoted_by
  trains_on
```

### Model role

```text
input: typed verifier-owned graph
output heads:
  failure_signature
  strategy_selection
  patch_ranking
  graph_delta_prediction
  promotion_probability
```

---

## 15. Evaluation dashboard

### Purpose

Track whether the system is compounding or just generating noise.

### Planned file

```text
src/verifierforge/eval_dashboard.py
```

### Metrics

Primary score:

```text
S = (Q^α · V^β · C^γ) / (T^λ · M^μ · E^ν)
```

Where:

```text
Q = correctness
V = verifier pass rate
C = coverage
T = wall-clock time
M = memory/VRAM cost
E = energy/tool-call cost
```

Code metrics:

```text
pytest pass rate
repair success rate
counterexample extraction rate
promotion precision
promotion recall
regression pass rate
patch size median
time to repair
strategy success by failure kind
```

Graph metrics:

```text
heldout pass-rate gain
monotonic gain across cycles
graph delta validity rate
strategy-selection accuracy
patch-ranking top-1/top-k accuracy
```

### Planned fn()

```python
def evaluate_run(ledger: PromotionLedger, eval_suite: EvalSuite) -> EvalReport:
    ...


def write_dashboard(report: EvalReport, output_dir: Path) -> Path:
    ...
```

---

## 16. RLVR autogenerate: needed?

Decision:

```text
Needed later. Not first.
```

RLVR autogenerate is useful only after these are stable:

```text
failure signature schema
repair strategy registry
promotion ledger
dataset builder
evaluation dashboard
```

Without those gates, RLVR will amplify noisy repairs.

### Planned file

```text
src/verifierforge/rlvr.py
```

### Role

```text
sample repair candidates
run verifier
reward pass/fail and patch quality
emit receipts
promote only verified repairs
build RLVR rollout dataset
```

### Planned fn()

```python
def generate_rlvr_rollouts(problem, hypothesis, policy, verifier, budget) -> list[RolloutReceipt]:
    for candidate in policy.sample(problem, hypothesis, budget):
        result = verifier.verify(candidate)
        receipt = emit_receipt(candidate, result)
        if result.pass:
            promote(receipt)
    return receipts
```

Gate:

```text
RLVR cannot write training rows directly.
RLVR writes receipts.
Dataset builder decides which receipts become rows.
```

---

## 17. OOD: needed?

Decision:

```text
Needed before model promotion.
Not needed before repair strategy registry.
```

OOD evaluation is required once the system starts learning or ranking strategies.

### Planned file

```text
src/verifierforge/ood.py
```

### OOD test types

```text
new function names
new variable names
same bug class, new syntax
same test semantics, different assertion shape
larger inputs
negative/zero/boundary cases
non-contiguous specs
unseen repair families
adversarial near-miss patches
```

### Planned fn()

```python
def build_ood_suite(base_suite: EvalSuite, transforms: list[OODTransform]) -> EvalSuite:
    ...


def evaluate_ood(model_or_strategy, ood_suite: EvalSuite) -> OODReport:
    ...
```

Promotion gate:

```text
No learned strategy/model promotion unless OOD report is present.
OOD score may regress only within configured tolerance.
```

---

## 18. LatticeForge integration

Decision:

```text
Integrate after VerifierForge contracts stabilize.
```

VerifierForge should remain the research kernel. LatticeForge should absorb stable contracts.

### Planned file

```text
src/verifierforge/latticeforge_adapter.py
```

### Integration boundary

VerifierForge exports:

```text
Counterexample
GraphDelta
RepairObligation
Receipt
TrainingRow
PromotionLedger event
DatasetBuildReceipt
EvalReport
```

LatticeForge imports:

```text
schema/type
validator/gate
runtime/compiler integration
verifier/receipt
ledger/event record
eval/test fixture
```

### Planned fn()

```python
def export_latticeforge_contracts(output_dir: Path) -> ContractExportReceipt:
    ...


def convert_receipt_to_lattice_event(receipt: Receipt) -> LatticeForgeEvent:
    ...


def convert_graph_delta_to_lattice_delta(delta: GraphDelta) -> LatticeForgeGraphDelta:
    ...
```

Integration gate:

```text
Do not integrate unstable prototypes.
Only export versioned schemas and receipts that pass VerifierForge validation gates.
```

---

## 19. Immediate roadmap

### Step 1: Strategy registry

```text
src/verifierforge/strategy_registry.py
tests/test_strategy_registry.py
```

Goal:

```text
hardcoded repair_code_source()
→ registry-driven PatchCandidate generation
```

### Step 2: Failure signature classifier

```text
src/verifierforge/failure_signature.py
tests/test_failure_signature.py
```

Goal:

```text
raw pytest output
→ stable FailureSignature
```

### Step 3: Patch ranking

```text
src/verifierforge/patch_ranking.py
tests/test_patch_ranking.py
```

Goal:

```text
many candidates
→ ranked candidates
→ verifier rerun in score order
```

### Step 4: Promotion ledger

```text
src/verifierforge/promotion_ledger.py
tests/test_promotion_ledger.py
```

Goal:

```text
receipts become append-only event history
```

### Step 5: Dataset builder

```text
src/verifierforge/dataset_builder.py
tests/test_dataset_builder.py
```

Goal:

```text
promoted receipts
→ versioned JSONL datasets
```

---

## 20. Non-goals for current stage

Do not add yet:

```text
ungated model training
ungated RLVR generation
large autonomous repair loops
unverified dataset rows
LatticeForge coupling
production sandbox claims
```

Reason:

```text
VerifierForge compounds only if failures become verified structure.
Noise generation is not compounding.
```

---

## 21. Core invariants

```text
1. No training row without a verifier result.
2. No promoted repair without verifier-after pass.
3. No model promotion without eval report.
4. No RLVR row without receipt-backed verification.
5. No LatticeForge export without stable schema version.
6. No graph-transformer training until GraphDelta/Receipt/TrainingRow contracts are canonical.
7. Fail closed when no repair strategy matches.
8. Prefer small verified closures over broad unverified generation.
```

---

## 22. Current status

Implemented:

```text
finite verifier closure
Z3 symbolic verifier mode
pytest/code verifier backend
deterministic code repair closure
graph CEGIS generated-diff merge
CLI demos
export bundles
tests
```

Next:

```text
repair strategy registry
```
