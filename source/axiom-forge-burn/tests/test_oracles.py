import unittest

from axiom_forge.oracles import (
    arithmetic, classify_prime_composite, divisibility, expanded_form, hcf,
    is_prime, lcm, parity, place_value, positive_factors, prime_factorization,
    equal_grouping, scheduled_time, verify_case,
)


class OracleTests(unittest.TestCase):
    def test_prime_boundaries(self):
        self.assertEqual(classify_prime_composite(0), "neither")
        self.assertEqual(classify_prime_composite(1), "neither")
        self.assertEqual(classify_prime_composite(2), "prime")
        self.assertEqual(classify_prime_composite(9), "composite")
        self.assertTrue(is_prime(97))
        self.assertFalse(is_prime(91))

    def test_factorization_and_factors(self):
        self.assertEqual(positive_factors(36), [1, 2, 3, 4, 6, 9, 12, 18, 36])
        self.assertEqual(prime_factorization(360), [2, 2, 2, 3, 3, 5])
        self.assertEqual(__import__("math").prod(prime_factorization(360)), 360)

    def test_gcd_lcm(self):
        self.assertEqual(hcf(84, 126), 42)
        self.assertEqual(lcm(12, 18), 36)
        self.assertEqual(hcf(17, 19), 1)
        self.assertEqual(hcf(0, 9), 9)
        self.assertEqual(lcm(0, 9), 0)

    def test_arithmetic_and_representation(self):
        self.assertEqual(arithmetic("subtract", 3, 9), -6)
        self.assertEqual(arithmetic("divide_exact", 0, 7), 0)
        self.assertEqual(parity(0), "even")
        self.assertEqual(expanded_form(4052), "4000 + 50 + 2")
        self.assertEqual(place_value(4052, 2), 0)
        self.assertEqual(place_value(4052, 1), 50)

    def test_divisibility(self):
        self.assertTrue(divisibility(0, 9))
        self.assertTrue(divisibility(81, 9))
        self.assertFalse(divisibility(82, 9))

    def test_full_grouping_oracle(self):
        expected = {"kits": 6, "left_per_kit": 4, "right_per_kit": 7}
        self.assertEqual(equal_grouping(24, 42, "kits", "left_per_kit", "right_per_kit"), expected)
        self.assertTrue(verify_case({"oracle": "equal_grouping", "inputs": {
            "a": 24, "b": 42, "group_key": "kits", "left_key": "left_per_kit",
            "right_key": "right_per_kit"}, "expected": expected}))

    def test_schedule_oracle_crosses_midnight_and_days(self):
        self.assertEqual(scheduled_time(5, 7, "minutes", "23:55"), {
            "elapsed": 35, "unit": "minutes", "day_offset": 1, "clock_time": "00:30"})
        self.assertEqual(scheduled_time(3, 4, "hours", "08:00"), {
            "elapsed": 12, "unit": "hours", "day_offset": 0, "clock_time": "20:00"})
        self.assertEqual(scheduled_time(2, 3, "days", "08:00"), {
            "elapsed": 6, "unit": "days", "day_offset": 6, "clock_time": "08:00"})


if __name__ == "__main__":
    unittest.main()
