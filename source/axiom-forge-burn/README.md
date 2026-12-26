# Axiom Forge

**Knowledge-centric number-theory learning system — Burn/Rust model implementation**

Axiom Forge is the knowledge construction, positive-experience generation, neural training and independent evaluation framework. The **Axiom Model** is the neural learner; the deterministic Rust number-theory oracle and runtime remain outside the network and independently verify data and outputs.

The first research domain is **number theory**. The central hypothesis is that a model trained on a coherent mathematical world—concepts, definitions, operators, relationships, invariants and varied compositions—can develop reusable representations that generalize beyond memorized examples. The hypothesis is intentionally falsifiable. M1's constant-answer collapse is preserved as a negative finding, not hidden or re-labelled as success.

## Current implementation: v0.3.0 (Burn 0.22.1)

The neural implementation is Rust-first and uses [Burn](https://burn.dev/) with the pure-Rust Flex CPU backend. It currently provides an inspectable **structured-AST MLP baseline**, not the final Axiom Model architecture:

- A fixed-slot preorder AST encoder with typed operator flags, one-hot decimal digits, tree depth and child roles.
- An autoregressive decimal decoder with teacher forcing, cross-entropy, EOS handling and a deterministic unsigned-integer output grammar.
- An auxiliary head for intermediate operation-node values; this is the B1 experimental condition.
- An answer-only B0 ablation using the identical architecture and data with intermediate loss weight zero.
- A separate exact Rust oracle. Oracle outputs are supervision only; they are not present in model-visible AST features.
- Evaluation of free-running exact match, valid integer rate, prediction collapse, training-majority and constant-one baselines, per-operator/depth metrics, teacher-forced token metrics and intermediate-node accuracy.
- Burn checkpoint save/load, per-run manifests, dataset manifest hashing and fixed three-seed replication scripts.

Burn is pinned to `=0.22.1`; Cargo features explicitly enable `std`, `optim` (autodiff), `flex` and `store` (checkpoint persistence). The first recipe uses `Flex` for a portable CPU baseline; the same model code can later be evaluated with another Burn backend. See [Burn's official documentation](https://docs.rs/burn/0.22.1/burn/) and the [Burn Book training workflow](https://burn.dev/books/burn/basic-workflow/training.html).

### Build and validate the Rust implementation

Requires Rust stable 1.95+ and Cargo (Burn 0.22.1 MSRV):

```bash
cargo test
cargo run --release -- validate research/data/number-theory-m1
```

Run one B1 intermediate-supervision experiment:

```bash
cargo run --release -- train \
  research/data/number-theory-m1 \
  research/artifacts/burn-m1b-r2/B1/seed-20261228 \
  20261228 30 64 0.25
```

Run the fixed B0/B1 three-seed replication:

```bash
scripts/burn/run_m1b_replications.sh
```

After all six arm/seed runs complete, create the paired cluster-bootstrap report:

```bash
python scripts/burn/audit_m1b_replications.py \
  --runs research/artifacts/burn-m1b-r2 \
  --out research/artifacts/burn-m1b-r2/audit.json
```

See [`docs/burn/BUILD_AND_VALIDATE.md`](docs/burn/BUILD_AND_VALIDATE.md), [`docs/burn/ARCHITECTURE.md`](docs/burn/ARCHITECTURE.md), and [`configs/model-capability-manifest.json`](configs/model-capability-manifest.json). The manifest marks capabilities as pending until actual Burn training and evaluation results exist.

> **Update 2026-12-25:** the source now compiles, `Cargo.lock` is included and all 20 Rust tests pass. `--arm shared` selects a second encoder
> that uses one network for each operator; see [`docs/burn/EXPERIMENT_SHARED.md`](docs/burn/EXPERIMENT_SHARED.md). M1b has not been run; it uses recipe 2
> ([why](docs/burn/EXPERIMENT_M1B.md#recipe-2)). The note
> below describes the archive as first supplied.

> **Build-status honesty:** the archive was assembled in an environment without `cargo` or `rustc`. The Burn source has been reviewed against Burn 0.22.1 documentation but has not been compiled or trained in this environment. Cargo was unavailable, so no `Cargo.lock` was generated. Do not treat the included source as build-verified until the commands above pass on a Rust 1.95+ machine.

## Preserve the initial Axiom hypothesis

The objective is not to teach a network to reject every malformed prompt. The current number-theory curriculum is positive-only: every neural training record is a well-formed mathematical expression with a mathematically valid target. A valid task may have result `0` or `1`; positive-only describes the validity of the experience, not the sign of its answer.

The model should learn mathematical relationships and compositions. Input schema/type checks and exact mathematical verification are deterministic runtime concerns. Output sequence likelihood is not calibrated answer correctness; answer-level calibration requires separate held-out evaluation.

## Existing Python knowledge and dataset generator

Axiom Forge retains the Python standard-library generator and data tooling. It defines the number-domain ontology and produces deterministic training/evaluation corpora. Use it to generate or inspect data; the Burn implementation consumes the formal number-theory M1 JSONL dataset.

## What is included in v0.1.0

- A small, typed knowledge graph of 20 concepts, 12 relations, 10 rules, and 5 boundary facts.
- A deterministic mathematics oracle for parity, decimal place value, expanded form, factors, prime classification, prime factorization, divisibility, arithmetic, HCF/GCD, and LCM.
- 20 training task families: definitions, rules, number representation, parity, prime/composite/neither classification, factors, prime factorization, divisibility, arithmetic, inverse arithmetic, HCF, LCM, the HCF–LCM identity, coprimality, misconception checks, and application problems.
- Two held-out challenge regimes: larger numerical magnitudes and multi-step composition.
- SFT-compatible `messages` output, plus canonical knowledge/example JSONL files.
- Validation that recomputes mathematical labels from the oracle, checks boundary cases, verifies split-group isolation, and checks SHA-256 hashes.
- A reference copy of the earlier AI Use-Case Atlas (1,010 use cases across 42 domains) to seed future domain packs. It is a catalog for coverage planning, not automatically trusted training data.

## Quick start

Requires Python 3.10+; the generator uses only the Python standard library.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .

axiom-forge generate \
  --domain numbers \
  --out data/generated/my-numbers-corpus \
  --max-number 60 \
  --pair-limit 15 \
  --seed 20261225 \
  --surface-variants 2

axiom-forge validate data/generated/my-numbers-corpus
axiom-forge coverage data/generated/my-numbers-corpus
axiom-forge sample data/generated/my-numbers-corpus --split train --count 5
```

Without installing the package:

```bash
PYTHONPATH=src python -m axiom_forge.cli generate --out data/generated/my-corpus
```

## Output layout

```text
my-numbers-corpus/
  knowledge.jsonl          # concepts, relations, rules, boundary facts
  examples.jsonl           # canonical records across all splits
  sft.jsonl                # TRAIN ONLY; safe default for fine-tuning
  coverage.json            # concept/family/split coverage counts
  manifest.json            # seed, parameters, record counts, per-file hashes
  splits/
    train.jsonl
    train.sft.jsonl
    validation.jsonl
    validation.sft.jsonl
    test.jsonl
    test.sft.jsonl
    ood_magnitude.jsonl
    ood_magnitude.sft.jsonl
    ood_composition.jsonl
    ood_composition.sft.jsonl
```

Do not concatenate validation, test, or OOD files into a training set. `sft.jsonl` contains only the training split by construction. The evaluation split exports are present for reproducible evaluation and should remain held out during model selection.

## Design rule

Axiom Forge follows this order:

1. Construct a semantically valid underlying scenario.
2. Compute the label using a small deterministic oracle or a reviewed domain rule.
3. Derive a short explanation from the same computation.
4. Render the scenario in one or more natural-language forms.
5. Attach concept, relationship, generator, scenario, and split provenance.
6. Validate the result before it can be used for training.

The default generator does **not** ask an LLM to invent facts or answers. LLM-based transformations may be added later as a bounded renderer, with independent verification and provenance.

## Important limitations

- The initial number-domain data is English-only.
- It is synthetic and programmatic. It does not establish real-world or multilingual generalization.
- The standard test split holds out underlying numeric groups but uses the same task families and renderer banks. The OOD splits hold out magnitude or multi-step composition; a later milestone must add strict held-out template families, external benchmarks, and empirical human-reviewed evaluation.
- The initial domain covers elementary number concepts and number theory, not all mathematics.
- Use-case catalog rows are use-case seeds, not answers, truth labels, or permission to fabricate domain facts.
- A dataset is only a training hypothesis. Model learning must be measured on separately curated or independently generated challenge sets.

See [`DATASET_CARD.md`](DATASET_CARD.md) for intended use and limitations, and `docs/` for the architecture, dataset contract, coverage plan, research rationale, and milestone roadmap.

## M1 research programme (v0.2.0)

The project is now intentionally focused on **number theory as the first scientific domain**. The new research pilot uses canonical formal expressions to isolate number-theoretic semantics and operator composition from natural-language parsing.

Read [`docs/research/NUMBER_THEORY_M1_CHARTER.md`](docs/research/NUMBER_THEORY_M1_CHARTER.md) before interpreting model metrics. It defines the hypothesis, null hypothesis, controls, held-out compositions, magnitude splits, replication gate and failure taxonomy.

### Generate and validate the research corpus

```bash
python scripts/generate_number_theory_research.py \
  --out research/data/number-theory-m1 \
  --seed 20261225

python scripts/validate_number_theory_research.py research/data/number-theory-m1
```

### Train the first randomly initialized model

```bash
pip install -e '.[research]'

python scripts/train_number_theory_m1.py \
  --dataset research/data/number-theory-m1 \
  --out research/artifacts/m1-seed-20261225 \
  --seed 20261225
```

The pilot compares:

- a small random-init character Transformer trained to evaluate formal number-theory expressions;
- an orderless character-frequency MLP baseline;
- independent exact-oracle recomputation.

The primary challenge is `ood_composition`: operator compositions deliberately withheld from training while keeping operand magnitudes familiar. `ood_magnitude` and `ood_combined` separately test larger operands and combined stress. The formal expression task does not yet measure natural-language understanding or a full internal world model.

Results are written to `metrics.json` and per-example predictions to `predictions.jsonl`. A single seed is only a pilot. Replicated evidence requires three model seeds, a paired bootstrap comparison and the pre-registered gate in the research charter.


## M1 scientific review — negative pilot

The first three-seed model pilot is complete and **did not demonstrate compositional learning**. The Transformer emitted the constant answer `1` for every sampled held-out composition and combined-OOD example across all three seeds. Its aggregate accuracy equalled the target share of `1`, so the apparent advantage over the orderless baseline was a shortcut, not evidence of transfer.

Read [`docs/research/M1_NEGATIVE_FINDINGS.md`](docs/research/M1_NEGATIVE_FINDINGS.md) for the run configuration, audit, failure interpretation and next steps. The balanced diagnostic has its own independent check: `python scripts/validate_balanced_composition_challenge.py research/data/number-theory-m1/ood_composition_balanced.jsonl`. The post-hoc 117-example target-balanced diagnostic is stored at `research/data/number-theory-m1/ood_composition_balanced.jsonl`; it is explicitly diagnostic, not a confirmatory replacement for the frozen M1 challenge. [`docs/research/M1B_PRE_REGISTRATION.md`](docs/research/M1B_PRE_REGISTRATION.md) defines the controls required before the next run.

Audit the saved runs:

```bash
python scripts/audit_number_theory_m1.py \
  --dataset research/data/number-theory-m1 \
  research/artifacts/m1-replicates/seed-20261225 \
  research/artifacts/m1-replicates/seed-20261226 \
  research/artifacts/m1-replicates/seed-20261227
```

The model outputs, baseline outputs, checkpoints, per-run metrics and balanced-challenge evaluations are retained under `research/artifacts/m1-replicates/`. Do not promote these checkpoints as a trained Axiom Model.
