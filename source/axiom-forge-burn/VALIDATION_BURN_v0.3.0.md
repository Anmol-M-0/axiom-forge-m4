# Axiom Forge v0.3.0 — Burn implementation validation

**Status: source/config and Python-side validation passed; Rust compile and neural training not run in the build environment.**

## Delivered implementation

- Burn 0.22.1 pinned exactly.
- Minimum Rust version 1.95 (Burn 0.22.1 published MSRV).
- Explicit Burn features: `std`, `optim` (autodiff + optimizer), `flex` (pure-Rust CPU), and `store` (checkpoint persistence).
- Typed fixed-slot AST MLP encoder, autoregressive decimal decoder, and intermediate operation-node prediction head.
- B0 answer-only and B1 intermediate-supervision experiment arms.
- Positive-only valid mathematical training examples; oracle-computed targets are supervision only and are not model-visible input features.
- Independent Rust number-theory oracle, deterministic integer output grammar, and post-generation exact checking.
- Per-example outputs, prediction-collapse metrics, majority baselines, per-template/operator/depth/target reporting, teacher-forced token metrics, run manifests and paired operand-group bootstrap audit.
- Preserved earlier M1 constant-answer collapse as a negative research result.

## Validation results

| Check | Result |
|---|---:|
| Main M1 number-theory corpus | PASS — 19,013 examples, 0 errors |
| Main corpus split isolation | PASS — 0 held-out composition train leaks |
| Post-hoc balanced composition diagnostic | PASS — 117 rows, 0 errors |
| Python test suite | PASS — 19 tests |
| Burn source/config static validation | PASS — 23 checks |
| Replication shell syntax | PASS |
| Audit script CLI/help and paired bootstrap tests | PASS |
| Rust `cargo test` | NOT RUN — Cargo unavailable |
| Rust compile / link | NOT RUN — Rust toolchain unavailable |
| Burn model training / checkpoint generation | NOT RUN — Rust toolchain unavailable |
| `Cargo.lock` | Not generated — Cargo unavailable |

## Important qualifications

1. The Burn model in this milestone is an inspectable fixed-slot AST MLP baseline. It is not the final Axiom Model architecture and it is not a Transformer.
2. The original 19,013-example corpus is kept frozen for the B0/B1 comparison. Its training distribution is imbalanced: root `TAU` has 2,470 rows, while `OMEGA`, `BIGOMEGA`, and `ISPRIME` each have 51. The training target mode is `1` (31.9%); the original OOD composition target share of `1` is 52.7%.
3. The 117-row balanced composition challenge is a post-hoc diagnostic, not a confirmatory holdout. It must not be used to tune the recipe or claim generalization.
4. Sequence log probability and teacher-forced token ECE/Brier are not calibrated answer-correctness probabilities.
5. No neural capability is marked validated until the Burn code compiles, B0/B1 replications run, and the fixed evaluation report is audited.
6. A successful deterministic oracle check establishes the answer for the supported expression and value envelope; it does not establish that the neural model derived the answer correctly or has learned an internal mathematical world representation.

## Build and experiment commands

Use Rust 1.95+ and Cargo:

```bash
cargo test
cargo run --release -- validate research/data/number-theory-m1
scripts/burn/run_m1b_replications.sh
python scripts/burn/audit_m1b_replications.py \
  --runs research/artifacts/burn-m1b-r2 \
  --out research/artifacts/burn-m1b-r2/audit.json
```

Do not call this milestone compile-verified or trained until those Rust commands complete successfully.
