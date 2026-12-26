# Axiom Forge M1 — Number Theory Model Hypothesis Test

**Status:** First executable research pilot  
**Version:** `axiom-number-theory-m1-v0.2.0`  
**Domain:** Elementary number theory and compositional operator semantics  
**Primary language:** Canonical formal expressions (not natural language)

## 1. Why this domain

Number theory provides exact, independently computable labels; crisp definitions and boundaries; many reusable relationships; and controlled ways to vary magnitudes, representations, and composition depth. This makes it suitable for a falsifiable study of whether structured synthetic curricula can teach a small randomly initialized neural model reusable mathematical relationships.

The project is not attempting to prove that a finite dataset can teach all of mathematics. It tests a narrower claim about compositional number-theoretic behavior.

## 2. Primary hypothesis

> Joint exposure to elementary number-theoretic operators, their exact semantics, and selected compositions enables a small randomly initialized neural sequence model to solve withheld compositions more reliably than an orderless input-statistics baseline, on operand ranges represented during training.

The phrase *more reliably* is operationalized by held-out-composition exact-match accuracy and paired comparisons against the orderless baseline. A single seed is a pilot, not a scientific conclusion.

## 3. Null hypothesis

> Apparent performance can be explained by memorization, operand/token frequencies, shallow task patterns, or data-generation artifacts, without evidence of useful sequence-sensitive compositional generalization.

The null is not rejected merely because training loss falls, the model solves familiar expressions, or a probe can decode information from hidden states.

## 4. What this M1 experiment does and does not test

### It tests

- whether a random-init neural model learns a small formal number-theory language;
- whether it can evaluate expression forms whose operator composition was withheld;
- whether it extrapolates to larger operands;
- whether sequence order/structure adds value beyond a character-count baseline;
- per-operator and per-expression-depth error patterns.

### It does not test

- natural-language mathematical question answering;
- human-like mathematical proof or unrestricted theorem discovery;
- multilingual understanding;
- a complete internal world model;
- causal understanding from hidden-state probes;
- advanced number theory or production reasoning capability.

The formal-expression choice intentionally isolates the mathematical semantics from natural-language parsing. Natural-language tasks are a later experiment and must not be used to disguise a failure in the formal task.

## 5. Formal language and domain

The initial expression operators are:

- Binary: `GCD(a,b)`, `LCM(a,b)`, `COPRIME(a,b)`, `DIVIDES(a,b)`.
- Unary: `ISPRIME(n)`, `TAU(n)`, `PHI(n)`, `SIGMA(n)`, `OMEGA(n)`, `BIGOMEGA(n)`.
- Compositions: selected unary-over-binary and nested binary expressions.

All arguments are positive integers in this first experiment. `DIVIDES(a,b)` means that `a` divides `b` exactly. Boolean results are serialized as `0` or `1`. The result ceiling is 65,535; expressions exceeding it are omitted and counted in the manifest's generation parameters. This is a bounded experimental language, not the final v3.3 DSL.

## 6. Experimental arms

### A — Sequence-sensitive model

A small decoder-only character Transformer, randomly initialized, trained on canonical expressions and integer answers. Loss is applied only to answer characters and end-of-answer token. No pretrained embeddings or external model weights are used.

### B — Orderless control

An MLP receives normalized character-frequency features from the same expression, without character positions or syntax tree structure, and predicts `log(1 + answer)`. Predictions are rounded back to integers. This is an intentionally simple shortcut control, not a matched-capacity sequence model.

### C — Exact oracle

A deterministic independent Python implementation calculates each result. It defines the task's mathematical ceiling and is not a learned model.

### D — Random-init control

The randomly initialized sequence model is evaluated before training for a sanity baseline. The training script can be extended to retain this score in later runs.

## 7. Dataset splits

| Split | Operand range | Construction | Purpose |
|---|---:|---|---|
| Train | 2–60 | Standard primitive and seen-composition templates | Learning |
| Validation | 2–60 | Held-out operand groups, seen templates | Model selection |
| Test | 2–60 | Held-out operand groups, seen templates | In-distribution generalization |
| `ood_composition` | 2–60 | Three withheld operator compositions | Composition transfer |
| `ood_magnitude` | 61–100 | Familiar templates, unseen operand range | Magnitude extrapolation |
| `ood_combined` | 101–150 | Withheld compositions and unseen magnitude | Combined stress test |

