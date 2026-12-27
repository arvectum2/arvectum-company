"""AC-404 exact arithmetic on caller-supplied RUB amounts.

No bank file parsing, account identities, evidence admission or financial
authority. Matching arithmetic does not verify the account, document identities,
coverage, authenticity, liquidity, or payment eligibility.
"""
from .company_control_register import require
from .company_decimal_amount import money, fmt


MAX_AMOUNTS = 20_000


def _minor(value, *, signed=False):
    require(type(value) is str, "invalid monetary value")
    return money(value, signed=signed)


def _positive_total(values):
    total = 0
    for value in values:
        amount = _minor(value)
        require(amount > 0, "nonpositive operation")
        total += amount
    return total


def reconcile_statement_totals(
    *, opening_rub, gross_credits_rub, gross_debits_rub, closing_rub,
    credit_amounts_rub, debit_amounts_rub,
):
    """Check balance and bounded amount snapshots, never authenticate a statement."""
    require(
        type(credit_amounts_rub) is list and type(debit_amounts_rub) is list,
        "explicit amount lists required",
    )
    # Snapshot each exact list with a bounded slice. The combined allowance
    # includes one excess sentinel item, so oversize inputs never need an
    # unbounded copy. All later totals/counts use only these private snapshots.
    credit_values = credit_amounts_rub[:MAX_AMOUNTS + 1]
    require(len(credit_values) <= MAX_AMOUNTS, "amount count exceeded")
    debit_values = debit_amounts_rub[:MAX_AMOUNTS - len(credit_values) + 1]
    require(
        len(credit_values) + len(debit_values) <= MAX_AMOUNTS,
        "amount count exceeded",
    )
    opening = _minor(opening_rub, signed=True)
    credit = _minor(gross_credits_rub)
    debit = _minor(gross_debits_rub)
    closing = _minor(closing_rub, signed=True)
    require(opening + credit - debit == closing, "balance equation mismatch")
    require(
        (_positive_total(credit_values), _positive_total(debit_values))
        == (credit, debit),
        "document totals mismatch",
    )
    # The amounts have no identity; repeated values are mathematically valid.
    # No arrays or caller references are returned as evidence.
    return {
        "schema": "arvectum.company.bank-arithmetic-review/1",
        "currency": "RUB",
        "arithmetic": "reconciled",
        "arithmetic_scope": "supplied_amounts_only",
        "opening_rub": fmt(opening),
        "closing_rub": fmt(closing),
        "gross_credits_rub": fmt(credit),
        "gross_debits_rub": fmt(debit),
        "credit_amount_count": len(credit_values),
        "debit_amount_count": len(debit_values),
        "source_authenticity": "not_assessed",
        "coverage": "not_assessed",
        "available_cash": None,
        "actual_customer_receipts": None,
        "profit": None,
        "company_liquidity": "unknown",
        "decision_readiness": "blocked_by_missing_financial_evidence",
        "canonical_authority": False,
        "payment_authority": False,
    }
