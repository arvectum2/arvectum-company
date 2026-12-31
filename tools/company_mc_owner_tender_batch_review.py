"""Source-only immutable preparation for owner batch review, no IPC or endpoint.

One page may show a bounded exact set, but nothing here grants permission,
authenticates a browser action, invokes native approve or changes a tender.
The future trusted server adapter must preserve owner Host/identity, explicit
POST Origin/CSRF and native per-ID review/approve and per-request write gates.
"""
from dataclasses import dataclass
import hashlib
import json
import re

from tools.company_mc_owner_tender_approvals import (
    ApprovalFormError, HEX, OwnerReviewBinding, now_ms, validate_approved, validate_review,
)

MAX_OPERATIONS = 8
CORRELATION = re.compile(r"[A-Za-z0-9:_-]{1,128}")
DEAL = re.compile(r"[A-Za-z0-9_-]{1,32}")
FIELDS = {
    "operation", "deal_id", "expected_revision", "idempotency_key",
    "correction_reason", "evidence_ref", "submit",
}


def need(ok):
    if not ok:
        raise ApprovalFormError("Exact batch review mismatch; stop and reconcile.")


def encode(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded_text(value, limit):
    return (
        type(value) is str and 0 < len(value) <= limit
        and all(c.isprintable() for c in value) and value == value.strip()
    )


@dataclass(frozen=True, slots=True)
class WonReviewScope:
    """Trusted composition pin of exactly four reviewed historical requests.

    This is additional restriction, not authentication or approval. Input is
    supplied by separately accepted local owner release composition from the
    reviewed source/preimage packet, never by browser or model.
    """
    source_packet_sha256: str
    request_preimage_pairs: tuple

    def __post_init__(self):
        need(type(self.source_packet_sha256) is str and HEX.fullmatch(self.source_packet_sha256))
        pairs=self.request_preimage_pairs
        need(type(pairs) is tuple and len(pairs)==4
             and all(type(x) is tuple and len(x)==2 and all(type(y) is str and HEX.fullmatch(y) for y in x) for x in pairs)
             and len({x[0] for x in pairs})==4 and len({x[1] for x in pairs})==4)


def lifecycle_args(args):
    """Only submission flag or source-pinned exact historical WON flag.

    No automatic replacement price/date, NO GO, award, archive, analysis,
    contract or AWM handoff. Extend the allowed shape only after separate
    review of that operation class. Native service remains authoritative.
    """
    need(type(args) is dict and set(args) == {"correlation_id", "command"})
    need(type(args["correlation_id"]) is str and CORRELATION.fullmatch(args["correlation_id"]))
    c = args["command"]
    need(type(c) is dict)
    if c.get("operation")=="RECORD_SUBMITTED":
        need(set(c)==FIELDS and c["submit"]=={} and type(c["submit"]) is dict)
    else:
        need(set(c)==(FIELDS-{"submit"})|{"outcome"}
             and c.get("operation")=="RECORD_OUTCOME"
             and type(c["outcome"]) is dict and c["outcome"]=={"owner_outcome":"WON"}
             and type(c.get("evidence_ref")) is str and re.fullmatch(r"owner-chat:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",c["evidence_ref"]))

    need(type(c["deal_id"]) is str and DEAL.fullmatch(c["deal_id"]))
    need(type(c["expected_revision"]) is int and 1 <= c["expected_revision"] <= 2**53-1)
    need(bounded_text(c["idempotency_key"], 128) and bounded_text(c["evidence_ref"], 128))
    need(bounded_text(c["correction_reason"], 2048))
    return c


def submitted_args(args):
    c=lifecycle_args(args)
    need(c["operation"]=="RECORD_SUBMITTED")
    return c


@dataclass(frozen=True, slots=True)
class BatchReview:
    """Only canonical bytes; no mutable caller references or browser authority.

    Keep private manifest and native tickets in server custody, never in a
    public URL, chat, logging, Git, or the browser's batch form.
    """

    raw: bytes
    digest: str

    def checked(self):
        need(type(self.raw) is bytes and len(self.raw) <= 262144)
        need(type(self.digest) is str and HEX.fullmatch(self.digest) and sha(self.raw) == self.digest)
        v = json.loads(self.raw)
        need(type(v) is dict and encode(v) == self.raw)
        return v


def _ids(ids):
    need(type(ids) in (tuple, list) and 2 <= len(ids) <= MAX_OPERATIONS)
    need(all(type(x) is str and HEX.fullmatch(x) for x in ids))
    need(len(set(ids)) == len(ids))
    return tuple(ids)


def build_batch(binding, ids, reviews, now, *, won_scope=None):
    """Authenticated server caller supplies exact requested IDs and reviews."""
    need(type(binding) is OwnerReviewBinding)
    ids = _ids(ids)
    need(type(reviews) in (list, tuple) and len(reviews) == len(ids))
    rows, deals, correlations, keys, tickets, lanes = [], set(), set(), set(), set(), set()
    for approval_id, review in zip(ids, reviews, strict=True):
        r = validate_review(review, approval_id, now)
        need(r["operation"] == "tender_update")
        args = r["exact_arguments"]
        c = lifecycle_args(args)
        lanes.add(c["operation"])
        need(c["deal_id"] not in deals and args["correlation_id"] not in correlations)
        need(c["idempotency_key"] not in keys and r["review_ticket"] not in tickets)
        deals.add(c["deal_id"])
        correlations.add(args["correlation_id"])
        keys.add(c["idempotency_key"])
        tickets.add(r["review_ticket"])
        rows.append({
            "approval_id": approval_id, "operation": r["operation"],
            "record_sha256": r["record_sha256"], "expires_at": r["expires_at"],
            "review_ticket": r["review_ticket"], "exact_arguments": args,
            "args_sha256": sha(encode(args)),
        })
    need(len(lanes)==1)
    won=lanes=={"RECORD_OUTCOME"}
    if won:
        need(type(won_scope) is WonReviewScope and len(rows)==4
             and {r["args_sha256"] for r in rows}=={x[0] for x in won_scope.request_preimage_pairs})
    body = {
        "schema": "amc.tender-won-batch-review/1" if won else "amc.tender-submitted-batch-review/1",
        "owner_identity_sha256": binding.owner_identity_sha256,
        "actor_id": binding.actor_id,
        "ordered_ids": list(ids),
        "expires_at": min(r["expires_at"] for r in rows),
        "rows": rows,
    }
    if won:body["won_source_packet_sha256"]=won_scope.source_packet_sha256
    raw = encode(body)
    return BatchReview(raw, sha(raw))


def _validated(batch, binding, reviewed_digest, now, *, won_scope=None):
    """Revalidate deserialized manifest and its independently held digest."""
    need(type(batch) is BatchReview and type(binding) is OwnerReviewBinding)
    need(type(reviewed_digest) is str and HEX.fullmatch(reviewed_digest))
    need(batch.digest == reviewed_digest)
    v = batch.checked()
    keys={"schema","owner_identity_sha256","actor_id","ordered_ids","expires_at","rows"}
    won=v.get("schema")=="amc.tender-won-batch-review/1"
    need(set(v)==keys|({"won_source_packet_sha256"} if won else set()))
    need(won or v["schema"]=="amc.tender-submitted-batch-review/1")
    if won:
        need(type(won_scope) is WonReviewScope and v["won_source_packet_sha256"]==won_scope.source_packet_sha256)
    need(v["owner_identity_sha256"] == binding.owner_identity_sha256 and v["actor_id"] == binding.actor_id)
    need(type(v["rows"]) is list and type(v["expires_at"]) is int and v["expires_at"] > now_ms(now))
    reviews = []
    for row in v["rows"]:
        need(type(row) is dict and set(row) == {
            "approval_id","operation","record_sha256","expires_at","review_ticket",
            "exact_arguments","args_sha256",
        })
        need(row["args_sha256"] == sha(encode(row["exact_arguments"])))
        reviews.append({"state": "OWNER_REVIEW_REQUIRED", **{k: val for k, val in row.items() if k != "args_sha256"}})
    need(build_batch(binding, v["ordered_ids"], reviews, now, won_scope=won_scope).raw == batch.raw)
    return v


def project_owner_page(batch, binding, reviewed_digest, now, *, won_scope=None):
    """Data for the future authenticated no-store page, no native tickets."""
    v = _validated(batch, binding, reviewed_digest, now, won_scope=won_scope)
    rows = []
    for row in v["rows"]:
        args = row["exact_arguments"]
        c = args["command"]
        rows.append({
            "approval_id": row["approval_id"], "tool": row["operation"],
            "action": c["operation"], "deal_id": c["deal_id"],
            "expected_revision": c["expected_revision"], "expires_at": row["expires_at"],
            "record_sha256": row["record_sha256"], "args_sha256": row["args_sha256"],
            "exact_arguments": args,
        })
    return {
        "reviewed_batch_sha256": reviewed_digest, "expires_at": v["expires_at"],
        "rows": rows, "native_approval_required_per_operation": True,
        "execution_performed": False,
    }


def _current_preimage_check(v, current_rows, *, won_scope=None):
    # Independently obtained owner-scoped exact canonical tender_get rows from
    # the fresh preflight, never constructed from approval args or title match.
    need(type(current_rows) in (tuple, list) and len(current_rows) == len(v["rows"]))
    for row, current in zip(v["rows"], current_rows, strict=True):
        c = row["exact_arguments"]["command"]
        need(type(current) is dict
             and current.get("organization_id") == "arvectum"
             and current.get("source") == "OWNER_REPORTED"
             and current.get("deal_id") == c["deal_id"]
             and type(current.get("revision")) is int
             and current["revision"] == c["expected_revision"]
             and current.get("archived") is False
             and current.get("submitted") is (c["operation"]=="RECORD_OUTCOME")
             and current.get("owner_outcome") == "PENDING"
             and current.get("owner_decision") in ("UNDECIDED", "GO")
             and current.get("handoffs") == []
             and "reported_lot" in current and current["reported_lot"] is None
             and "submitted_at_utc" in current and current["submitted_at_utc"] is None
             and "submitted_date" in current and current["submitted_date"] is None
             and type(current.get("identity")) is dict
             and current["identity"].get("lot_confirmed") is False
             and "lot_id" in current["identity"] and current["identity"]["lot_id"] is None)
        if c["operation"]=="RECORD_OUTCOME":
            need(type(won_scope) is WonReviewScope
                 and won_scope.source_packet_sha256==v.get("won_source_packet_sha256")
                 and dict(won_scope.request_preimage_pairs).get(row["args_sha256"])==sha(encode(current))
                 and current.get("reported_contract_state")=="SIGNED"
                 and type(current.get("reported_contract_kopecks")) is int and current["reported_contract_kopecks"]>0
                 and type(current.get("offer_kopecks")) is int and current["offer_kopecks"]>0
                 and all(k in current and current[k] is None for k in (
                    "award_kopecks","outcome_date","outcome_at_utc","owner_place","competitor_winner_kopecks")))
    # This read is deliberately not a transaction. Native service still
    # performs CAS under lock, full recoverable backup and exact audit.


def validate_batch_selection(batch, binding, reviewed_digest, selected_ids, decision, fresh_reviews, current_rows, now, *, won_scope=None):
    """Pure preflight after independently authenticated explicit owner POST.

    The adapter itself MUST validate actual owner identity, exact Host/Origin,
    server-issued one-use form nonce, CSRF bound to manifest digest + selection
    + expiry + owner, and freeze custody before calling this helper. This
    result is not an approval token and cannot be sent to the native gate.
    """
    v = _validated(batch, binding, reviewed_digest, now, won_scope=won_scope)
    need(decision == "APPROVE_EXACT_BATCH" and type(decision) is str)
    need(_ids(selected_ids) == tuple(v["ordered_ids"]))
    fresh = build_batch(binding, selected_ids, fresh_reviews, now, won_scope=won_scope)
    need(fresh.raw == batch.raw)
    _current_preimage_check(v, current_rows, won_scope=won_scope)
    return {"state":"EXACT_BATCH_SELECTION_MATCHED_NOT_APPROVED",
            "native_approval_required_per_operation": True, "execution_performed": False,
            "reviewed_batch_sha256": reviewed_digest}




def validate_not_dispatched_expired(response, row, batch_expires_at, now=None):
    """Caller ledger marker written only before dispatch at/after min expiry."""
    need(type(response) is dict and set(response)=={
        "state","approval_id","record_sha256","observed_at_ms"})
    need(response["state"]=="NOT_DISPATCHED_BATCH_EXPIRED"
         and response["approval_id"]==row["approval_id"]
         and response["record_sha256"]==row["record_sha256"]
         and type(response["observed_at_ms"]) is int
         and response["observed_at_ms"]>=batch_expires_at)
    if now is not None:
        need(response["observed_at_ms"]<=now_ms(now))
    return response


def reconcile_native_receipts(batch, binding, reviewed_digest, attempts, *, reviewed_at, now, won_scope=None):
    """Account for sequential native responses held by trusted adapter.

    A missing/invalid response after dispatch is uncertain, not denied or
    approved. No retries, rollback, or execution are implied. Record each
    attempt durably before dispatch in the future adapter; stop on the first
    failure/uncertainty and reconcile via native read-only evidence. Native
    gates are individually one-use, not an atomic multi-operation transaction.
    """
    need(now_ms(now) >= now_ms(reviewed_at))
    v = _validated(batch, binding, reviewed_digest, reviewed_at, won_scope=won_scope)
    need(type(attempts) in (tuple, list) and len(attempts) <= len(v["rows"]))
    status, uncertainty = [], False
    for index, row in enumerate(v["rows"]):
        item = {"approval_id": row["approval_id"], "deal_id": row["exact_arguments"]["command"]["deal_id"]}
        if index >= len(attempts):
            item["state"] = "NOT_ATTEMPTED"
        else:
            attempt = attempts[index]
            need(type(attempt) is dict and set(attempt) == {"approval_id", "response"}
                 and attempt["approval_id"] == row["approval_id"])
            if uncertainty:
                item["state"] = "HOLD_AFTER_UNCERTAIN_PREDECESSOR"
            else:
                response=attempt["response"]
                if type(response) is dict and response.get("state")=="NOT_DISPATCHED_BATCH_EXPIRED":
                    try:
                        validate_not_dispatched_expired(response,row,v["expires_at"],now)
                        item["state"]="NOT_DISPATCHED_BATCH_EXPIRED"
                    except (ApprovalFormError,ValueError,KeyError,TypeError):
                        item["state"]="UNCERTAIN_NATIVE_RESULT_RECONCILE"
                    uncertainty=True
                    status.append(item)
                    continue
                try:
                    validate_approved(response, {
                        "id": row["approval_id"], "operation": row["operation"],
                        "record_sha256": row["record_sha256"], "expires_at": str(row["expires_at"]),
                    })
                    item["state"] = "NATIVE_APPROVAL_RECEIPT_CONFIRMED"
                except (ApprovalFormError, ValueError, KeyError, TypeError):
                    uncertainty = True
                    item["state"] = "UNCERTAIN_NATIVE_RESULT_RECONCILE"
        status.append(item)
    expired = now_ms(now) >= v["expires_at"]
    confirmed = sum(x["state"] == "NATIVE_APPROVAL_RECEIPT_CONFIRMED" for x in status)
    all_confirmed = confirmed == len(status) and not uncertainty
    return {
        "state": (
            "HOLD_EXPIRED_RECONCILE"
            if expired else
            "HOLD_PARTIAL_OR_UNCERTAIN_RECONCILE"
            if not all_confirmed else
            "ALL_NATIVE_APPROVAL_RECEIPTS_CONFIRMED_NOT_EXECUTED"
        ),
        "batch_sha256": reviewed_digest,
        "rows": status,
        "confirmed_approval_receipts": confirmed,
        "all_native_approval_receipts_confirmed": all_confirmed,
        "execution_performed": False,
        "atomic_batch": False,
        "retry_automatically": False,
    }
