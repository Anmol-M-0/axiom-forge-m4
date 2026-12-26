# Seventh review: checks for version 3.4

Findings are in [`M4-REVIEW-7.md`](../../../M4-REVIEW-7.md), which the owner supplied. Python 3 only, except the last two rows,
which need the engine `foundry-exec` built. `schemas.py` also needs the package `jsonschema`. No training.

| script | checks | output |
|---|---|---|
| `lang34.py` | the version 3.4 language on [`cases.json`](../../../spec/cases.json) | `lang34.txt` |
| `limits.py` | the requests in [`requests.json`](../../../spec/requests.json), and every size limit, at it and one past it | `limits.txt` |
| `random34.py` | 200,000 random programs: no crash, how often each step is used, routes against a second method | `random34.txt` |
| `mutate.py` | 820 automatic breaks and the 65 in `breaks.py`: who notices each? About two minutes on 4 cores | `mutate.txt` |
| `schemas.py` | do the schemas accept what the engine accepts? | `schemas.txt` |
| `typo.py` | one link typed to another listed node: does the winner change, and is there a warning? | `typo.txt` |
| `gates.py` | can the stage 3 gates be passed, with how many people or wordings? Same as in review 6 | `gates.txt` |
| `seed_check.py` | does `seed34.py` fail when it should? Uses `made_up_rows.py` | `seed-check.txt` |
| `seed34.py` | the language on the seed decisions. **Not run on the seed: the data was not here** | none |
| `compare.sh` | the Rust engine against `lang34.py` on random requests, byte for byte | `compare.txt` |
| `cargo mutants` in `foundry-exec/` | automatic breaks of the Rust: do its tests notice? | `rust-mutants.txt` |

From this folder:

```bash
python3 lang34.py ../../../spec/cases.json
```

```bash
python3 limits.py ../../../spec lang34.py
```

```bash
python3 random34.py lang34.py 50000 0
```

```bash
python3 mutate.py lang34.py ../../../spec/cases.json
```

```bash
python3 schemas.py ../../../spec lang34.py
```

```bash
python3 seed_check.py
```

```bash
./compare.sh /path/to/foundry-exec 1000000
```

With the project's data (fill in the path):

```bash
python3 seed34.py /path/to/data/decisions/train.tsv --expect train
```

It must end with `ACCEPTANCE CHECK 2 PASSES`. The rules for that are the same as in [review 6](../review6/README.md).

`random34.txt` holds four runs of 50,000 (seeds 0, 50000, 100000 and 150000).

**Mistakes on the way:** a case whose exact text was wrong made the first break run report that all 821 breaks were noticed; `mutate.py` now
refuses to start unless the unbroken prototype passes. The first schema took 10 GB of memory to check one request; it is now split by step name.
The random comparison did not find that numbers such as `0e-5` and `1234,567` had no test; breaking the Rust did.

**Limits:** the prototype, cases, breaks and Rust have one author. A rule that was misunderstood is wrong in all four.
