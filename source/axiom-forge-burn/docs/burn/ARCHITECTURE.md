# Axiom Forge Burn architecture — v0.3.0

## Research premise

Axiom Forge constructs a coherent number-theoretic world and positive, valid mathematical experiences. The Axiom Model is trained to predict exact mathematical results and intermediate values. The mathematical oracle, type/AST validation and output verification remain deterministic and independent of the neural network.

The preserved M1 result is negative: the earlier character model collapsed to answer `1` on held-out compositions across three seeds. M1b does not change the hypothesis to fit that result. It tests whether explicit tree structure and intermediate supervision produce more useful learning.

## Burn selection

- Burn `0.22.1` is pinned in `Cargo.toml`.
- `Flex` is the pure-Rust CPU backend and provides a low-dependency first research target.
- `optim` enables Burn optimizers and automatic differentiation; `flex` selects the execution backend; `store` enables `ModuleRecord` checkpoint persistence.
- Burn 0.22.1 declares Rust 1.95 as its minimum supported compiler version.
- Model modules are backend-agnostic and use Burn runtime `Device` dispatch.
- The first controlled M1b training recipe uses Adam and a custom loop because the objective combines autoregressive answer loss with a masked intermediate-node loss. Since recipe 2 that loss also covers the empty positions before a value.

## Model architecture

This is intentionally a small, inspectable baseline, not a claim that the final expert architecture should be an MLP.

### Model-visible input

The source is the canonical `program_ast`. The feature builder does not call the oracle or read `target`, `target_integer`, generated traces, explanations or target-derived fields.

AST nodes are flattened in deterministic preorder into 15 slots. Each slot contains operator one-hot flags or a leaf flag, 20 decimal positions with 10-way one-hot digits, log magnitude, depth, child-role flags and an active-slot indicator. Feature width is 3,255 floats.

The explicit positions, depth and child-role flags preserve enough tree information for a controlled AST baseline. The representation is fixed-capacity and is not claimed to be the final or most expressive structure encoder.

### Shared encoder

`3255 -> 256 -> 256`, using linear layers and ReLU. The result is a 256-dimensional AST embedding.

### Autoregressive answer decoder

The decoder receives the AST embedding and a one-hot prefix containing BOS and earlier answer tokens. A shared feed-forward next-token network emits logits over decimal digits, EOS and PAD. It factorizes:

\[
P(y\mid x)=\prod_{t=1}^{T}P(y_t\mid x,y_{<t}).
\]

Training uses teacher forcing and masked cross-entropy. Inference uses greedy autoregressive decoding with a deterministic unsigned-integer grammar mask: no PAD output, no leading zero except the value zero, and EOS after the maximum supported digit count. Grammar constraints are part of decoding, not evidence that the network has learned mathematical correctness.

The generated sequence log likelihood is a conditional sequence likelihood under this constrained decoder. It is not calibrated probability that the final answer is correct.

### Intermediate-node head

A second head predicts exact decimal values for non-root operation nodes in the AST. Leaf values are already visible in the input. Root output is handled by the answer decoder. Intermediate node values are supervision only and are not appended to input features.

## Loss and experiment arms

\[
L=L_{answer}+\lambda_{trace}L_{trace}
\]

- `L_answer`: autoregressive token cross-entropy over digits and EOS. PAD targets are ignored.
- `L_trace`: token cross-entropy over exact intermediate operation-node values; PAD target positions are ignored.
- B0: `lambda_trace = 0.0`.
- B1: `lambda_trace = 0.25`.

Both arms share architecture, data, seeds, optimizer and training budget. Only intermediate supervision weight changes. The fixed validation split selects the checkpoint using the arm's composite validation loss.

## Positive-only training

Every row admitted to neural training must be a well-formed, mathematically valid AST with an independently recomputed exact target. Malformed/ambiguous/adversarial prompts are not negative gradient-training examples in M1b. A valid predicate can have output 0; positive-only means valid experiences, not exclusively positive integer labels.

## Deterministic boundary

The independent Rust oracle validates labels before the training loader. The oracle result and intermediate labels are not in the encoder feature vector. At inference, the model generates first; only then does the CLI run the oracle separately and report agreement. This comparison is a deterministic verification hook, not a proof certificate for arbitrary future operators.

## Evaluation controls

The evaluator reports exact match, valid-output rate, absolute error on valid outputs, prediction diversity, top prediction share, target distribution, constant-one and training-majority baselines, per-root-operator, AST-depth, template-skeleton and target-value metrics, intermediate-node accuracy, teacher-forced token NLL/Brier/ECE and per-example predictions.

The balanced composition file is a post-hoc diagnostic, not a replacement for a preregistered confirmatory challenge. All test/OOD sets stay out of checkpoint selection.

## Limits

- Formal AST inputs only; no natural-language reader or clarification dialogue.
- Fixed 15-node, 20-digit, unsigned-u64 input/output envelope.
- MLP encoder, not yet Transformer, graph attention or recursive message passing.
- Greedy integer decoding only; no sampling/beam-search ablation.
- Intermediate values are auxiliary supervision; no proof-term decoder.
- No answer-level probability calibration yet.
- Rust compilation and Burn training must be verified on a machine with Cargo. This archive was assembled without a Rust toolchain; no compile or model-training result is claimed.
