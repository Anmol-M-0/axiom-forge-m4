# Axiom Forge v0.2.1 — Build and Research Validation Summary

## Project validation

- Package version: `0.2.1`
- Python version requirement: `>=3.10`
- Core runtime dependencies: none
- Research training extra: `torch>=2.2`
- Editable install smoke test: PASS (`Axiom Forge 0.2.1`)
- Unit tests: PASS (16 tests)

## Existing number-domain corpus

- Path: `data/generated/numbers-v0.1.0`
- Validation: PASS
- Examples: 6,366
- Knowledge records: 47
- Split counts: train 4,392; validation 510; test 770; OOD magnitude 574; OOD composition 120
- Errors: 0

## Number Theory M1 research corpus

- Path: `research/data/number-theory-m1`
- Examples: 19,013
- Split counts: train 10,932; validation 1,503; test 1,319; OOD composition 1,259; OOD magnitude 3,600; OOD combined 400
- Independent oracle / split / hash validation: PASS
- Errors: 0
- Held-out composition training leaks: 0

## Balanced composition diagnostic

- Path: `research/data/number-theory-m1/ood_composition_balanced.jsonl`
- Examples: 117
- Separate independent oracle validation: PASS
- Errors: 0
- Scientific role: post-hoc shortcut diagnostic only, not confirmatory evidence

## Model experiment

- Three random-init Transformer seeds completed.
- Same 256 examples per evaluation split used across seeds.
- The Transformer output collapsed to the constant answer `1` on held-out composition and combined OOD in all three seeds.
- The 51.17% OOD composition score equals the target share of `1` in the sampled challenge.
- Balanced diagnostic score: 14.53%, equal to constant-`1` baseline.
- Scientific verdict: negative pilot; compositional-learning hypothesis not demonstrated.

See `docs/research/M1_NEGATIVE_FINDINGS.md` for full analysis and `docs/research/M1B_PRE_REGISTRATION.md` for next experimental controls.
