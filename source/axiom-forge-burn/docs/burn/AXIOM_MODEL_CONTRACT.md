# Axiom Model input, output and capability contract

## Scope of this implementation

The current Burn M1b model accepts a formal number-theory expression AST. It does not yet accept arbitrary natural language. A separate parser/reader can be added later without changing the mathematical target and verification contracts.

## Input

- JSON AST with unsigned 64-bit integer leaves.
- Supported operator names and arities are enforced by `AstNode::from_json`.
- Canonical rendered expression and root-operator/depth metadata must agree with the AST.
- AST capacity is limited to 15 preorder nodes.
- A leaf supports at most 20 decimal digits.
- Inputs outside the formal contract are rejected before Burn tensors are created.

## Model-visible input separation

The encoder sees only a feature vector constructed from the AST: operator identity, leaf digits, magnitude, depth, child role and active-node mask. It does not see `target`, `target_integer`, oracle output, intermediate-node values, split, or post-hoc metrics.

## Output

The decoder generates one unsigned decimal integer. Inference masks PAD and enforces canonical decimal grammar. The runtime reports generated value, sequence log probability and token entropy. Sequence likelihood must not be described as calibrated answer confidence.

## Verification

The independent Rust oracle recomputes the answer. A result is marked verified only when the generated integer equals the oracle result. In this milestone that check covers the ten implemented operators. No generic proof certificate is emitted.

## Capability status

The capability manifest marks neural capabilities as pending until actual Burn training and held-out evaluation has been executed. A supported operator grammar is not a claim that every operator or composition is learned.
