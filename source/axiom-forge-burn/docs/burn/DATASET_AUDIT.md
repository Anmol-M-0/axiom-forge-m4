# Frozen M1 corpus audit

The original M1 dataset remains frozen for the Burn M1b comparison. Its labels and held-out splits are revalidated by the existing Python validators and by the Rust oracle loader.

## Important distribution findings

- The train split contains 10,932 rows and 657 distinct target integers.
- The training target mode is `1`: 3,486 / 10,932 (31.9%). Target `0` appears 2,238 times (20.5%).
- Root-operator exposure is not uniform: TAU has 2,470 training rows; GCD 1,988; DIVIDES 1,900; but OMEGA, BIGOMEGA and ISPRIME have only 51 rows each.
- The held-out composition split contains 1,259 rows. Target `1` appears 663 times (52.7%). This makes a constant-1 predictor a strong shortcut on this particular split.
- The 117-row balanced composition set is a post-hoc diagnostic. It shares some expressions and operand groups with the original OOD composition challenge, so it must not be called an independent confirmatory evaluation set.

## Interpretation

These imbalances do not invalidate the exact labels or the frozen split, but they limit what M1b can establish. M1b must use the corpus unchanged to retain comparability with its pre-registration. The next corpus revision should expand rare operator families, provide more varied valid positive experiences, and predefine class/template coverage without leaking the held-out compositions.

The full machine-readable counts are in `research/data/number-theory-m1/dataset_audit.json`.
