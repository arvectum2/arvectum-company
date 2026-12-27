"""Prepare an AC-405 material-event review candidate, not a decision.

Only explicitly supplied portfolio identities are considered. This module
does not read a portfolio, admit evidence, or perform operational actions.
"""
import re

from .company_control_register import require, nonempty


MATERIAL_DOMAINS = frozenset((
    "customer_revenue_obligation", "cash_economics_commitment",
    "product_release_blocker", "risk_continuity_sovereignty", "reuse_module",
    "company_product_os_boundary", "owner_attention",
))
ROUTINE_DOMAINS = frozenset(("commit", "test", "bugfix", "feature_progress"))


def _portfolio_id(value):
    return (
        type(value) is str
        and re.fullmatch(r"PORT-[0-9]{3}", value) is not None
        and value != "PORT-000"
    )


def prepare_event_review(
    *, allowed_portfolio_refs, portfolio_refs, domain, material, source_refs,
    description,
):
    """Return a proposal only; callers must establish the supplied scope."""
    require(
        type(allowed_portfolio_refs) is list and bool(allowed_portfolio_refs)
        and all(_portfolio_id(x) for x in allowed_portfolio_refs),
        "explicit portfolio scope required",
    )
    allowed = set(allowed_portfolio_refs)
    require(len(allowed) == len(allowed_portfolio_refs), "duplicate scope nodes")
    require(
        type(portfolio_refs) is list and 0 < len(portfolio_refs) <= 8
        and all(_portfolio_id(x) for x in portfolio_refs),
        "exact existing nodes",
    )
    require(
        len(set(portfolio_refs)) == len(portfolio_refs)
        and all(x in allowed for x in portfolio_refs),
        "exact existing nodes",
    )
    require(
        type(domain) is str and domain in MATERIAL_DOMAINS | ROUTINE_DOMAINS
        and type(material) is bool,
        "event domain",
    )
    require(
        type(source_refs) is list and bool(source_refs)
        and all(type(x) is str and x.strip() for x in source_refs),
        "source refs",
    )
    require(type(description) is str, "bounded text required")
    nonempty(description)
    require(
        not (domain in ROUTINE_DOMAINS and material),
        "identify the actual material effect",
    )
    return {
        "portfolio_refs": list(portfolio_refs),
        "domain": domain,
        "material_review_candidate": material,
        "source_refs": list(source_refs),
        "description": description,
        "review_mode": "event_triggered" if material else None,
        "recommendation": None,
        "decision_ready": False,
        "authority_provided": False,
    }
