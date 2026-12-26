"""Versioned semantic scaffold for the numbers and elementary number theory domain."""
from __future__ import annotations

CONCEPTS = [
    ("number.quantity", "Number", "A value used to count, measure, label, or describe quantity.", []),
    ("number.digit", "Digit", "A symbol used to write numbers; in base ten the digits are 0 through 9.", []),
    ("number.number_system", "Base-ten number system", "The decimal positional system, in which each place represents a power of ten.", ["number.digit"]),
    ("number.place_value", "Place value", "The value contributed by a digit depends on its position in a positional numeral.", ["number.digit", "number.number_system"]),
    ("number.integer", "Integer", "A whole-number value with no fractional part; integers include negative numbers, zero, and positive whole numbers.", ["number.quantity"]),
    ("number.natural", "Natural number", "In this project, natural numbers are 1, 2, 3, ...; zero is excluded by convention.", ["number.integer"]),
    ("number.whole", "Whole number", "A non-negative integer: 0, 1, 2, 3, ...", ["number.integer"]),
    ("number.even", "Even number", "An integer divisible by 2 with no remainder.", ["number.integer", "number.divisibility"]),
    ("number.odd", "Odd number", "An integer that is not divisible by 2; it has remainder 1 when divided by 2.", ["number.integer", "number.divisibility"]),
    ("number.factor", "Factor", "A positive integer d is a factor of positive integer n when n divided by d has remainder zero.", ["number.whole", "number.divisibility"]),
    ("number.multiple", "Multiple", "A multiple of n is a value obtained by multiplying n by an integer; positive multiples use positive multipliers.", ["number.factor"]),
    ("number.prime", "Prime number", "A positive integer greater than 1 with exactly two positive factors: 1 and itself.", ["number.factor", "number.whole"]),
    ("number.composite", "Composite number", "A positive integer greater than 1 with more than two positive factors.", ["number.factor", "number.whole"]),
    ("number.prime_factorization", "Prime factorization", "Writing a positive integer greater than 1 as a product of prime numbers.", ["number.prime", "number.factor"]),
    ("number.divisibility", "Divisibility", "For integer n and nonzero integer d, d divides n exactly when n = d × k for some integer k.", ["number.integer", "number.remainder"]),
    ("number.arithmetic", "Arithmetic operations", "Addition, subtraction, multiplication, and division combine or compare numerical quantities.", ["number.quantity"]),
    ("number.gcd", "HCF / GCD", "The greatest common divisor is the greatest positive integer that divides both positive integers exactly.", ["number.factor", "number.divisibility"]),
    ("number.lcm", "LCM", "The least common multiple is the smallest positive integer that is a multiple of both positive integers.", ["number.multiple"]),
    ("number.coprime", "Coprime numbers", "Two positive integers are coprime when their HCF (GCD) is 1.", ["number.gcd"]),
    ("number.remainder", "Remainder", "The remainder is the amount left after dividing by a nonzero divisor using an integer quotient.", ["number.integer", "number.arithmetic"]),
]

RELATIONS = [
    ("number.prime", "subclass_of", "number.whole"),
    ("number.composite", "subclass_of", "number.whole"),
    ("number.prime", "requires", "number.factor"),
    ("number.composite", "requires", "number.factor"),
    ("number.prime_factorization", "decomposes_into", "number.prime"),
    ("number.gcd", "computed_from", "number.factor"),
    ("number.lcm", "computed_from", "number.multiple"),
    ("number.coprime", "defined_by", "number.gcd"),
    ("number.even", "defined_by", "number.divisibility"),
    ("number.odd", "defined_by", "number.divisibility"),
    ("number.divisibility", "uses", "number.remainder"),
    ("number.arithmetic", "includes", "number.remainder"),
]

RULES = [
    ("rule.prime.definition", "For n > 1, n is prime exactly when its only positive factors are 1 and n."),
    ("rule.composite.definition", "For n > 1, n is composite exactly when it has more than two positive factors."),
    ("rule.one_boundary", "1 is neither prime nor composite because it has exactly one positive factor."),
    ("rule.zero_boundary", "0 is neither prime nor composite under the positive-integer definition."),
    ("rule.divisibility", "d divides n exactly when n mod d = 0, for d ≠ 0."),
    ("rule.gcd_euclid", "For positive integers a and b, gcd(a, b) = gcd(b, a mod b), repeated until the remainder is zero."),
    ("rule.lcm_gcd", "For positive integers a and b, gcd(a, b) × lcm(a, b) = a × b."),
    ("rule.coprime", "Positive integers a and b are coprime exactly when gcd(a, b) = 1."),
    ("rule.unique_factorization", "Every integer greater than 1 has a unique prime factorization, apart from the order of its factors."),
    ("rule.factor_multiple", "For positive integers a and b, a is a factor of b exactly when b is a multiple of a."),
]

EDGE_CASES = [
    {"id": "edge.zero", "statement": "Zero is divisible by every nonzero integer, but division by zero is undefined.", "concept_ids": ["number.divisibility", "number.remainder"]},
    {"id": "edge.one", "statement": "One is neither prime nor composite; it has exactly one positive factor.", "concept_ids": ["number.prime", "number.composite", "number.factor"]},
    {"id": "edge.two", "statement": "Two is the only even prime number.", "concept_ids": ["number.prime", "number.even"]},
    {"id": "edge.square", "statement": "A perfect square has an odd number of positive factors.", "concept_ids": ["number.factor", "number.arithmetic"]},
    {"id": "edge.coprime", "statement": "Two consecutive positive integers are always coprime.", "concept_ids": ["number.coprime", "number.gcd"]},
]


def knowledge_records() -> list[dict]:
    out = []
    for cid, name, definition, prerequisites in CONCEPTS:
        out.append({"record_id": cid, "record_type": "concept", "domain_id": "numbers", "name": name,
                    "definition": definition, "prerequisites": prerequisites, "generator_version": "0.1.0"})
    for i, (source, relation, target) in enumerate(RELATIONS, 1):
        out.append({"record_id": f"rel.{i:03d}", "record_type": "relation", "domain_id": "numbers",
                    "subject": source, "predicate": relation, "object": target, "generator_version": "0.1.0"})
    for rid, text in RULES:
        out.append({"record_id": rid, "record_type": "rule", "domain_id": "numbers", "text": text,
                    "generator_version": "0.1.0"})
    for edge in EDGE_CASES:
        out.append({"record_id": edge["id"], "record_type": "boundary_fact", "domain_id": "numbers",
                    "text": edge["statement"], "concept_ids": edge["concept_ids"], "generator_version": "0.1.0"})
    return out
