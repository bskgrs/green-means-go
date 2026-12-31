import itertools
import json
from fractions import Fraction
import unittest

from green_means_go.task9_experiment.decimal_numeric import (
    IntegrityStop, NumberToken, SAFE_INTEGER, audit_rational_to_record, binary_audit,
    canonical_decimal, parse_json_token, rational_to_record, read_token_json,
    subtract_exact, type1_ranks, type1_values)


class DecimalNumericTests(unittest.TestCase):
    def test_exact_subtraction(self):
        self.assertEqual(subtract_exact("50.001", "50.000"), Fraction(1, 1000))

    def test_large_precision(self):
        self.assertEqual(canonical_decimal(subtract_exact("100000000000000000000000000000000000.001", "100000000000000000000000000000000000")), "0.001")

    def test_exponent_and_lexical_forms(self):
        self.assertEqual(parse_json_token("1e-3"), parse_json_token("0.0010"))
        self.assertEqual(canonical_decimal(parse_json_token("-0.00")), "0")

    def test_invalid_grammar(self):
        for token in ("NaN", "Infinity", "+1", "01", "1.", ".1", " 1", "1\n", "1e", "--1"):
            with self.subTest(token=token), self.assertRaises(IntegrityStop):
                parse_json_token(token)

    def test_no_float_inputs(self):
        with self.assertRaises(IntegrityStop):
            parse_json_token(0.1)

    def test_nonterminating_decimal_rejected(self):
        with self.assertRaises(IntegrityStop):
            canonical_decimal(Fraction(1, 3))

    def test_rank_boundaries(self):
        for m, expected in ((0, None), (1, (1, 1, 1)), (9, (1, 5, 9)), (10, (1, 5, 9)), (11, (2, 6, 10))):
            self.assertEqual(type1_ranks(m), expected)

    def test_invalid_count(self):
        for m in (-1, True, 1.0):
            with self.assertRaises(IntegrityStop):
                type1_ranks(m)

    def test_multiplicity(self):
        values = [Fraction(0)] * 5 + [Fraction(1)] * 6
        self.assertEqual(type1_values(values), (Fraction(0), Fraction(1), Fraction(1)))

    def test_permutation_property(self):
        for values in itertools.product(range(3), repeat=4):
            exact = list(map(Fraction, values))
            self.assertEqual(type1_values(exact), type1_values(list(reversed(exact))))

    def test_translation_and_scale(self):
        for m in range(1, 40):
            values = [Fraction(i, 1000) for i in range(m)]
            selected = type1_values(values)
            self.assertEqual(type1_values([v + 2 for v in values]), tuple(v + 2 for v in selected))
            self.assertEqual(type1_values([v * 3 for v in values]), tuple(v * 3 for v in selected))

    def test_order_monotonicity(self):
        for m in range(1, 40):
            a = [Fraction(i) for i in range(m)]
            b = [v + Fraction(i % 2) for i, v in enumerate(a)]
            self.assertTrue(all(x <= y for x, y in zip(type1_values(a), type1_values(b))))

    def test_safe_integer_boundaries(self):
        self.assertEqual(rational_to_record(Fraction(SAFE_INTEGER)), {"numerator": SAFE_INTEGER, "denominator": 1})
        self.assertEqual(rational_to_record(Fraction(-SAFE_INTEGER)), {"numerator": -SAFE_INTEGER, "denominator": 1})
        self.assertEqual(rational_to_record(Fraction(1, SAFE_INTEGER))["denominator"], SAFE_INTEGER)

    def test_normalize_before_bounds(self):
        self.assertEqual(rational_to_record(Fraction(18014398509481982, 2))["numerator"], SAFE_INTEGER)
        self.assertEqual(rational_to_record(Fraction(0, 10)), {"numerator": 0, "denominator": 1})

    def test_overflow_rejection(self):
        for value in (Fraction(SAFE_INTEGER + 1), Fraction(-SAFE_INTEGER - 1), Fraction(1, SAFE_INTEGER + 1)):
            with self.assertRaises(IntegrityStop):
                rational_to_record(value)
        with self.assertRaises(IntegrityStop):
            type1_ranks(SAFE_INTEGER + 1)

    def test_big_audit_counterexample(self):
        self.assertEqual(binary_audit("0.0009999999999976694", Fraction(1, 1000)),
                         {"numerator": "-41", "denominator": "17592186044416000"})

    def test_big_audit_sign_and_zero(self):
        self.assertEqual(audit_rational_to_record(Fraction(0, -5)), {"numerator": "0", "denominator": "1"})
        self.assertEqual(audit_rational_to_record(Fraction(2, -4)), {"numerator": "-1", "denominator": "2"})

    def test_token_preservation(self):
        row = read_token_json('{"LapTime":50.0010,"n":1,"text":"1"}')
        self.assertIsInstance(row["LapTime"], NumberToken)
        self.assertEqual(row["LapTime"], "50.0010")
        self.assertNotIsInstance(row["text"], NumberToken)

    def test_duplicate_json_rejected(self):
        with self.assertRaises(IntegrityStop):
            read_token_json('{"a":1,"a":2}')

    def test_nonfinite_json_rejected(self):
        for text in ('{"a":NaN}', '{"a":Infinity}'):
            with self.assertRaises(IntegrityStop):
                read_token_json(text)

    def test_integer_wire_tokens(self):
        text = json.dumps(rational_to_record(Fraction(1, 10)))
        self.assertIn('"numerator": 1', text)
        self.assertNotIn('"numerator": "', text)
