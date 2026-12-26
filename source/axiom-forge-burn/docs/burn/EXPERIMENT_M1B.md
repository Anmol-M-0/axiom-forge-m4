# Burn M1b — AST structure and intermediate supervision

## Research question

Does a structured AST encoder with intermediate operation-node supervision improve held-out number-theory composition compared with the same model trained only on final answers?

## Arms

- **B0 — answer only:** `--trace-weight 0.0`.
- **B1 — answer + intermediate nodes:** `--trace-weight 0.25`.
- **D — shortcut controls:** constant-one and training-majority baselines.
- **F — exact oracle:** deterministic ceiling, never a learned baseline.

The old character Transformer and orderless MLP are historical M1 baselines; they are not implemented as Burn arms in this package.

## Dataset

The original M1 corpus is frozen under `research/data/number-theory-m1`. The Rust loader independently parses ASTs, verifies rendered expressions and AST metadata, recomputes all result labels, and rejects duplicate IDs, duplicate expressions and operand-group leakage.

Splits: train, validation, test, ood_composition, ood_magnitude and ood_combined. The separate 117-record balanced challenge is loaded only as a post-hoc diagnostic and never enters gradient training.

## Positive-only training

All neural training records are well-formed and mathematically valid formal expressions with exact oracle outputs. There are no malformed or adversarial prompts used as negative examples. Correctly generated zero-valued targets (e.g. a divisibility predicate returning false) are retained as valid mathematical experiences.

## Fixed recipe

`configs/burn-m1b-r2.json` describes the three seeds and two arms:

- Burn 0.22.1 / Flex CPU;
- Adam, learning rate 0.001;
- batch size 64;
- maximum 30 epochs;
- early-stop patience 6;
- seeds 20261228, 20261229, 20261230;
- checkpoint selection by validation composite loss only.

## Recipe 2

Approved by the project owner on 2026-12-25, **before any M1b run** and before the test or OOD splits were scored.

Recipe 1 (`configs/burn-m1b.json`, kept unchanged) could not produce one of the mandatory metrics. An intermediate value stands right-aligned
in 20 positions. The loss skipped the empty positions before it, but `intermediate_node_exact_match` needs them predicted as empty, so it
stayed near 0 whatever the model learned.

Recipe 2 also teaches those empty positions, for the nodes that recipe 1 already scored. The digits keep their own average, so they weigh as
much as before; the empty positions get a second average, added to it. Data, model, seeds, optimizer, budget and trace weight are unchanged.

- **B0 is the same in both recipes.** B1 trains differently.
- B1's checkpoint is chosen by its composite validation loss, which now includes the new term. Do not compare that number between recipes or arms.
- For B0 the metric means nothing: its intermediate head is not trained.

Smoke test, seed 7, six epochs, validation only (877 intermediate values). **One seed: it shows that the metric works, no more.**

| arm | recipe | answers right | intermediate values right |
|---|---|---|---|
| B0 | 1 and 2, identical | 60.9% | 0% |
| B1 | 1 | 62.1% | 0% |
| B1 | 2 | 61.8% | 52.9% |
| S1 ([shared weights](EXPERIMENT_SHARED.md)) | 1 | 65.3% | 0% |
| S1 | 2 | 65.2% | 54.4% |
| always "1" | | 34.2% | 41.4% |

`--recipe 1` still trains exactly as before. The audit script refuses to compare runs of different recipes.

## Mandatory metrics

Free-running exact match; valid integer rate; mean absolute error; unique predicted values; top prediction share; target distribution; constant-one and training-majority baselines; accuracy by root operator, AST depth, AST template skeleton and target value; intermediate-node exact match; token NLL/Brier/ECE; sequence log likelihood; generated-token entropy; per-example predictions.

Token calibration metrics are not answer-level calibration. Sequence likelihood is not calibrated probability of correctness.

## Acceptance discipline

1. Validation only selects checkpoints and recipe parameters.
2. Do not tune on test/OOD or post-hoc balanced diagnostic results.
3. Report each seed separately and aggregate only with appropriate uncertainty estimates.
4. A single-answer predictor on a balanced challenge is shortcut collapse even if pooled accuracy appears high.
5. Report the training-majority baseline for every test distribution.
6. No success claim until the Rust implementation compiles, runs and reproduces all three seeds.

## Interpretation

A B1 improvement would support the value of intermediate supervision on this task and dataset. It would not prove a general latent world model. A failure of this AST MLP would be evidence about this representation, architecture, optimization and curriculum—not proof that the Axiom knowledge-centric hypothesis is impossible.
