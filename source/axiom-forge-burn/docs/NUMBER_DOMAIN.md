# Numbers and Elementary Number Theory domain pack

## Scope

The first pack covers positive and non-negative integers, decimal place value, arithmetic, divisibility, factors/multiples, primes/composites, prime factorization, HCF/GCD, LCM, coprimality, and simple applications.

## Explicit conventions

- The project defines natural numbers as 1, 2, 3, ...; zero is not natural in this pack.
- Whole numbers are 0, 1, 2, 3, ...
- Integers include negative values, zero, and positive values. Some generated arithmetic results may be negative.
- Prime and composite classifications apply only to positive integers greater than 1.
- Therefore 0 and 1 are neither prime nor composite; 2 is the only even prime.
- `factor_listing` returns positive factors only.
- HCF/GCD and LCM examples in the initial elementary tasks use positive integer operands. The mathematical oracle also supports `gcd(a,0)=|a|` and `lcm(a,0)=0`, but those edge cases are not yet exported as a full task family.
- Division by zero is undefined; exact-division examples are generated only when the divisor is nonzero and remainder is zero.

## Included semantic ideas

- decimal representation: digits, positional notation, expanded form and place value;
- parity: even/odd as divisibility by two;
- arithmetic and inverse operations;
- factors and multiples as two sides of exact divisibility;
- prime/composite classification, prime factorization and uniqueness;
- common factors and common multiples;
- HCF/GCD, LCM, coprimality and the HCF–LCM product identity;
- simple everyday grouping and repeating-event situations.

## Deliberately deferred

Fractions, rational numbers, decimals as arithmetic operands, percentages, ratios, modular arithmetic, negative divisors, proof-writing, Euclid's algorithm as an explicit multi-step trace task, Diophantine equations, congruences, combinatorics, probability, and advanced number theory. The domain pack should grow by coverage milestones rather than silently expand its scope.
