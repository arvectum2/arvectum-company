"""Synthetic exact decimal boundary checks."""
import unittest
from tools.company_decimal_amount import money, fmt

class DecimalAmountTests(unittest.TestCase):
    def test_valid_minor_units(self):
        for value, expected in [('0', 0), ('0.00', 0), ('1.2', 120),
                                ('123.45', 12345), ('99999999999999.99', 9999999999999999)]:
            with self.subTest(value=value):
                self.assertEqual(money(value), expected)

    def test_invalid_minor_units(self):
        for value in ('01.00', '1.001', '1e3', '100000000000000.00',
                      'NaN', '', '+2.00', ' 1.00', 1.23, None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    money(value)

    def test_signed_and_unsigned(self):
        self.assertEqual(money('-123.45', signed=True), -12345)
        with self.assertRaises(ValueError):
            money('-123.45')
        self.assertEqual(money('-0.00', signed=True), 0)

    def test_format_roundtrip(self):
        for minor in (0, 1, 99, 100, -1, -100, 9999999999999999):
            with self.subTest(minor=minor):
                self.assertEqual(money(fmt(minor), signed=True), minor)
