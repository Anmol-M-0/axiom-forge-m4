# Shared operator weights: a proposed third pair of arms

Status: **built and smoke-tested on training and validation rows only. Not frozen, and the experiment has not been run.**
The test and OOD splits have not been scored.

## Why

The M1b encoder (`src/model.rs`) gives every tree position its own input weights. GCD at the root and GCD one level down are two
things to learn, and the second is rare in training. If M1b fails on held-out compositions, that alone could be the reason.
In this arm (`src/shared.rs`) each operator has one small network, used wherever it stands. The state of `GCD(12,18)` is then the same
at the root, inside `PHI`, or as the second argument of `DIVIDES`; a test checks this.

## How

- One network turns a number into a state. It sees the digits and log magnitude, not the depth or child role.
- One network for each of the ten operators turns the states of its arguments into its own state, from the leaves up. The order of the
  arguments is visible.
- The state of the root goes to the same answer decoder as in M1b. One value head, shared by all nodes, replaces the head with separate
  weights for each position.
- 1,944,508 parameters, against 2,011,868.

The data, losses, optimizer, budget and checkpoint rule are those of M1b, recipe 2. The recipe is `configs/burn-shared-operators.json`.

| arm | encoder | trace weight |
|---|---|---|
| B0, B1 (M1b, unchanged) | slots | 0, 0.25 |
| S0, S1 | shared | 0, 0.25 |

The main comparison should be S1 with B1, and S0 with B0, on `ood_composition` by paired operand group. Freeze the recipe before
opening the sealed splits. `scripts/burn/audit_m1b_replications.py` only knows B0 and B1 and must be extended first.

## Smoke test, 2026-12-25

Seed 7 (not one of the three registered seeds), six epochs, 1,503 validation rows. **One seed and no held-out compositions: this shows
that the arm trains, not that it is better.**

| arm | exact match | validation loss per answer token |
|---|---|---|
| B0 | 60.9% | 0.729 |
| B1 | 62.1% | 0.725 |
| S0 | 64.4% | 0.684 |
| S1 | 65.3% | 0.629 |
| always "1" | 34.2% | |

Validation comes from the same templates as training, so it cannot say anything about composition.

```bash
cargo run --release -- train research/data/number-theory-m1 /tmp/shared-smoke 7 6 64 0.25 --arm shared --recipe 1 --validation-only
```

`--validation-only` never scores the sealed splits (the loader still checks their labels). Without it, `train` and `evaluate` score every split.

**The old arm did not change:** one epoch with the same seed gives the same evaluation and the same weights as the supplied code, and
checkpoints written by it still load.

## Found on the way: an M1b metric that could not work

`intermediate_node_exact_match` was 0.0 in all four smoke runs, because nothing taught the empty positions before a value. Recipe 2 repairs
this for M1b and for this arm; the table above was made with recipe 1. See [`EXPERIMENT_M1B.md`](EXPERIMENT_M1B.md#recipe-2) for the reason and
the results.
