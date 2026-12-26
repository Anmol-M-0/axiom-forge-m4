# Axiom Forge — Numbers v0.1.0 dataset card

## Summary

A deterministic synthetic dataset for elementary number concepts and number theory. It is generated from a versioned ontology, explicit scenario constructors, and executable arithmetic oracles. No LLM is used to create labels in this release.

The bundled reference profile uses `max_number=60`, `pair_limit=15`, seed `20261225`, and two surface renderers per eligible scenario.

## Contents

- 47 knowledge records: 20 concepts, 12 typed relations, 10 rules, and 5 boundary facts.
- 20 task families spanning concept definitions, rules, decimal representation, parity, primes/composites, factors, prime factorization, divisibility, arithmetic, inverse arithmetic, HCF/GCD, LCM, the HCF–LCM identity, coprimality, counterexamples, and application/composition tasks.
- Ideal/programmatic questions and empirical-style applications (equal grouping and repeating events).
- A standard train/validation/test split, plus held-out magnitude and composition challenge splits.
- Canonical JSONL examples with structured answers, explanation, concept IDs, scenario/template IDs, split-group IDs, oracle cases, and SFT messages.

The corpus is generated at build time; exact record counts are recorded in `data/generated/numbers-v0.1.0/manifest.json` and validated against the shipped files. The root `sft.jsonl` is training-only. Evaluation SFT exports remain isolated under `splits/`.

## Intended uses

- Prototype small-model supervised fine-tuning for elementary number reasoning.
- Test whether a model learns number properties and relationships across task families.
- Compare neural outputs against deterministic arithmetic oracles.
- Evaluate generalization across unseen operand groups, larger magnitudes, and selected multi-step combinations.
- Exercise the project's domain-pack, schema, validation, and provenance pipeline.

## Not intended for

- Claiming broad mathematical competence or complete world knowledge.
- Replacing exact arithmetic code in production systems.
- Evaluating natural language understanding independently of the supplied templates.
- Establishing multilingual performance; the initial data is English-only.
- High-stakes use without independent validation.

## Generation and labels

Numeric labels are produced by deterministic Python functions in `src/axiom_forge/oracles.py`. Concept definitions and rules are project-authored and stored in `src/axiom_forge/ontology.py`. Word-problem targets are generated from explicit structured scenarios; the validator recomputes complete grouping and time-schedule records where applicable.

The included AI Use-Case Atlas is a planning catalog only. Its 1,010 use cases are marked `training_eligible: false`; they are not silently converted into labelled examples.

## Split policy and leakage controls

- Surface variants of one scenario share a split group.
- Related records using the same standard numeric operand pair are grouped together across arithmetic, divisibility, HCF/LCM, and application families.
- The standard test split holds out underlying numeric groups, not new mathematical algorithms.
- `ood_magnitude` uses values above the standard number range.
- `ood_composition` combines a number-theory operation with a downstream interpretation.
- The OOD splits are challenge sets and must not be included in training or used for routine model selection.

This is not a complete anti-contamination guarantee. The standard splits share task families and renderer families. Strict held-out renderers, stronger composition holdouts, and external independent test sets are planned.

## Known limitations

- Only one domain pack is implemented in v0.1.0.
- The number range and operation mix are configurable but not exhaustively enumerated over all integer sizes.
- OOD composition currently covers two selected patterns: HCF to equal grouping, and LCM to repeating-event schedules.
- The natural-language renderers are intentionally simple and English-only.
- Project-authored definitions/rules need external expert review before being treated as a formal curriculum reference.
- A correct oracle label does not guarantee that the example's explanation is pedagogically optimal.
- Dataset volume, validation pass, or low training loss does not establish that a model acquired the desired internal concepts. That requires held-out capability experiments and shortcut baselines.

## Reproducibility

The seed, parameters, generator version, split counts, task-family counts, and SHA-256 hashes are recorded in the dataset manifest. Re-running the same generator version with identical parameters produces byte-identical dataset files.

## Licensing note

The repository's MIT license applies to the Axiom Forge code and project-authored materials. It does not assert ownership or a new license for the bundled AI Use-Case Atlas reference snapshot. Confirm that source asset's rights before redistributing it outside the original project context.

## Number Theory M1 model experiment (v0.2.0 dataset, reviewed in project v0.2.1)

A separate canonical formal-expression dataset is generated at `research/data/number-theory-m1/`. It contains 19,013 exact-label tasks across standard operand-group splits, held-out operator compositions, magnitude OOD and combined OOD. It is a model research corpus, not a natural-language benchmark. See `docs/research/NUMBER_THEORY_M1_CHARTER.md`.

The first three-seed model run is a **negative pilot**: all Transformer runs collapsed to the constant output `1` on held-out composition and combined OOD. The reported exact-match percentages were equal to the fraction of answers equal to `1`. Do not describe this as compositional learning. See `docs/research/M1_NEGATIVE_FINDINGS.md` and `docs/research/M1B_PRE_REGISTRATION.md`.

A 117-example target-balanced challenge exists as a post-hoc shortcut diagnostic. It is explicitly non-confirmatory and must not be substituted for a pre-registered test set.
