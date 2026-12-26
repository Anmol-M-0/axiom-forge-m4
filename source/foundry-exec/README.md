# foundry-exec

Stage 1 of M4: the exact engine for the [M4 rule language 3.4](../llm-foundry-M4-design/docs/M4-LANGUAGE.md). It takes a rule and
the facts, checks both, carries the rule out and says which option it picks, or why it stops. No model and no guessing. No
dependencies and no unsafe code.

**Not finished:** the seed decisions (`data/decisions/`) have not been run, because they were not supplied. It is also not
yet a crate of the foundry workspace.

```bash
cargo build --release
```

```bash
./target/release/foundry-exec decide request.json
```

A request:

```json
{"language":"3.4",
 "program":["pick","max",[["field","score"]],["<=",["field","cost"],["param","cap"]],null],
 "input":{"params":[["cap","48"]],
          "options":[{"id":"a","fields":[["score","7"],["cost","50"]]},
                     {"id":"b","fields":[["score","5"],["cost","40"]]}]}}
```

The result:

```json
{"language":"3.4","outcome":"Ok","picked":["b"],"excluded":{"a":"test"},"warnings":[]}
```

`lines` reads one request per line and writes one result per line. From Rust: `foundry_exec::decide(&bytes)`.

## Tests

```bash
cargo test
```

| test | what it checks |
|---|---|
| `tests/spec.rs` | all 494 cases and 82 requests of the language. `tests/spec/` holds copies; the test fails if they differ from the originals |
| `tests/limits.rs` | every size limit, at it and one past it, and the time of the largest requests |
| `tests/command.rs` | what the command prints and its exit codes |
| `src/num.rs` | 256-bit arithmetic at its edges |

Also run, and recorded in [`review7/`](../llm-foundry-M4-design/docs/results/m4-design/review7/README.md): random requests compared
byte for byte with the Python prototype, and automatic breaks of this code (`cargo mutants`).

The cases, the prototype and this engine have one author. A rule that was misunderstood is wrong in all of them.
