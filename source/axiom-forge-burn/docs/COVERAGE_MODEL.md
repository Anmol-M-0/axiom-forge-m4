# Coverage model

A domain is represented as a graph of concepts and relationships plus a matrix of learning tasks. Counting examples alone is not a coverage metric.

## Coverage dimensions

| Dimension | Questions it answers | Numbers v0.1 examples |
|---|---|---|
| Concept | Which entities/ideas must be understood? | integer, digit, place value, factor, prime, composite, HCF, LCM |
| Relation | How do concepts depend on or define each other? | prime factorization → prime factors; coprime ↔ GCD = 1 |
| Operation | Which transformations must be executed? | arithmetic, factorization, divisibility, GCD, LCM |
| Task form | How can understanding be queried? | define, classify, calculate, verify, derive, explain, apply |
| Boundary | Where do naïve rules fail? | 0, 1, 2, repeated factors, perfect squares, exact/non-exact division |
| Composition | Which concepts must be used together? | HCF then equal-group counts; LCM then elapsed-time interpretation |
| Presentation | How is the same semantics worded? | alternate question surfaces and everyday contexts |
| Distribution | Which factors are withheld from training? | larger magnitudes and held-out multi-step scenarios |

## Coverage is multi-dimensional

For a concept `prime number`, for example, the generator should include:

- a definition and links to positive factors;
- classification examples (2, odd primes, even primes, composites);
- the 1 and 0 boundary cases;
- prime factorization and the uniqueness rule;
- composite values with repeated and distinct prime factors;
- direct, explanatory, and counterexample questions;
- unseen values in the evaluation splits.

The system should not count 100 phrasings of "Is 7 prime?" as 100 units of conceptual coverage.

## Current coverage gate

The v0.1 validator requires every registered task family to be present, all ontology concept IDs to be valid, a recomputable oracle label wherever an oracle payload is supplied, and the special boundary cases for 0, 1, and 2. Coverage reports are stored with each generated dataset.

## Next coverage increment

Add factor grids and explicit factor-level sampling plans: parity class, prime/composite class, number of distinct prime factors, multiplicity pattern, perfect-square status, coprimality, divisibility-rule class, operand magnitude, result magnitude, and composition depth. These factors will support deliberate under-sampling/over-sampling and more interpretable OOD splits.
