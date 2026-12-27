import unittest
from unittest.mock import patch

from tools import company_bank_reconciliation as bank

from tools.company_bank_reconciliation import (
    MAX_AMOUNTS, reconcile_statement_totals,
)


class BankArithmeticTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(
            opening_rub="100.00", gross_credits_rub="25.30",
            gross_debits_rub="10.20", closing_rub="115.10",
            credit_amounts_rub=["10.30", "15.00"],
            debit_amounts_rub=["10.20"],
        )

    def check(self, **overrides):
        return reconcile_statement_totals(**(self.args | overrides))

    def test_exact_supplied_arithmetic_and_no_authority(self):
        self.assertEqual(self.check(), {
            "schema": "arvectum.company.bank-arithmetic-review/1",
            "currency": "RUB", "arithmetic": "reconciled",
            "arithmetic_scope": "supplied_amounts_only",
            "opening_rub": "100.00", "closing_rub": "115.10",
            "gross_credits_rub": "25.30", "gross_debits_rub": "10.20",
            "credit_amount_count": 2, "debit_amount_count": 1,
            "source_authenticity": "not_assessed", "coverage": "not_assessed",
            "available_cash": None, "actual_customer_receipts": None,
            "profit": None, "company_liquidity": "unknown",
            "decision_readiness": "blocked_by_missing_financial_evidence",
            "canonical_authority": False, "payment_authority": False,
        })

    def test_balance_equation_independent_of_amount_lists(self):
        with self.assertRaisesRegex(ValueError, "balance equation mismatch"):
            self.check(closing_rub="115.11")

    def test_supplied_credit_and_debit_totals_both_required(self):
        for changes in (dict(credit_amounts_rub=["25.31"]),
                        dict(debit_amounts_rub=["10.21"]),
                        dict(credit_amounts_rub=[]),
                        dict(debit_amounts_rub=[])):
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, "document totals mismatch"):
                    self.check(**changes)

    def test_explicit_zero_is_not_unknown_cash(self):
        result = self.check(
            opening_rub="0", gross_credits_rub="0", gross_debits_rub="0",
            closing_rub="-0.00", credit_amounts_rub=[], debit_amounts_rub=[],
        )
        self.assertEqual(result["opening_rub"], "0.00")
        self.assertEqual(result["closing_rub"], "0.00")
        self.assertIsNone(result["available_cash"])
        self.assertEqual(result["coverage"], "not_assessed")
        with self.assertRaises(ValueError):
            self.check(opening_rub=None)

    def test_signed_opening_and_closing_and_exact_pennies(self):
        result = self.check(
            opening_rub="-0.2", gross_credits_rub="0.03",
            gross_debits_rub="0.01", closing_rub="-0.18",
            credit_amounts_rub=["0.01", "0.02"], debit_amounts_rub=["0.01"],
        )
        self.assertEqual(result["opening_rub"], "-0.20")
        self.assertEqual(result["closing_rub"], "-0.18")

    def test_no_loss_at_maximum_input_width(self):
        result = self.check(
            opening_rub="99999999999999.98", gross_credits_rub="0.01",
            gross_debits_rub="0", closing_rub="99999999999999.99",
            credit_amounts_rub=["0.01"], debit_amounts_rub=[],
        )
        self.assertEqual(result["closing_rub"], "99999999999999.99")
        with self.assertRaises(ValueError):
            self.check(opening_rub="100000000000000.00")

    def test_unknown_wrong_types_and_invalid_monetary_strings_rejected(self):
        for invalid in (None, 1, True, 1.0, [], {}, "1e2", "01.00",
                        " 1.00", "1,00", "1.001", "", "١.٠٠"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.check(opening_rub=invalid)
                with self.assertRaises(ValueError):
                    self.check(credit_amounts_rub=[invalid])

    def test_no_negative_turnovers_or_nonpositive_operations(self):
        for value in ("-10.00", "-0", "-0.00"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.check(gross_credits_rub=value)
                with self.assertRaises(ValueError):
                    self.check(gross_debits_rub=value)
        for value in ("0", "0.00", "-0.01"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.check(credit_amounts_rub=[value, "25.30"])
                with self.assertRaises(ValueError):
                    self.check(debit_amounts_rub=[value, "10.20"])

    def test_bounded_explicit_lists(self):
        for values in (None, (), "", {}, "25.30"):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.check(credit_amounts_rub=values)
                with self.assertRaises(ValueError):
                    self.check(debit_amounts_rub=values)
        result = self.check(
            opening_rub="0", closing_rub="0",
            gross_credits_rub="100.00", gross_debits_rub="100.00",
            credit_amounts_rub=["0.01"] * (MAX_AMOUNTS // 2),
            debit_amounts_rub=["0.01"] * (MAX_AMOUNTS // 2),
        )
        self.assertEqual(result["credit_amount_count"], MAX_AMOUNTS // 2)
        with self.assertRaisesRegex(ValueError, "amount count exceeded"):
            self.check(credit_amounts_rub=["0.01"] * MAX_AMOUNTS,
                       debit_amounts_rub=["0.01"])

    def test_equal_amounts_not_identity_proof_and_no_alias(self):
        values = ["12.65", "12.65"]
        result = self.check(credit_amounts_rub=values)
        self.assertEqual(result["credit_amount_count"], 2)
        self.assertEqual(result["coverage"], "not_assessed")
        values.append("1.00")
        self.assertEqual(result["credit_amount_count"], 2)
        self.assertNotIn("credit_amounts_rub", result)
        self.assertNotIn("debit_amounts_rub", result)

    def test_mutation_between_totals_and_counts_cannot_change_snapshot(self):
        credits, debits = ["0.01"], []
        original = bank._positive_total
        calls = 0

        def mutating_total(values):
            nonlocal calls
            total = original(values)
            calls += 1
            if calls == 2:
                credits.extend(["9.99"] * MAX_AMOUNTS)
                debits.append("1.00")
            return total

        with patch.object(bank, "_positive_total", side_effect=mutating_total):
            result = self.check(
                opening_rub="0", closing_rub="0.01",
                gross_credits_rub="0.01", gross_debits_rub="0",
                credit_amounts_rub=credits, debit_amounts_rub=debits,
            )
        self.assertEqual(len(credits), MAX_AMOUNTS + 1)
        self.assertEqual(len(debits), 1)
        self.assertEqual(result["credit_amount_count"], 1)
        self.assertEqual(result["debit_amount_count"], 0)
        self.assertEqual(result["gross_credits_rub"], "0.01")
        self.assertEqual(result["gross_debits_rub"], "0.00")

    def test_mutation_during_arithmetic_uses_only_bounded_snapshots(self):
        credits, debits = ["10.30", "15.00"], ["10.20"]
        original = bank._minor

        def mutating_minor(value, *, signed=False):
            # Interleave a caller mutation while parsing the first document.
            if value == "10.30":
                credits[:] = ["999.99"] * (MAX_AMOUNTS + 1)
                debits.clear()
            return original(value, signed=signed)

        with patch.object(bank, "_minor", side_effect=mutating_minor):
            result = self.check(credit_amounts_rub=credits,
                                debit_amounts_rub=debits)
        self.assertEqual(len(credits), MAX_AMOUNTS + 1)
        self.assertEqual(debits, [])
        self.assertEqual(result["gross_credits_rub"], "25.30")
        self.assertEqual(result["gross_debits_rub"], "10.20")
        self.assertEqual(result["credit_amount_count"], 2)
        self.assertEqual(result["debit_amount_count"], 1)

    def test_oversized_snapshot_rejected_before_arithmetic(self):
        with patch.object(bank, "_positive_total",
                          side_effect=AssertionError("must not calculate")):
            for credits, debits in ((["0.01"] * (MAX_AMOUNTS + 1), []),
                                   (["0.01"] * MAX_AMOUNTS, ["0.01"]),
                                   ([], ["0.01"] * (MAX_AMOUNTS + 1))):
                with self.subTest(credit_count=len(credits), debit_count=len(debits)):
                    with self.assertRaisesRegex(ValueError, "amount count exceeded"):
                        self.check(credit_amounts_rub=credits,
                                   debit_amounts_rub=debits)


if __name__ == "__main__":
    unittest.main()
