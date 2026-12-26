# Axiom Forge + M4 bundle

2026-12-25, third edition. Projects side by side, **not merged yet**.

| folder | what it is | changed since the first edition |
|---|---|---|
| `axiom-forge-burn/` | Axiom Forge v0.3.0: number-theory data, exact oracle, Burn model | a second encoder that shares each operator's weights; `--arm`, `--recipe`, `--validation-only` |
| `llm-foundry-M4-design/` | M4 design, now version 3.4 | the language: every step must fit, size limits, strict requests, listed names |
| `foundry-exec/` | **new:** M4 stage 1 in Rust, the checker and executor | |
| `bounded-sim/` | **new:** prototype of the bounded simulation | |

## Checked

- **M4 language 3.4:** all 494 cases and 82 requests pass in Python and in Rust. The two give the same bytes on a million random requests.
- **M4 breaks:** the cases notice 877 of 885 deliberate breaks of the prototype; the other 8 cannot change a result. Of 545 breaks of the Rust, 539 are noticed; the other 6 cannot either.
- **Axiom:** 20 Rust and 20 Python tests pass. With `--recipe 1` the old encoder still scores exactly the same, and its checkpoints still load.
- **Axiom, new arm:** trains in a six-epoch smoke test on train and validation only. **This is not a result**; test and OOD were not scored.
- **Simulation:** on operator combinations never used in training, the network solves 53% to 57% of tasks within 100 engine calls; the best simple
  search solves 4.5%. **But the search is faster in time:** this small world can simply be searched through ([results](bounded-sim/README.md)).

## Open

- **M4: the seed has still not been run.** `data/decisions/` is needed. Until then stage 1 is not finished.
- **M4:** `foundry-exec` is not yet a crate of the foundry workspace; the people test needs a large pool of different questions.
- **Axiom: M1b has not been run.** It is ready with recipe 2, which repairs a mandatory metric that could not rise above 0
  ([details](axiom-forge-burn/docs/burn/EXPERIMENT_M1B.md#recipe-2)).
- **Axiom:** the shared arm is a proposal; its recipe must be frozen before the sealed sets are opened.
- fslabsallocator keeps evolving alongside the project, built around AI training and inference. The engine and the simulation work in requests of
  a known maximum size: the first workloads for its arena-per-request work (D15). Nothing has been measured on them yet.

## Commands

```bash
cd axiom-forge-burn && cargo test --locked
```

```bash
cd foundry-exec && cargo test
```

```bash
cd bounded-sim && cargo test --locked
```

```bash
cd llm-foundry-M4-design && python3 docs/results/m4-design/review7/lang34.py docs/spec/cases.json
```

`SHA256SUMS` in this folder covers every file in the bundle.
