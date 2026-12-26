# Splits, generalization, and evaluation

Synthetic data can make a model look good for the wrong reason. A generator may repeat wording, expose answer-position shortcuts, or make train and test examples differ only in random values while preserving the same narrow construction.

## v0.1 split policy

- Standard scenarios are grouped using stable `split_group_id` values derived from their underlying number or operand pair. Where the same operand pair appears in arithmetic, HCF/LCM, divisibility, or an application story, it shares a group.
- All surface variants of a semantic scenario stay in the same split.
- Standard groups are assigned deterministically to train/validation/test with an 80/10/10 hash bucket policy.
- `ood_magnitude` uses operands above the configured standard range.
- `ood_composition` contains multi-step word problems that combine number-theory operations with a downstream interpretation.
- SFT exports are separated by split; the root `sft.jsonl` contains only `train`.

This is stronger than splitting individual paraphrase rows at random, but it is not a complete defense against contamination. Many different problems share mathematical structures. Standard splits intentionally share task families and most renderers so they measure interpolation over held-out scenario groups, not full algorithmic extrapolation.

## Evaluation rules

1. Train only on `sft.jsonl` unless a different explicit training manifest is created.
2. Use validation for model selection; do not tune against test or OOD metrics.
3. Keep `ood_magnitude` and `ood_composition` untouched until the model and training recipe are frozen.
4. Report performance by task family, concept, numerical range, parity, prime/composite class, operand relationship, result magnitude, and scenario type.
5. Compare against exact deterministic baselines. If a model fails where an exact oracle is available, investigate representation/format/training before generating more volume.
6. Test permutation of prompt wording, operand order where semantically valid, symbol choice, unit choice, and context. Do not apply transformations that change the mathematical answer.
7. Add independently authored and externally sourced tests before claiming real-world generalization.

## Known limitations and next work

- Surface renderers are not yet held out as independent generator families. A strict `ood_surface` split is planned.
- Standard groups hash by a numeric group key; this does not create a fully disjoint abstract mathematical rule space.
- The OOD composition split tests two selected composites (HCF→equal groups and LCM→repeating events), not arbitrary-depth mathematical reasoning.
- There are not yet property-based fuzz tests, external benchmarks, or human-reviewed natural-language interpretations.
- The current examples are English-only and are not evidence of multilingual capability.

## Required future challenge sets

- Template-family holdout (renderer code never seen during training).
- Compositional holdout (combinations of individually trained operators held out).
- Magnitude and digit-length holdout.
- Boundary holdout (e.g. train without a class of edge cases, then evaluate that class).
- Representation shift (word form, decimal symbols, tables, structured records, units).
- Human-authored empirical questions, with independent adjudication of ambiguous labels.
