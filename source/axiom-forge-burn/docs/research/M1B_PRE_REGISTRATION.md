# Axiom Forge M1b — Pre-registration for the next number-theory experiment

**Status:** Proposed protocol, to be frozen before the next training run.  
**Motivation:** M1 showed constant-answer collapse on held-out compositions.

## 1. Research question

Does representing number-theoretic expressions as typed operator trees and supervising intermediate results improve compositional generalization compared with a raw character sequence model trained only on final answers?

## 2. Arms

- **A — Character baseline:** M1 serialized expression Transformer, but with sufficient validation-selected training and collapse monitoring.
- **B — Structured AST model:** typed operator nodes, positional child roles and numeric leaf encodings; shared operator/number representations.
- **C — AST + intermediate supervision:** same architecture as B, additionally predicts each internal node's exact value.
- **D — Orderless baseline:** character/operand frequency control.
- **E — Constant baselines:** training-majority and constant-`1`; evaluation-majority shown as a diagnostic upper bound for constant predictors, never as a training baseline.
- **F — Exact oracle:** deterministic answer ceiling.

Parameter count and training-compute comparisons must be reported. If exact matching is impractical, state the mismatch.

## 3. Dataset conditions

Keep the original M1 corpus frozen. Generate a new versioned dataset with:

1. a natural-frequency composition challenge;
2. a target-balanced challenge sampled separately within each withheld composition template;
3. a magnitude-only challenge;
4. a combined composition + magnitude challenge;
5. a held-out AST-shape challenge with familiar operators and operands;
6. standard train/validation/test groups with no expression or operand-group leakage.

Every challenge's generation seed, target distribution, family distribution, AST depth, operand range and hash must be fixed before training. The balanced challenge must not be used to tune the model after each seed.

## 4. Mandatory metrics

- free-running exact answer match;
- teacher-forced answer-token accuracy and teacher-forced exact sequence match;
- valid integer output rate;
- mean absolute error;
- unique predicted values, top prediction share and prediction entropy;
- target distribution, training-majority accuracy and constant-`1` baseline accuracy;
- macro-average accuracy by withheld template and answer class;
- accuracy by operator, AST depth, operand magnitude and result digit length;
- paired cluster bootstrap intervals over operand groups.

A collapsed predictor is not accepted even when its pooled exact match looks high.

## 5. Fixed model-selection policy

- Validation alone selects epoch, checkpoint and training hyperparameters.
- Test and all OOD sets remain sealed until recipe freeze.
- Use three model seeds on the same fixed dataset and challenge examples.
- Report full split scores; a sampled pilot may be used for debugging only and must be labelled as sampled.

## 6. Acceptance gate

Retain the M1 numeric gate as a starting threshold: at least 60% exact match on held-out compositions and at least a 10 percentage-point advantage over the strongest non-neural shortcut baseline, with a paired 95% cluster-bootstrap lower bound above zero.

Additional mandatory safeguards:

- no run may have a single prediction value on the balanced composition challenge;
- top prediction share must be below 50% on the target-balanced challenge;
- macro accuracy must be reported for every withheld template;
- all exact-oracle and data-integrity checks must pass;
- the result must reproduce across three seeds.

If these conditions are not met, report the failure and do not change thresholds after observing test/OOD results.

## 7. Interpretation

If AST structure and intermediate supervision improve balanced composition generalization, this supports the claim that explicit structure and relational supervision help the learner compose known operators. It does not by itself prove a uniquely meaningful latent world model.

If the structured model also fails, examine whether the generated curriculum, task scale, numeric representation, model capacity or objective is inadequate. Do not interpret one architecture's failure as proof that the entire knowledge-centric approach is impossible.

If behavior becomes reliable, only then proceed to hidden-state relation probes, orderless and untrained controls, and matched activation interventions.
