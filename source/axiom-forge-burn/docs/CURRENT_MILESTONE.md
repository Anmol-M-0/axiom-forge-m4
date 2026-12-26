# Current milestone — v0.3.0 Burn-native M1b implementation

## Direction

Axiom Forge remains a knowledge-centric learning experiment with number theory as its first bounded domain. The positive-only learning premise is preserved: the neural network is trained on well-formed, mathematically valid formal expressions. Correct results may be zero or one; positive-only refers to valid experiences, not to the sign of an answer.

## Burn implementation delivered in source

- Burn 0.22.1 pinned exactly; Flex pure-Rust CPU backend; explicit optimizer/autodiff and checkpoint-store features; Rust 1.95 MSRV.
- Fixed-slot typed AST encoder with one-hot decimal features and tree-depth/child-role metadata.
- Autoregressive decimal answer decoder, teacher-forced token cross-entropy and deterministic output grammar.
- Auxiliary intermediate operation-node value prediction head.
- B0 answer-only and B1 intermediate-supervision arms with fixed three-seed replication script.
- Independent exact Rust oracle; no oracle target is present in model-visible features.
- Evaluation includes free-running exact match, output diversity/collapse, majority baselines, per-operator/depth/template/target metrics, intermediate-node metrics, token NLL/Brier/ECE and per-example predictions.
- Model capability manifest, run manifests with source/config/dataset hashes, and deterministic checkpoint selection policy.

## Preserved M1 negative finding

The earlier Python character Transformer emitted constant answer `1` for every sampled held-out composition example across three seeds. Its aggregate accuracy matched the target prior. This remains a negative result; it is not overwritten by the Burn M1b implementation.

## Frozen corpus audit

The 19,013-record corpus independently validates. However, training operator exposure is imbalanced: TAU has 2,470 examples while OMEGA, BIGOMEGA and ISPRIME have 51 each. The training target mode is `1` at 31.9%; the OOD composition target `1` share is 52.7%. M1b keeps the corpus unchanged for comparison. A separately versioned expanded positive-only curriculum is required for later experiments.

## Validation status

- Python number-theory corpus validation: PASS, 19,013 rows, zero errors.
- Post-hoc balanced diagnostic validation: PASS, 117 rows, zero errors.
- Python unit tests: 20 passed.
- Burn source/config static integrity checks: PASS.
- Update 2026-12-25: the Rust compiles (three small fixes), all 20 Rust tests pass and short training runs work on train and validation
  rows. A new arm shares each operator's weights ([`burn/EXPERIMENT_SHARED.md`](burn/EXPERIMENT_SHARED.md)). **M1b itself has not been run.** Its
  metric `intermediate_node_exact_match` could not rise above about 0; recipe 2 repairs that
  ([`burn/EXPERIMENT_M1B.md`](burn/EXPERIMENT_M1B.md#recipe-2)).
- As originally supplied: Rust compile, Burn unit tests and Burn training: **NOT RUN** because this build environment does not contain `cargo` or `rustc`. The archive does not include a generated `Cargo.lock` because Cargo was unavailable. The package must not be treated as compile-verified until `cargo test` and a smoke training run pass on a Rust 1.95+ machine.

See `docs/burn/BUILD_AND_VALIDATE.md`, `docs/burn/EXPERIMENT_M1B.md`, `docs/burn/DATASET_AUDIT.md` and `docs/research/M1_NEGATIVE_FINDINGS.md`.
