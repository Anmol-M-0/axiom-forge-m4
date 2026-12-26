"""Small, transparent mathematical oracles used for label generation/verification."""
from __future__ import annotations

from math import gcd


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def classify_prime_composite(n: int) -> str:
    if n < 2:
        return "neither"
    return "prime" if is_prime(n) else "composite"


def positive_factors(n: int) -> list[int]:
    if n <= 0:
        raise ValueError("positive_factors requires n > 0")
    low, high = [], []
    d = 1
    while d * d <= n:
        if n % d == 0:
            low.append(d)
            if d * d != n:
                high.append(n // d)
        d += 1
    return low + list(reversed(high))


def prime_factorization(n: int) -> list[int]:
    if n < 2:
        raise ValueError("prime_factorization requires n >= 2")
    out: list[int] = []
    d = 2
    while d * d <= n:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    if n > 1:
        out.append(n)
    return out


def parity(n: int) -> str:
    return "even" if n % 2 == 0 else "odd"


def expanded_form(n: int) -> str:
    if n == 0:
        return "0"
    parts = []
    for pos, digit in enumerate(reversed(str(n))):
        value = int(digit) * (10 ** pos)
        if value:
            parts.append(str(value))
    return " + ".join(reversed(parts))


def place_value(n: int, position: int) -> int:
    return (n // (10 ** position)) % 10 * (10 ** position)


def divisibility(n: int, d: int) -> bool:
    if d == 0:
        raise ValueError("division by zero is undefined")
    return n % d == 0


def hcf(a: int, b: int) -> int:
    return gcd(abs(a), abs(b))


def lcm(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return abs(a // gcd(a, b) * b)


def arithmetic(op: str, a: int, b: int) -> int:
    if op == "add":
        return a + b
    if op == "subtract":
        return a - b
    if op == "multiply":
        return a * b
    if op == "divide_exact":
        if b == 0 or a % b:
            raise ValueError("divide_exact requires nonzero divisor and zero remainder")
        return a // b
    raise ValueError(f"unknown arithmetic operation: {op}")


def equal_grouping(a: int, b: int, group_key: str, left_key: str, right_key: str) -> dict:
    """Return the greatest equal grouping and the contents of each group."""
    if a <= 0 or b <= 0:
        raise ValueError("equal_grouping requires positive item counts")
    groups = hcf(a, b)
    return {group_key: groups, left_key: a // groups, right_key: b // groups}


def scheduled_time(a: int, b: int, unit: str, start_time: str = "08:00") -> dict:
    """Compute the next coincidence and its 24-hour clock representation."""
    factors = {"minutes": 1, "hours": 60, "days": 24 * 60}
    if unit not in factors:
        raise ValueError(f"unsupported time unit: {unit}")
    try:
        start_hour_text, start_minute_text = start_time.split(":", 1)
        start_hour, start_minute = int(start_hour_text), int(start_minute_text)
    except (ValueError, AttributeError) as exc:
        raise ValueError("start_time must use HH:MM format") from exc
    if not (0 <= start_hour < 24 and 0 <= start_minute < 60):
        raise ValueError("start_time must be a valid 24-hour clock time")
    elapsed = lcm(a, b)
    total_minutes = start_hour * 60 + start_minute + elapsed * factors[unit]
    day_offset, minute_of_day = divmod(total_minutes, 24 * 60)
    hour, minute = divmod(minute_of_day, 60)
    return {
        "elapsed": elapsed,
        "unit": unit,
        "day_offset": day_offset,
        "clock_time": f"{hour:02d}:{minute:02d}",
    }


def verify_case(case: dict) -> bool:
    """Recompute a stored oracle case; raise on unknown/malformed cases."""
    op = case["oracle"]
    args = case["inputs"]
    expected = case["expected"]
    if op == "classify_prime_composite":
        actual = classify_prime_composite(int(args["n"]))
    elif op == "is_prime":
        actual = is_prime(int(args["n"]))
    elif op == "positive_factors":
        actual = positive_factors(int(args["n"]))
    elif op == "prime_factorization":
        actual = prime_factorization(int(args["n"]))
    elif op == "parity":
        actual = parity(int(args["n"]))
    elif op == "expanded_form":
        actual = expanded_form(int(args["n"]))
    elif op == "place_value":
        actual = place_value(int(args["n"]), int(args["position"]))
    elif op == "divisibility":
        actual = divisibility(int(args["n"]), int(args["d"]))
    elif op == "hcf":
        actual = hcf(int(args["a"]), int(args["b"]))
    elif op == "lcm":
        actual = lcm(int(args["a"]), int(args["b"]))
    elif op == "arithmetic":
        actual = arithmetic(str(args["op"]), int(args["a"]), int(args["b"]))
    elif op == "hcf_lcm_identity":
        a, b = int(args["a"]), int(args["b"])
        actual = {"hcf_times_lcm": hcf(a, b) * lcm(a, b), "product": a * b}
    elif op == "equal_grouping":
        actual = equal_grouping(int(args["a"]), int(args["b"]), str(args["group_key"]),
                                str(args["left_key"]), str(args["right_key"]))
    elif op == "scheduled_time":
        actual = scheduled_time(int(args["a"]), int(args["b"]), str(args["unit"]),
                                str(args.get("start_time", "08:00")))
    else:
        raise ValueError(f"unknown oracle: {op}")
    return actual == expected
