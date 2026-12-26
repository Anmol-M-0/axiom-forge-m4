# Burn build, validation and training

## Requirements

- Rust stable with Cargo (Rust 1.95 or newer; Burn 0.22.1 requires Rust 1.95; edition 2024).
- Python 3.10+ for the existing corpus generator and validator.
- Burn 0.22.1 is pinned exactly in `Cargo.toml`.
- Cargo features explicitly enable `std`, `optim` (which enables autodiff), `flex`, and `store` (required for `ModuleRecord` checkpoint load/save).

The initial Burn recipe uses the `Flex` pure-Rust CPU backend. It avoids a CUDA, ROCm, Metal or Vulkan SDK requirement. The neural model code is written against Burn's backend-agnostic `Device` and tensor/module interfaces.

## Validate the number-theory corpus

```bash
python scripts/validate_number_theory_research.py research/data/number-theory-m1
```

The Rust `validate` command additionally parses every AST, checks its canonical rendering and metadata, recomputes every target with the Rust oracle, and rejects duplicate IDs/expressions and operand-group leakage.

```bash
cargo run --release -- validate research/data/number-theory-m1
```

## Run the Burn unit tests

```bash
cargo test
```

## Single run

```bash
cargo run --release -- train \
  research/data/number-theory-m1 \
  research/artifacts/burn-m1b-r2/B1/seed-20261228 \
  20261228 30 64 0.25
```

The final CLI argument is intermediate-node supervision weight. Use `0.0` for the answer-only ablation and `0.25` for the intermediate-supervision arm.

## Replicated experiment

```bash
scripts/burn/run_m1b_replications.sh
```

The script executes B0 and B1 for seeds 20261228, 20261229 and 20261230. The balanced 117-row challenge is loaded only for evaluation, never for gradient training. Each run records its seed, recipe, dataset/capability/config hashes, training-majority answer, checkpoint selection policy, training history and per-example evaluation predictions.

After all six runs:

```bash
python scripts/burn/audit_m1b_replications.py \
  --runs research/artifacts/burn-m1b-r2 \
  --out research/artifacts/burn-m1b-r2/audit.json
```

The paired audit compares B0/B1 on identical example IDs and bootstraps by `operand_group`. It is a reporting tool, not a checkpoint selector.

## Evaluate or predict

```bash
cargo run --release -- evaluate \
  research/data/number-theory-m1 \
  research/artifacts/burn-m1b-r2/B1/seed-20261228/best-model \
  research/artifacts/burn-m1b-r2/B1/seed-20261228/re_evaluation

cargo run --release -- predict \
  research/artifacts/burn-m1b-r2/B1/seed-20261228/best-model \
  '["LCM",12,18]'
```

The `predict` command reports the neural prediction and then compares it with the independent exact Rust oracle. The oracle result is not fed into model-visible features. `sequence_log_probability` is the constrained autoregressive sequence likelihood; it is not a calibrated probability of answer correctness.

## Experimental safeguards

- The fixed validation split alone selects checkpoints and early stopping.
- Test and OOD data are reported only after training and must not tune the recipe.
- The post-hoc balanced composition diagnostic is not a confirmatory replacement for the original challenge.
- Report the complete prediction distribution, majority baselines and per-template/operator results. A collapsed predictor is a failure even when pooled accuracy appears good.
- A valid mathematical output of zero is permitted in positive-only training. Positive-only refers to valid, well-formed mathematical experiences, not all targets being positive integers.

## Build status of this archive

This source archive was assembled in an environment without `cargo` or `rustc`, so it has not been compiled or trained here. The Python corpus validation and tests are run separately and reported in the archive validation summary. Run the Rust commands above on a machine with the stated toolchain before treating the Burn implementation as build-verified.
