# Decision Neural Network Capability POC (Rust)

A Rust-first proof of concept combining **learned neural decision policies** (built with [Burn](https://burn.dev/) 0.22.1 on the pure-Rust Flex CPU backend) with **exact, deterministic execution and verification engines** (`#![forbid(unsafe_code)]`, checked arithmetic, zero-guesswork rule evaluation).

The core idea: **neural networks propose; exact Rust engines execute and verify.** The network never fabricates an arithmetic result or rule outcome—it scores candidate steps or predicts structured representations, while deterministic Rust code enforces bounds, validity, and exact semantics.

```mermaid
flowchart LR
    T["Task / Rules & Facts"] --> N["Neural Layer (Burn / Rust)"]
    N -->|"candidate steps / AST"| E["Exact Rust Engine"]
    E -->|"valid result or refusal"| D["Verified Decision / Feedback"]
    E -.->|"never guessed by model"| C["Hard Bounds & Type Checks"]
```

## Components

| Path | Role | Stack |
|---|---|---|
| [`source/bounded-sim/`](source/bounded-sim/) | **Flagship POC:** Neural step-selection policy navigating a bounded arithmetic world verified by an exact engine | Rust 2024, Burn `=0.22.1` (Flex CPU), `#![forbid(unsafe_code)]` |
| [`source/foundry-exec/`](source/foundry-exec/) | **M4 Rule Engine (Stage 1):** Exact checker and executor for M4 rule language 3.4 with 256-bit checked arithmetic | Rust 2024, zero dependencies, `#![forbid(unsafe_code)]` |
| [`source/axiom-forge-burn/`](source/axiom-forge-burn/) | **Axiom Forge v0.3.0:** Structured-AST neural learner, shared-operator encoder, exact oracle, and Python data generator | Rust 2024, Burn `=0.22.1`, Python 3.10+ stdlib |
| [`source/llm-foundry-M4-design/`](source/llm-foundry-M4-design/) | M4 language 3.4 specification, architecture docs, reviews 2–7, and 494-case test suite | Markdown, JSON, Python |
| [`examples/`](examples/) | Sample JSON and JSONL decision requests for `foundry-exec` | JSON |

## Flagship Result: Neural Step Selection (`bounded-sim`)

In [`source/bounded-sim/`](source/bounded-sim/), a ~179k-parameter Burn MLP (`Net`) observes three table numbers (2–99), a goal number, and remaining steps, then scores valid operator steps (`add`, `subtract`, `multiply`, `GCD`, `LCM`, `phi`, `tau`, `sigma`). The exact engine enforces a 3-step horizon, range `[1, 9999]`, and novelty.

**Generalization test:** 16 of the 64 ordered two-operator compositions ("B applied to a result of A") are completely held out from training. Every held-out task is verified impossible without using a held-out composition. Each operator still appears on both sides with other partners during training.

Trained on 60,000 practised tasks across 3 seeds and evaluated on 1,000 tasks per split (half 2-step, half 3-step). Results are recorded in [`source/bounded-sim/results/`](source/bounded-sim/results/).

### Held-out operator combinations (1,000 tasks)

| Strategy | 10 engine calls | 100 engine calls | 1,000 engine calls | 3-step @ 1,000 calls | Single attempt (no backtrack) |
|---|---:|---:|---:|---:|---:|
| Random attempts | 0.2% | 2.3% | 16.5% | 1.0% | 0.0% |
| Shortest first | 0.0% | 2.4% | 29.5% | 0.0% | — |
| Closest first | 0.3% | 4.5% | 25.4% | 3.2% | — |
| **Network first (seeds 1–3)** | **12.0%–14.2%** | **53.1%–57.2%** | **92.6%–93.2%** | **85.2%–86.4%** | **7.5%–7.8%** |

### Practised combinations, new numbers (1,000 tasks)

| Strategy | 10 engine calls | 100 engine calls | 1,000 engine calls | Single attempt (no backtrack) |
|---|---:|---:|---:|---:|
| Random attempts | 1.1% | 6.3% | 31.9% | 0.2% |
| Shortest first | 0.0% | 6.0% | 42.0% | — |
| Closest first | 1.2% | 14.2% | 40.9% | — |
| **Network first (seeds 1–3)** | **38.6%–40.3%** | **85.2%–86.2%** | **99.5%** | **25.9%–29.1%** |

> **Honest engineering takeaway:** Per engine call, the neural policy dramatically outperforms uninformed search—even on unseen operator combinations (85.2%–86.4% vs 3.2% on 3-step held-out tasks at 1,000 calls). In *wall-clock time* on this tiny world, however, brute-force `closest first` solves 100% of held-out tasks in ~8.8s (within 100,000 calls, see [`without-network-100000.txt`](source/bounded-sim/results/without-network-100000.txt)), whereas network inference takes ~26.6–30.4s for ~93% at 1,000 calls. Neural decision policies pay off when each engine/environment step is costly or the branching space is too large to search exhaustively.

## Deterministic Decision Engine (`foundry-exec`)

[`source/foundry-exec/`](source/foundry-exec/) implements M4 rule language 3.4 with zero external crates and `#![forbid(unsafe_code)]`:

- **494 spec cases and 82 requests** pass in both the Python reference and Rust engine.
- **Byte-for-byte parity** verified between Python and Rust across 1,000,000 random requests.
- **Mutation testing:** 539 of 545 automated Rust mutations caught (the remaining 6 cannot change an output).
- Overflow-checked 256-bit arithmetic (`overflow-checks = true` in release profile).

Sample request ([`examples/request.json`](examples/request.json)):

```json
{"language":"3.4",
 "program":["pick","max",[["field","score"]],["<=",["field","cost"],["param","cap"]],null],
 "input":{"params":[["cap","48"]],
          "options":[{"id":"a","fields":[["score","7"],["cost","50"]]},
                     {"id":"b","fields":[["score","5"],["cost","40"]]}]}}
```

Output:

```json
{"language":"3.4","outcome":"Ok","picked":["b"],"excluded":{"a":"test"},"warnings":[]}
```

## Quick Start

Requires Rust stable 1.95+ and Cargo (tested with Rust 1.100.1).

### 1. Run tests across all crates

```bash
cd source/foundry-exec && cargo test
cd ../bounded-sim && cargo test --locked
cd ../axiom-forge-burn && cargo test --locked
cd ../llm-foundry-M4-design && python3 docs/results/m4-design/review7/lang34.py docs/spec/cases.json
```

### 2. Run the deterministic decision engine (`foundry-exec`)

```bash
cd source/foundry-exec
cargo run --release -- decide ../../examples/request.json
cargo run --release -- lines < ../../examples/requests.txt
```

### 3. Run the neural-guided simulation (`bounded-sim`)

```bash
cd source/bounded-sim
# Baselines without a network (~30s for 1000 calls)
cargo run --release -- plain 1000
# Small training smoke run (seed, tasks, epochs)
cargo run --release -- tune 11 5000 2
# Full training + held-out evaluation (~20 min on 1 CPU core)
cargo run --release -- final results.json 1
```

### 4. Validate and train Axiom Forge (`axiom-forge`)

```bash
cd source/axiom-forge-burn
cargo run --release -- validate research/data/number-theory-m1
# Keep --validation-only so sealed test/OOD splits remain untouched
cargo run --release -- train research/data/number-theory-m1 my-model 7 6 64 0.25 --validation-only
cargo run --release -- predict my-model/best-model '["PHI",["GCD",12,18]]'
```

> **Sealed-split note:** Keep `--validation-only` during exploration. Omitting it (or running `evaluate`) scores the sealed test and OOD splits reserved for the M1b experiment ([`docs/burn/EXPERIMENT_M1B.md`](source/axiom-forge-burn/docs/burn/EXPERIMENT_M1B.md)).

### Prebuilt Linux x86_64 binaries (optional)

If you downloaded the local release archive rather than cloning from git, precompiled binaries (`./foundry-exec`, `./bounded-sim`, `./axiom-forge`) and the duplicate `data/number-theory-m1/` folder are intentionally `.gitignore`d so the repository stays clean source code.

## Scientific Honesty & Open Work

This repository preserves negative and inconclusive findings alongside positive POC results:

- **`axiom-forge` M1 negative finding:** The earlier character-Transformer pilot collapsed to predicting constant `1` on held-out compositions and is documented in [`M1_NEGATIVE_FINDINGS.md`](source/axiom-forge-burn/docs/research/M1_NEGATIVE_FINDINGS.md). M1b (recipe 2) and the `--arm shared` operator-sharing encoder are implemented and smoke-tested, but have not yet been run on the sealed splits.
- **`foundry-exec` seed check:** The external `data/decisions/` seed corpus is not included here, so the M4 stage 1 seed check remains open. The spec, Python prototype, and Rust engine share one author.
- **`bounded-sim` scope:** One architecture, one held-out combination split, and one recipe. Wall-clock advantage requires a larger or higher-cost environment.
- Projects in `source/` sit side by side as separate crates and are not yet merged into a single Cargo workspace.

See [`source/README.md`](source/README.md) for detailed bundle notes.

## Repository Layout

```text
.
├── LICENSE                          # MIT License (Copyright 2026 Anmol-M-0)
├── README.md                        # This showcase overview
├── examples/
│   ├── request.json                 # Single M4 language 3.4 decision request
│   └── requests.txt                 # Multi-line batch decision requests
└── source/
    ├── README.md                    # Detailed status notes across subprojects
    ├── bounded-sim/                 # Burn neural policy + exact bounded world + results/
    ├── foundry-exec/                # Zero-dependency exact M4 rule engine (Rust)
    ├── axiom-forge-burn/            # Burn AST learner + exact oracle + number-theory corpus
    └── llm-foundry-M4-design/       # M4 spec, architecture, reviews, and test cases
```

## License

Licensed under the [MIT License](LICENSE).
Copyright (c) 2026 Anmol-M-0 (amaniyar000@gmail.com).
