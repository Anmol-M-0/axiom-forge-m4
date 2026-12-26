"""Programmatic generator for numbers and elementary number theory."""
from __future__ import annotations

import hashlib
import random
from collections import Counter
from itertools import combinations_with_replacement
from typing import Any

from .. import GENERATOR_VERSION
from ..ontology import CONCEPTS, RULES, knowledge_records
from ..oracles import (
    arithmetic, classify_prime_composite, divisibility, expanded_form, hcf, is_prime, lcm,
    parity, place_value, positive_factors, prime_factorization, scheduled_time,
)

SYSTEM_PROMPT = (
    "You are a careful mathematics tutor. Answer the question using exact arithmetic. "
    "State the result clearly and give a short, verifiable explanation. "
    "Do not assume that 1 is prime."
)


def _split_for(group_key: str, scope: str = "standard") -> str:
    digest = hashlib.sha256(group_key.encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:4], "big") % 100
    if bucket < 80:
        return "train" if scope == "standard" else scope
    if bucket < 90:
        return "validation" if scope == "standard" else scope
    return "test" if scope == "standard" else scope


def _fmt_factorization(n: int, factors: list[int]) -> str:
    if not factors:
        return str(n)
    counts = Counter(factors)
    pieces = []
    for p in sorted(counts):
        exp = counts[p]
        pieces.append(str(p) if exp == 1 else f"{p}^{exp}")
    return " × ".join(pieces)


def _fmt_list(values: list[int]) -> str:
    return ", ".join(map(str, values))


def _make_example(
    rows: list[dict], *, family: str, scenario_id: str, split_group: str,
    concept_ids: list[str], prompt_variants: list[str], target: str,
    answer_value: Any, answer_type: str, explanation: str, difficulty: str,
    scenario_type: str = "ideal", oracle_case: dict | None = None,
    forced_split: str | None = None, source_kind: str = "programmatic_oracle",
) -> None:
    # Surface variants belonging to one semantic scenario stay in one split.
    scope = "standard" if forced_split is None else forced_split
    split = forced_split or _split_for(f"standard|{split_group}")
    for vi, prompt in enumerate(prompt_variants):
        ex_id = f"AFN-{len(rows) + 1:08d}"
        rows.append({
            "example_id": ex_id,
            "scenario_id": scenario_id,
            "split_group_id": f"{scope}|{split_group}",
            "domain_id": "numbers",
            "domain_name": "Numbers and elementary number theory",
            "split": split,
            "task_family": family,
            "scenario_type": scenario_type,
            "concept_ids": concept_ids,
            "template_id": f"numbers.{family}.surface_{vi + 1:02d}",
            "difficulty": difficulty,
            "language": "en",
            "input": prompt,
            "target": target,
            "answer_value": answer_value,
            "answer_type": answer_type,
            "explanation": explanation,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": target + ("\n\n" + explanation if explanation else "")},
            ],
            "oracle_case": oracle_case,
            "source_kind": source_kind,
            "generator_version": GENERATOR_VERSION,
        })