Standard records sharing an operand group remain in one standard split. The composition challenge deliberately reuses the familiar operand range and primitive operations while withholding particular operator combinations; it measures recombination, not entity-disjoint generalization. The combined challenge uses a disjoint higher operand range.

Do not tune on `test`, `ood_composition`, `ood_magnitude`, or `ood_combined`. `validation` is for model selection only.

## 8. Generation and oracle independence

1. Generate an AST from a bounded template and operand sampler.
2. Compute the expected integer label using the generator's exact mathematical implementation.
3. Serialize the expression in canonical syntax.
4. Independently recompute every label in `research/number_theory_oracle.py` during validation.
5. Reject the dataset if any mismatch, duplicate cross-split expression, held-out-composition training leak, hash mismatch, or split-export inconsistency is found.

The oracle implementation uses direct divisor enumeration / trial factorization and Python's exact integer arithmetic. It is isolated from the neural model. For future milestones, add a second implementation in a different language (for example Rust) to reduce correlated implementation errors.

## 9. Metrics

Primary:

- exact integer match;
- valid integer output rate;
- mean absolute error.

Slices:

- root operator;
- expression depth;
- split/regime;
- answer magnitude and digit length (added in the evaluation report as the corpus grows).

A high exact-match score on `test` is not sufficient. The central outcome is the gap between the sequence model and the orderless control on `ood_composition`, with confidence intervals from repeated seeds and paired bootstrap over examples or operand groups.

## 10. Pre-registered evidence threshold for a positive result

A positive result requires all of the following in a replicated run:

1. Three independent training seeds with fixed data seed and frozen hyperparameters.
2. Mean `ood_composition` exact match of at least 60% for the sequence model.
3. At least a 10 percentage-point mean advantage over the orderless baseline on `ood_composition`.
4. A paired 95% bootstrap confidence interval for the sequence-minus-orderless difference whose lower bound is above zero.
5. No evidence of a held-out template leak or evaluator defect.
6. The result must be reported alongside in-distribution, magnitude and combined OOD performance; no metric may be hidden.

This threshold is an engineering research gate, not a universal definition of mathematical understanding. If it is not met, report the failed criterion rather than changing the threshold after seeing the results.

## 11. Failure diagnosis

| Pattern | Likely interpretation | Next controlled experiment |
|---|---|---|
| Low train and validation accuracy | Underfit, tokenization or optimization failure | Verify data/labels; capacity and training-duration ablation |
| High train, low standard test | Operand memorization or weak numeric generalization | Grouped splits, range and value-family holdouts |
| High standard test, low composition OOD | Operator semantics learned weakly or composition not learned | Add explicit intermediate-state supervision; compare tree-depth curriculum |
| Transformer does not beat orderless control | Sequence structure not adding useful signal, or model failed to use it | Operand-role counterexamples, permutation and syntax ablations |
| Good low-range, poor magnitude OOD | Numeric extrapolation limitation | Digit-level arithmetic objectives and magnitude curriculum |
| Both models strong on OOD composition | Task may be shortcut-solvable or too easy | Increase held-out structural complexity and controls |
| Oracle/validator mismatch | Dataset or evaluation is invalid | Stop training claims; repair oracle and regenerate |

A failed model is a valid research result only if the experiment itself is valid and the failure is localized. An invalid dataset or broken training run is not evidence against the hypothesis.

## 12. Planned follow-up experiments

- M1b: three-seed replication, more operator-composition templates, paired bootstrap, value/digit-length slices.
- M2: AST/tree encoder versus serialized Transformer; structured numeric features versus character-only input; task-specific versus shared encoders.
- M3: intermediate derivation targets, factorization traces, Euclidean algorithm, proof-step supervision and relation prediction.
- M4: v3.3 typed values, units, explicit unknown/error semantics and a formal interpreter adapter.
- M5: natural-language renderer holdouts and independently authored human-reviewed questions.
- M6: hidden-state probes, orderless/untrained controls, matched random interventions, and causal limitations.

## 13. Reproducibility

Every run records dataset manifest/hash, data seed, model seed, code version, Python/PyTorch versions, architecture, optimizer, epochs, batch size, device, and per-split metrics. The initial pilot is CPU-pinned. At least three independent model seeds are required before a positive claim.
