"""Independent exact oracle for the Number Theory M1 experiment.

This module deliberately uses only the Python standard library and evaluates a
small AST. It is kept separate from the neural model and generator labels so
that the validation path can independently recompute every answer.
"""
from __future__ import annotations

from math import gcd, lcm, isqrt
from typing import Any


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    limit = isqrt(n)
    d = 3
    while d <= limit:
        if n % d == 0:
            return False
        d += 2
    return True


def prime_factorization(n: int) -> list[int]:
    if n < 1:
        raise ValueError("prime factorization is defined here for positive integers")
    out: list[int] = []
    d = 2
    while d * d <= n:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        out.append(n)
    return out


def tau(n: int) -> int:
    if n < 1:
        raise ValueError("tau(n) requires n >= 1")
    counts: dict[int, int] = {}
    for p in prime_factorization(n):
        counts[p] = counts.get(p, 0) + 1
    result = 1
    for exponent in counts.values():
        result *= exponent + 1
    return result


def phi(n: int) -> int:
    if n < 1:
        raise ValueError("phi(n) requires n >= 1")
    result = n
    for p in set(prime_factorization(n)):
        result -= result // p
    return result


def sigma(n: int) -> int:
    if n < 1:
        raise ValueError("sigma(n) requires n >= 1")
    total = 0
    for divisor in range(1, isqrt(n) + 1):
        if n % divisor == 0:
            total += divisor
            other = n // divisor
            if other != divisor:
                total += other
    return total


def omega(n: int) -> int:
    """Number of distinct prime factors."""
    if n < 1:
        raise ValueError("omega(n) requires n >= 1")
    return len(set(prime_factorization(n)))


def big_omega(n: int) -> int:
    """Number of prime factors counted with multiplicity."""
    if n < 1:
        raise ValueError("big_omega(n) requires n >= 1")
    return len(prime_factorization(n))


def evaluate(node: Any) -> int:
    """Evaluate AST nodes of the form int | [OP, ...]."""
    if isinstance(node, bool):
        return int(node)
    if isinstance(node, int):
        return node
    if not isinstance(node, list) or not node or not isinstance(node[0], str):
        raise TypeError(f"invalid AST node: {node!r}")
    op = node[0]
    args = [evaluate(arg) for arg in node[1:]]
    if op == "GCD" and len(args) == 2:
        return gcd(args[0], args[1])
    if op == "LCM" and len(args) == 2:
        return lcm(args[0], args[1])
    if op == "COPRIME" and len(args) == 2:
        return int(gcd(args[0], args[1]) == 1)
    if op == "DIVIDES" and len(args) == 2:
        divisor, value = args
        if divisor == 0:
            raise ZeroDivisionError("zero is not a divisor")
        return int(value % divisor == 0)
    if len(args) == 1:
        n = args[0]
        if op == "ISPRIME": return int(is_prime(n))
        if op == "TAU": return tau(n)
        if op == "PHI": return phi(n)
        if op == "SIGMA": return sigma(n)
        if op == "OMEGA": return omega(n)
        if op == "BIGOMEGA": return big_omega(n)
    raise ValueError(f"unsupported operation/arity: {op}/{len(args)}")


def verify(node: Any, expected: int) -> bool:
    if isinstance(expected, bool) or not isinstance(expected, int):
        return False
    return evaluate(node) == expected
