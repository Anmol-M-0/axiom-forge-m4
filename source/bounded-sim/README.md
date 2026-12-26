# bounded-sim

A prototype of the bounded simulation: a small world with fixed limits and exact rules. A network chooses each step; the exact
engine carries it out and checks it. The network never computes a result. The engine here is a small one for whole numbers; `foundry-exec` runs decision rules and is not used.

**The question:** does a trained network choose better steps than random choice or a simple search, also for combinations of operators that
it was never shown?

## The world

- **Table:** three numbers from 2 to 99. **Goal:** one number.
- **Step:** apply one of eight operators (add, subtract, multiply, GCD, LCM, phi, tau, sigma) to numbers on the table. The result joins the table.
- **Limits:** three steps; every number from 1 to 9,999; the result must be new. The engine refuses anything else.
- **Done** when the goal is on the table. Every task needs at least two steps and has a known solution.

**Held-out combinations.** "Operator B works on a result of operator A" has 64 combinations; 16 are held out. Training never uses one. Every
held-out task has been checked to be impossible within the limits without one. Each operator still appears in training on both sides.

## Compared

All ways see only the numbers, and are counted by **calls to the engine**, refused ones included.

| way | how it chooses |
|---|---|
| random attempts | random steps, starting over when they run out |
| shortest first | all ways of one step, then two, then three |
| closest first | goes on from the number closest in size to the goal |
| network first | goes on with the steps that the network finds most likely |

The network (about 179,000 weights) learned from the solutions of 60,000 practised tasks. The recipe was fixed after small runs on
practised tasks (seed 11), before anything was scored on the held-out ones.

## Results, 2026-12-25

1,000 tasks each, half of them with two steps and half with three. The share solved within a number of engine calls:

**Held-out combinations**

| way | 10 calls | 100 calls | 1,000 calls |
|---|---|---|---|
| random attempts | 0.2% | 2.3% | 16.5% |
| shortest first | 0.0% | 2.4% | 29.5% |
| closest first | 0.3% | 4.5% | 25.4% |
| **network first**, three seeds | 12.0% to 14.2% | 53.1% to 57.2% | 92.6% to 93.2% |

**Practised combinations, new numbers**

| way | 10 calls | 100 calls | 1,000 calls |
|---|---|---|---|
| random attempts | 1.1% | 6.3% | 31.9% |
| shortest first | 0.0% | 6.0% | 42.0% |
| closest first | 1.2% | 14.2% | 40.9% |
| **network first**, three seeds | 38.6% to 40.3% | 85.2% to 86.2% | 99.5% to 99.5% |

- **For each call to the engine, the network chooses far better**, also on combinations it never saw. On held-out tasks of three steps it solves
  85% to 86% within 1,000 calls; the best other way solves 3.2%.
- **It loses something on held-out combinations:** without going back, it solves 7.5% to 7.8% of them, against 25.9% to 29.1% of practised ones. Random choice
  solves 0.0% and 0.2%.
- **In time, simple search wins here.** The engine is so fast that a search may simply try everything: with up to 100,000 calls, "closest first"
  solves **all** 1,000 held-out tasks in about 9 seconds. The network needs about 27 seconds for its 93% (measured with other work running). A
  learned choice pays only where a step is expensive or the world too large to search. This world is neither.

So the idea works in the sense that was asked, but this is no evidence yet that it is useful. A larger world, or one with costly steps, would
be the next test.

**Limits.** One network, one split of the combinations, one recipe. The tasks for scoring are the same for all three seeds. "Held out" means that
training never shows the combination being used; the network does see each operator with other partners. Its knowledge is of this world only.
fslabsallocator keeps evolving alongside the project: a run here has a known maximum size, so it can serve as a workload for D15, but
nothing has been measured.

Full numbers: `results/seed-*.json`, `results/without-network-100000.txt`.

## Commands

```bash
cargo test
```

```bash
cargo run --release -- final results/seed-1.json 1
```

One training seed takes about 20 minutes on one core. `plain 100000` instead of `final …` runs the searches without a network. `src/world.rs` holds the rules and the engine, `src/tasks.rs` the tasks and the split,
`src/net.rs` the network, `src/search.rs` the ways of choosing.