def _question_variants(family: str, params: dict, answer: Any) -> list[str]:
    """Deterministic, meaning-preserving surface renderers."""
    if family == "parity":
        n = params["n"]
        return [f"Is {n} even or odd?", f"Classify the parity of {n}."]
    if family == "expanded_form":
        n = params["n"]
        return [f"Write {n} in expanded form using place values.", f"Express {n} as a sum of its non-zero place-value parts."]
    if family == "place_value":
        n, digit, position_name = params["n"], params["digit"], params["position_name"]
        return [f"In {n}, what is the place value of the digit {digit} in the {position_name} place?",
                f"What value does the digit {digit} contribute to the number {n}?"]
    if family == "prime_classification":
        n = params["n"]
        return [
            f"Classify {n}: is it prime, composite, or neither?",
            f"Determine whether {n} is a prime number, a composite number, or neither.",
            f"Which category correctly describes {n}: prime, composite, or neither?",
        ]
    if family == "factor_listing":
        n = params["n"]
        return [f"List all positive factors of {n} in ascending order.",
                f"Which positive integers divide {n} exactly? Give the complete list."]
    if family == "prime_factorization":
        n = params["n"]
        return [f"Write the prime factorization of {n}.",
                f"Express {n} as a product of prime numbers, including repeated factors."]
    if family == "divisibility":
        n, d = params["n"], params["d"]
        return [f"Does {d} divide {n} exactly? Explain your answer.",
                f"Check whether {n} is divisible by {d}; state the remainder."]
    if family == "arithmetic":
        a, b, op = params["a"], params["b"], params["op"]
        symbol = {"add": "+", "subtract": "−", "multiply": "×", "divide_exact": "÷"}[op]
        second_a, second_b = (b, a) if op in {"add", "multiply"} else (a, b)
        return [f"Calculate {a} {symbol} {b}.", f"What is the exact value of {second_a} {symbol} {second_b}?"]
    if family == "hcf":
        a, b = params["a"], params["b"]
        return [f"Find the HCF (GCD) of {a} and {b}.",
                f"Determine the greatest positive integer that divides both {b} and {a}."]
    if family == "lcm":
        a, b = params["a"], params["b"]
        return [f"Find the LCM of {a} and {b}.",
                f"What is the smallest positive number that is a multiple of both {b} and {a}?"]
    if family == "hcf_lcm_identity":
        a, b = params["a"], params["b"]
        return [f"For {a} and {b}, verify that HCF × LCM equals their product.",
                f"Check the identity gcd({b}, {a}) × lcm({b}, {a}) = {b} × {a}."]
    if family == "inverse_arithmetic":
        return [params["question"], f"Find the missing value in this equation: {params['equation']}"]
    if family == "counterexample":
        return [f"Is this statement always true? {params['statement']} Give a reason or a counterexample.",
                f"Evaluate the claim: {params['statement']} Explain whether it holds in every case."]
    if family == "word_hcf":
        return [params["question"], f"Solve this equal-grouping problem: {params['question']}"]
    if family == "word_lcm":
        return [params["question"], f"Solve this repeating-event problem: {params['question']}"]
    if family == "composed_grouping":
        return [params["question"], f"Work through this problem and show both the number of groups and the contents of each group: {params['question']}"]
    if family == "composed_schedule":
        return [params["question"], f"Determine the first later time at which these repeating events coincide: {params['question']}"]
    if family == "coprime_relation":
        a, b = params["a"], params["b"]
        return [f"Are {a} and {b} coprime? Explain why.", f"Determine whether the consecutive integers {a} and {b} have greatest common divisor 1."]
    if family == "concept_definition":
        return [f"What is {params['name']}? Give a precise definition.",
                f"Explain the mathematical meaning of {params['name']}."]
    if family == "rule_understanding":
        label = params["rule_name"].replace("rule.", "").replace(".", " ").replace("_", " ")
        return [f"State the number-theory rule about {label}.", f"Explain this mathematical rule in one or two sentences: {label}."]
    return [str(params)]


