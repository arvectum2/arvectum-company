"""Trusted owner UI mutation receipt adapter; no ARC grants or DB configuration.

The production composition must inject the admitted owner_ui_policy module.
Its stage helpers own preimage/receipt rules inside the caller transaction;
its verify helper is invoked only after the outer commit.
"""
from dataclasses import dataclass
from tools.company_mc_owner_mutation_policy import (
    MutationReadback,PreimageReceipt,APPEND_KEYS,_events,_revisions,_uuid_id,safe_id,SHA,
)

class MutationReadbackUncertain(RuntimeError):
    """Commit may have happened; do not repeat blindly."""

@dataclass(frozen=True)
class VerifiedOwnerWrite:
    current:dict
    readback:MutationReadback

def verified_owner_write(data,*,staged,binding,record_kind,operation,expected_revision,expected_registry_revision=None,
                         deal_id=None,append_missing=False):
    """Validate direct trusted backend receipt after committed fresh readback.

    This is not a public reply parser. The injected module's committed
    verified_owner_ui_readback is the authority for retained bytes.
    """
    analysis=record_kind=="analysis"
    if (record_kind not in ("tender","analysis") or type(data) is not dict
        or set(data)!=APPEND_KEYS|({"analysis"} if analysis else set())):raise MutationReadbackUncertain()
    stream="analysis" if analysis else "registry"
    if type(staged) is not dict or set(staged)!={"domain_receipt","mutation_receipt_id","change_kind","historical_replay","lane","original_result"}:raise MutationReadbackUncertain()
    domain=staged["domain_receipt"]
    if (type(domain) is not dict or any(k not in domain or domain[k]!=data[k] for k in
        ("stream","deal_id","committed_revision","event_ids","event_pins","changed_fields","replayed"))
        or staged["change_kind"]!=data["change_kind"] or type(staged["historical_replay"]) is not bool
        or (not staged["historical_replay"] and not _uuid_id(staged["mutation_receipt_id"]))
        or (staged["historical_replay"] and (staged["mutation_receipt_id"] is not None or data["replayed"] is not True))):
        raise MutationReadbackUncertain()
    kind=data["change_kind"]
    create=operation=="CREATE" and not analysis
    if staged["lane"]!=("APPEND" if create or append_missing else "PROTECTED"):raise MutationReadbackUncertain()
    allowed=("CREATE",) if create else ("FILL_MISSING","NO_CHANGE") if append_missing else (
        ("ARCHIVE",) if operation=="ARCHIVE" else ("RESTORE",) if operation=="RESTORE" else ("REPLACE_EXISTING",))
    if (kind not in allowed or data["stream"]!=stream or not safe_id(data["deal_id"])
        or not create and data["deal_id"]!=deal_id or data["before_revision"]!=expected_revision
        or type(data["no_change"]) is not bool or type(data["replayed"]) is not bool
        or type(data["committed_revision_is_current"]) is not bool or
        data["committed_revision_is_current"]!=(data["current_revision"]==data["committed_revision"])
        or type(data["committed_revision"]) is not int or data["committed_revision"]!=data["after_revision"]):
        raise MutationReadbackUncertain()
    tender=data["tender"]
    if (type(tender) is not dict or tender.get("deal_id")!=data["deal_id"] or tender.get("organization_id")!=binding.organization_id
        or type(tender.get("revision")) is not int or tender["revision"]<1):raise MutationReadbackUncertain()
    current=data.get("analysis") if analysis else tender
    if (type(current) is not dict or current.get("deal_id")!=data["deal_id"]
        or current.get("analysis_revision" if analysis else "revision")!=data["current_revision"]):raise MutationReadbackUncertain()
    if analysis and (type(expected_registry_revision) is not int or tender["revision"]<expected_registry_revision):
        raise MutationReadbackUncertain()
    ids,pins,changes=data["event_ids"],data["event_pins"],data["changed_fields"]
    if type(ids) is not list or type(pins) is not list or type(changes) is not list or bool(changes)==data["no_change"]:
        raise MutationReadbackUncertain()
    if kind=="NO_CHANGE" and (not data["no_change"] or ids or pins or data["before_revision"]!=data["after_revision"]):
        raise MutationReadbackUncertain()
    if kind!="NO_CHANGE" and data["after_revision"]<=data["before_revision"]:raise MutationReadbackUncertain()
    backup=data["preimage_backup"]
    if type(backup) is not dict:raise MutationReadbackUncertain()
    proof=None;backup_state=backup.get("state")
    if create or append_missing:
        if backup!={"state":"NOT_REQUIRED"} or kind!="NO_CHANGE" and data["no_change"]:raise MutationReadbackUncertain()
    elif backup_state=="VERIFIED":
        if (set(backup)!={"state","receipt_id","sha256","registry_revision","analysis_revision"}
            or not _uuid_id(backup["receipt_id"]) or type(backup["sha256"]) is not str or not SHA.fullmatch(backup["sha256"])
            or type(backup["registry_revision"]) is not int
            or backup["registry_revision"]!=(expected_registry_revision if analysis else expected_revision)
            or (analysis and (type(backup["analysis_revision"]) is not int or backup["analysis_revision"]!=expected_revision))):
            raise MutationReadbackUncertain()
        proof=PreimageReceipt(record_kind,data["deal_id"],expected_revision,backup["receipt_id"],backup["sha256"],"VERIFIED",True)
    elif backup!={"state":"HISTORICAL_UNAVAILABLE"} or data["replayed"] is not True or staged["historical_replay"] is not True:
        raise MutationReadbackUncertain()
    r=MutationReadback(record_kind,data["deal_id"],kind,"READBACK_PASS" if kind=="NO_CHANGE" else "COMMITTED_READBACK_PASS",
        data["before_revision"],data["after_revision"],data["current_revision"],tuple(ids),tuple(pins),proof,backup_state,data["replayed"],data["no_change"])
    if not _revisions(r) or not _events(r):raise MutationReadbackUncertain()
    return VerifiedOwnerWrite(current,r)