def generate_numbers(max_number: int = 60, pair_limit: int = 15, seed: int = 20261225,
                     surface_variants: int = 1, include_ood: bool = True) -> tuple[list[dict], list[dict]]:
    """Generate number-domain knowledge records and training examples.

    Standard examples are deterministically split by underlying numeric group,
    not by individual paraphrase. OOD challenges use explicit held-out
    composition or magnitude regimes.
    """
    if max_number < 12:
        raise ValueError("max_number must be at least 12 to cover the initial concept set")
    if pair_limit < 4:
        raise ValueError("pair_limit must be at least 4")
    if surface_variants < 1 or surface_variants > 3:
        raise ValueError("surface_variants must be between 1 and 3")
    rng = random.Random(seed)
    examples: list[dict] = []

    def add(**kw: Any) -> None:
        family = kw.pop("family")
        params = kw.pop("params")
        variants = _question_variants(family, params, kw.get("answer_value"))
        # Keep a fixed, seeded subset; all paraphrases of a scenario share the split.
        if len(variants) > surface_variants:
            indices = list(range(len(variants)))
            rng.shuffle(indices)
            variants = [variants[i] for i in sorted(indices[:surface_variants])]
        _make_example(examples, family=family, prompt_variants=variants, **kw)

    # Concept definitions: every node is represented in the supervised corpus.
    for cid, name, definition, prerequisites in CONCEPTS:
        add(family="concept_definition", params={"name": name},
            scenario_id=f"definition:{cid}", split_group=f"concept:{cid}",
            concept_ids=[cid] + prerequisites, target=definition,
            answer_value=definition, answer_type="text", explanation="This is the canonical project definition used by the domain ontology.",
            difficulty="foundation", scenario_type="ideal", source_kind="curated_domain_definition")

    # Rules/theorems are explicit atomic knowledge, not left implicit in calculations.
    for rid, rule_text in RULES:
        add(family="rule_understanding", params={"rule_name": rid},
            scenario_id=f"rule:{rid}", split_group=f"rule:{rid}",
            concept_ids=["number.prime", "number.divisibility", "number.gcd", "number.lcm", "number.factor"],
            target=rule_text, answer_value=rule_text, answer_type="text",
            explanation="This is a versioned mathematical rule in the project knowledge base.",
            difficulty="foundation", scenario_type="ideal", source_kind="curated_domain_rule")

    # Decimal representation and parity anchor number meaning before number theory.
    position_names = ["ones", "tens", "hundreds", "thousands", "ten-thousands"]
    for n in range(0, max_number + 1):
        p = parity(n)
        add(family="parity", params={"n": n}, scenario_id=f"parity:{n}", split_group=f"value:{n}",
            concept_ids=["number.even", "number.odd", "number.integer"], target=f"{n} is {p}.",
            answer_value=p, answer_type="classification",
            explanation=(f"{n} ÷ 2 has remainder {n % 2}. A remainder of 0 means even; a remainder of 1 means odd."),
            difficulty="foundation", scenario_type="ideal",
            oracle_case={"oracle": "parity", "inputs": {"n": n}, "expected": p})
        expanded = expanded_form(n)
        add(family="expanded_form", params={"n": n}, scenario_id=f"expanded:{n}", split_group=f"value:{n}",
            concept_ids=["number.number_system", "number.place_value", "number.digit"],
            target=f"{n} = {expanded}.", answer_value=expanded, answer_type="text",
            explanation="Each non-zero digit contributes its digit multiplied by the power of ten for its position.",
            difficulty="foundation", scenario_type="ideal",
            oracle_case={"oracle": "expanded_form", "inputs": {"n": n}, "expected": expanded})
        digits = str(n)
        # Include zero digits too: their place-value contribution is a useful boundary case.
        seen_positions = list(range(len(digits)))
        for pos in seen_positions:
            digit = (n // (10 ** pos)) % 10
            value = place_value(n, pos)
            pname = position_names[pos] if pos < len(position_names) else f"10^{pos}"
            add(family="place_value", params={"n": n, "digit": digit, "position_name": pname},
                scenario_id=f"place-value:{n}:{pos}", split_group=f"value:{n}",
                concept_ids=["number.place_value", "number.digit", "number.number_system"],
                target=f"The place value is {value}.", answer_value=value, answer_type="integer",
                explanation=f"The digit {digit} is in the {pname} position, so it contributes {digit} × 10^{pos} = {value}.",
                difficulty="foundation", scenario_type="ideal",
                oracle_case={"oracle": "place_value", "inputs": {"n": n, "position": pos}, "expected": value})

    # Prime/composite/neither classification includes boundary values 0 and 1.
    for n in range(0, max_number + 1):
        label = classify_prime_composite(n)
        if n < 2:
            why = ("It is neither: prime and composite numbers are positive integers greater than 1. "
                   + ("Zero is divisible by every nonzero integer." if n == 0 else "One has exactly one positive factor: 1."))
        elif label == "prime":
            why = f"Its only positive factors are 1 and {n}, so it has exactly two positive factors."
        else:
            fs = positive_factors(n)
            why = f"Its positive factors are {_fmt_list(fs)}, so it has more than two positive factors."
        add(family="prime_classification", params={"n": n}, scenario_id=f"prime-class:{n}",
            split_group=f"value:{n}", concept_ids=["number.prime", "number.composite", "number.factor", "number.whole"],
            target=f"{n} is {label}.", answer_value=label, answer_type="classification", explanation=why,
            difficulty="foundation" if n < 10 else "standard", scenario_type="ideal",
            oracle_case={"oracle": "classify_prime_composite", "inputs": {"n": n}, "expected": label})

    # Full positive factor sets and prime decompositions.
    for n in range(2, max_number + 1):
        fs = positive_factors(n)
        add(family="factor_listing", params={"n": n}, scenario_id=f"factors:{n}",
            split_group=f"value:{n}", concept_ids=["number.factor", "number.divisibility", "number.multiple"],
            target=f"The positive factors of {n} are {_fmt_list(fs)}.", answer_value=fs, answer_type="integer_list",
            explanation=f"Each listed value divides {n} with remainder zero; no other positive integer does.",
            difficulty="standard", scenario_type="ideal",
            oracle_case={"oracle": "positive_factors", "inputs": {"n": n}, "expected": fs})
        pfs = prime_factorization(n)
        factor_text = _fmt_factorization(n, pfs)
        add(family="prime_factorization", params={"n": n}, scenario_id=f"prime-factors:{n}",
            split_group=f"value:{n}", concept_ids=["number.prime_factorization", "number.prime", "number.factor"],
            target=f"{n} = {factor_text}.", answer_value=pfs, answer_type="integer_list",
            explanation=f"The prime factors multiply back to {n}. Repeated prime factors are retained: {_fmt_list(pfs)}.",
            difficulty="standard", scenario_type="ideal",
            oracle_case={"oracle": "prime_factorization", "inputs": {"n": n}, "expected": pfs})

    # Divisibility, with zero as a dividend but never as a divisor.
    for n in range(0, max_number + 1):
        for d in range(2, min(12, max_number) + 1):
            ok = divisibility(n, d)
            rem = n % d
            explanation = (f"{n} = {d} × {n // d}, so the remainder is 0." if ok
                           else f"{n} = {d} × {n // d} + {rem}, so the remainder is {rem}, not 0.")
            add(family="divisibility", params={"n": n, "d": d},
                scenario_id=f"divisibility:{n}:{d}", split_group=f"pair:{min(n,d)}:{max(n,d)}",
                concept_ids=["number.divisibility", "number.factor", "number.remainder"],
                target=f"{'Yes' if ok else 'No'}. {d} {'does' if ok else 'does not'} divide {n} exactly; the remainder is {rem}.",
                answer_value={"divides": ok, "remainder": rem}, answer_type="boolean_with_remainder",
                explanation=explanation, difficulty="foundation" if n < 20 else "standard", scenario_type="ideal",
                oracle_case={"oracle": "divisibility", "inputs": {"n": n, "d": d}, "expected": ok})

    # Core arithmetic. Subtraction is signed; exact division is generated only when valid.
    for a in range(0, pair_limit + 1):
        for b in range(0, pair_limit + 1):
            for op in ("add", "subtract", "multiply"):
                value = arithmetic(op, a, b)
                symbol = {"add": "+", "subtract": "−", "multiply": "×"}[op]
                family_group = f"pair:{min(a,b)}:{max(a,b)}"
                explanation = f"Apply the {op} operation: {a} {symbol} {b} = {value}."
                add(family="arithmetic", params={"a": a, "b": b, "op": op},
                    scenario_id=f"arith:{op}:{a}:{b}", split_group=family_group,
                    concept_ids=["number.arithmetic", "number.integer"], target=str(value), answer_value=value,
                    answer_type="integer", explanation=explanation, difficulty="foundation" if max(a,b) < 10 else "standard",
                    scenario_type="ideal", oracle_case={"oracle": "arithmetic", "inputs": {"op": op, "a": a, "b": b}, "expected": value})
            if b > 0 and a % b == 0:
                value = a // b
                add(family="arithmetic", params={"a": a, "b": b, "op": "divide_exact"},
                    scenario_id=f"arith:divide:{a}:{b}", split_group=f"pair:{min(a,b)}:{max(a,b)}",
                    concept_ids=["number.arithmetic", "number.divisibility", "number.remainder"],
                    target=str(value), answer_value=value, answer_type="integer",
                    explanation=f"{a} divided by {b} has quotient {value} and remainder 0.",
                    difficulty="standard", scenario_type="ideal",
                    oracle_case={"oracle": "arithmetic", "inputs": {"op": "divide_exact", "a": a, "b": b}, "expected": value})

    # HCF/GCD, LCM and their identity. Symmetric pairs are generated once.
    for a, b in combinations_with_replacement(range(1, pair_limit + 1), 2):
        g, m = hcf(a, b), lcm(a, b)
        pair_group = f"pair:{a}:{b}"
        eg = positive_factors(g)
        add(family="hcf", params={"a": a, "b": b}, scenario_id=f"hcf:{a}:{b}", split_group=pair_group,
            concept_ids=["number.gcd", "number.factor", "number.divisibility"],
            target=f"The HCF (GCD) of {a} and {b} is {g}.", answer_value=g, answer_type="integer",
            explanation=f"The common positive factors are the factors of {g}: {_fmt_list(eg)}. The greatest is {g}.",
            difficulty="standard", scenario_type="ideal",
            oracle_case={"oracle": "hcf", "inputs": {"a": a, "b": b}, "expected": g})
        add(family="lcm", params={"a": a, "b": b}, scenario_id=f"lcm:{a}:{b}", split_group=pair_group,
            concept_ids=["number.lcm", "number.multiple", "number.gcd"],
            target=f"The LCM of {a} and {b} is {m}.", answer_value=m, answer_type="integer",
            explanation=f"The positive multiples of {a} and {b} first meet at {m}. Equivalently, ({a} × {b}) ÷ {g} = {m}.",
            difficulty="standard", scenario_type="ideal",
            oracle_case={"oracle": "lcm", "inputs": {"a": a, "b": b}, "expected": m})
        identity = {"hcf_times_lcm": g * m, "product": a * b}
        add(family="hcf_lcm_identity", params={"a": a, "b": b}, scenario_id=f"identity:{a}:{b}", split_group=pair_group,
            concept_ids=["number.gcd", "number.lcm", "number.arithmetic"],
            target=f"Yes. HCF × LCM = {g} × {m} = {g*m}, and {a} × {b} = {a*b}; both sides are equal.",
            answer_value=identity, answer_type="identity_check",
            explanation="For positive integers a and b, gcd(a,b) × lcm(a,b) = a × b.",
            difficulty="standard", scenario_type="ideal",
            oracle_case={"oracle": "hcf_lcm_identity", "inputs": {"a": a, "b": b}, "expected": identity})

    # Inverse problems connect operations instead of only asking forward calculations.
    for b in range(1, pair_limit + 1):
        for x in range(0, pair_limit + 1):
            total = x + b
            q = x * b
            params = {"equation": f"x + {b} = {total}", "question": f"Find x if x + {b} = {total}.", "a": x, "b": b, "op": "subtract"}
            add(family="inverse_arithmetic", params=params, scenario_id=f"inverse-add:{x}:{b}",
                split_group=f"pair:{min(x,b)}:{max(x,b)}", concept_ids=["number.arithmetic"],
                target=f"x = {x}.", answer_value=x, answer_type="integer",
                explanation=f"Subtract {b} from both sides: x = {total} − {b} = {x}.",
                difficulty="standard", scenario_type="ideal",
                oracle_case={"oracle": "arithmetic", "inputs": {"op": "subtract", "a": total, "b": b}, "expected": x})
            params2 = {"equation": f"x × {b} = {q}", "question": f"Find x if x × {b} = {q}.", "a": q, "b": b, "op": "divide_exact"}
            add(family="inverse_arithmetic", params=params2, scenario_id=f"inverse-mul:{x}:{b}",
                split_group=f"pair:{min(x,b)}:{max(x,b)}", concept_ids=["number.arithmetic", "number.divisibility"],
                target=f"x = {x}.", answer_value=x, answer_type="integer",
                explanation=f"Divide both sides by {b}: x = {q} ÷ {b} = {x}.", difficulty="standard", scenario_type="ideal",
                oracle_case={"oracle": "arithmetic", "inputs": {"op": "divide_exact", "a": q, "b": b}, "expected": x})

    # Statements that expose common overgeneralizations and boundary mistakes.
    claims = [
        ("Every odd positive integer is prime.", False, "9 is odd but composite because 9 = 3 × 3."),
        ("Every prime number is odd.", False, "2 is prime and even, so it is a counterexample."),
        ("1 is a prime number.", False, "1 has only one positive factor, not exactly two."),
        ("Every composite positive integer greater than 1 has a factor other than 1 and itself.", True, "That is the defining property of a composite number."),
        ("If d divides n, then n is a multiple of d.", True, "If n = d × k for an integer k, n is a multiple of d."),
        ("Two consecutive positive integers are coprime.", True, "Any common divisor divides their difference, which is 1; therefore their HCF is 1."),
        ("The HCF of two positive integers can be larger than either integer.", False, "A common divisor cannot exceed either positive integer."),
        ("The LCM of two positive integers is at least as large as each of them.", True, "A common multiple must be a multiple of each input; the least positive one is no smaller than either."),
        ("Zero is prime.", False, "Zero is not greater than 1, so it is neither prime nor composite."),
        ("Two is the only even prime.", True, "Every even integer greater than 2 has 2 and another positive factor, so it is composite."),
    ]
    for i, (statement, truth, why) in enumerate(claims, 1):
        add(family="counterexample", params={"statement": statement}, scenario_id=f"claim:{i}",
            split_group=f"claim:{i}", concept_ids=["number.prime", "number.composite", "number.gcd", "number.lcm"],
            target=f"{'True' if truth else 'False'}. {why}", answer_value=truth, answer_type="boolean",
            explanation=why, difficulty="conceptual", scenario_type="ideal", source_kind="curated_misconception")

    # Empirical/application-style examples where the story maps to an exact operator.
    units = ["minutes", "hours", "days"]
    item_pairs = [("red beads", "blue beads"), ("small bolts", "large bolts"), ("apple boxes", "orange boxes"),
                  ("science worksheets", "math worksheets")]
    for i in range(max(12, pair_limit * 2)):
        a = rng.randint(2, pair_limit + 4)
        b = rng.randint(2, pair_limit + 4)
        if a == b:
            b += 1
        if i % 2 == 0:
            left, right = item_pairs[i % len(item_pairs)]
            g = hcf(a, b)
            q = f"A store has {a} {left} and {b} {right}. It wants to make the greatest possible number of identical packs, using every item and putting the same number of each item in every pack. How many packs can it make?"
            grouping = {"packs": g, "left_per_pack": a//g, "right_per_pack": b//g}
            add(family="word_hcf", params={"question": q}, scenario_id=f"word-hcf:{i}:{a}:{b}",
                split_group=f"pair:{min(a,b)}:{max(a,b)}", concept_ids=["number.gcd", "number.factor"],
                target=f"{g} identical packs. Each pack contains {a//g} {left} and {b//g} {right}.",
                answer_value=grouping, answer_type="structured_integer_record",
                explanation=f"The greatest equal number of packs is gcd({a}, {b}) = {g}. Divide each quantity by {g} to get {a//g} and {b//g} per pack.",
                difficulty="application", scenario_type="empirical",
                oracle_case={"oracle": "equal_grouping", "inputs": {"a": a, "b": b, "group_key": "packs",
                              "left_key": "left_per_pack", "right_key": "right_per_pack"}, "expected": grouping})
        else:
            unit = units[i % len(units)]
            l = lcm(a, b)
            q = f"Two repeating reminders occur every {a} {unit} and every {b} {unit}. They occur together now. After how many {unit} will they next occur together?"
            add(family="word_lcm", params={"question": q}, scenario_id=f"word-lcm:{i}:{a}:{b}",
                split_group=f"pair:{min(a,b)}:{max(a,b)}", concept_ids=["number.lcm", "number.multiple"],
                target=f"They next occur together after {l} {unit}.", answer_value=l, answer_type="integer_with_unit",
                explanation=f"The first common positive multiple of {a} and {b} is lcm({a}, {b}) = {l}.",
                difficulty="application", scenario_type="empirical",
                oracle_case={"oracle": "lcm", "inputs": {"a": a, "b": b}, "expected": l})

    if include_ood:
        # Magnitude shift: familiar operations, deliberately larger operand ranges.
        big_limit = max_number * 5 + 17
        for n in range(max_number + 1, big_limit + 1):
            label = classify_prime_composite(n)
            why = (f"The positive factors of {n} are {_fmt_list(positive_factors(n))}."
                   if label == "composite" else
                   f"No integer from 2 through floor(sqrt({n})) divides it, so it is prime.")
            add(family="prime_classification", params={"n": n}, scenario_id=f"ood-prime-class:{n}",
                split_group=f"magnitude-value:{n}", concept_ids=["number.prime", "number.composite", "number.factor"],
                target=f"{n} is {label}.", answer_value=label, answer_type="classification", explanation=why,
                difficulty="ood_magnitude", scenario_type="ood_magnitude",
                oracle_case={"oracle": "classify_prime_composite", "inputs": {"n": n}, "expected": label},
                forced_split="ood_magnitude")

        for i in range(max(24, pair_limit * 2)):
            a = rng.randint(max_number + 1, big_limit)
            b = rng.randint(max_number + 1, big_limit)
            if a == b:
                b += 1
            g = hcf(a, b)
            m = lcm(a, b)
            if i % 2:
                add(family="hcf", params={"a": a, "b": b}, scenario_id=f"ood-hcf:{a}:{b}",
                    split_group=f"magnitude-pair:{min(a,b)}:{max(a,b)}", concept_ids=["number.gcd", "number.factor"],
                    target=f"The HCF (GCD) of {a} and {b} is {g}.", answer_value=g, answer_type="integer",
                    explanation=f"Euclid's algorithm gives gcd({a}, {b}) = {g}.", difficulty="ood_magnitude",
                    scenario_type="ood_magnitude", oracle_case={"oracle": "hcf", "inputs": {"a": a, "b": b}, "expected": g},
                    forced_split="ood_magnitude")
            else:
                add(family="lcm", params={"a": a, "b": b}, scenario_id=f"ood-lcm:{a}:{b}",
                    split_group=f"magnitude-pair:{min(a,b)}:{max(a,b)}", concept_ids=["number.lcm", "number.multiple", "number.gcd"],
                    target=f"The LCM of {a} and {b} is {m}.", answer_value=m, answer_type="integer",
                    explanation=f"lcm({a}, {b}) = ({a} × {b}) ÷ gcd({a}, {b}) = {m}.", difficulty="ood_magnitude",
                    scenario_type="ood_magnitude", oracle_case={"oracle": "lcm", "inputs": {"a": a, "b": b}, "expected": m},
                    forced_split="ood_magnitude")

        # Compositional shift: a single prompt requires a concept + arithmetic composition.
        for i in range(max(24, pair_limit * 2)):
            a = rng.randint(2, pair_limit * 3 + 4)
            b = rng.randint(2, pair_limit * 3 + 4)
            if a == b:
                b += 1
            g = hcf(a, b)
            left, right = item_pairs[i % len(item_pairs)]
            q = f"A workshop has {a} {left} and {b} {right}. It must make the largest possible number of identical kits with no items left over. How many kits are possible, and how many of each item go in one kit?"
            grouping = {"kits": g, "left_per_kit": a//g, "right_per_kit": b//g}
            add(family="composed_grouping", params={"question": q}, scenario_id=f"ood-composed-group:{i}:{a}:{b}",
                split_group=f"ood-composed-group:{i}", concept_ids=["number.gcd", "number.factor", "number.arithmetic"],
                target=f"It can make {g} kits. Each kit contains {a//g} {left} and {b//g} {right}.",
                answer_value=grouping, answer_type="structured_integer_record",
                explanation=f"First find the greatest number of identical kits: gcd({a}, {b}) = {g}. Then divide each stock count by {g}: {a} ÷ {g} = {a//g} and {b} ÷ {g} = {b//g}.",
                difficulty="ood_compositional", scenario_type="ood_composition",
                oracle_case={"oracle": "equal_grouping", "inputs": {"a": a, "b": b, "group_key": "kits",
                              "left_key": "left_per_kit", "right_key": "right_per_kit"}, "expected": grouping},
                forced_split="ood_composition")

            unit = units[i % len(units)]
            q2 = f"A beacon flashes every {a} {unit}, and a signal sounds every {b} {unit}. Both happen together at 08:00. At what elapsed time will they next happen together, and what clock time is that?"
            m = lcm(a, b)
            schedule = scheduled_time(a, b, unit, "08:00")
            clock = schedule["clock_time"]
            day_offset = schedule["day_offset"]
            day_note = ("the same day" if day_offset == 0 else
                        ("1 day later" if day_offset == 1 else f"{day_offset} days later"))
            add(family="composed_schedule", params={"question": q2}, scenario_id=f"ood-composed-schedule:{i}:{a}:{b}",
                split_group=f"ood-composed-schedule:{i}", concept_ids=["number.lcm", "number.multiple", "number.arithmetic"],
                target=f"The next coincidence is after {m} {unit}, at {clock} ({day_note}).",
                answer_value=schedule, answer_type="structured_time_record",
                explanation=f"The cycles coincide after lcm({a}, {b}) = {m} {unit}. Starting at 08:00, convert that interval to {day_offset} day(s) later at {clock}.",
                difficulty="ood_compositional", scenario_type="ood_composition",
                oracle_case={"oracle": "scheduled_time", "inputs": {"a": a, "b": b, "unit": unit, "start_time": "08:00"},
                             "expected": schedule}, forced_split="ood_composition")

    # Add a small number of multi-concept relationship questions around coprimality.
    for a in range(1, pair_limit):
        b = a + 1
        g = hcf(a, b)
        add(family="coprime_relation", params={"a": a, "b": b}, scenario_id=f"consecutive-coprime:{a}:{b}",
            split_group=f"pair:{a}:{b}", concept_ids=["number.coprime", "number.gcd", "number.arithmetic"],
            target=f"Yes. {a} and {b} are coprime because gcd({a}, {b}) = {g}.", answer_value=True, answer_type="boolean",
            explanation=f"Any common divisor of consecutive integers divides their difference, {b} − {a} = 1. Their greatest common divisor is therefore 1.",
            difficulty="conceptual", scenario_type="ideal",
            oracle_case={"oracle": "hcf", "inputs": {"a": a, "b": b}, "expected": 1})

    # Keep IDs deterministic and generate knowledge records once per run.
    return knowledge_records(), examples
