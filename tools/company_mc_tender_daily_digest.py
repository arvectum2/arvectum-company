"""Owner-only read-side daily tender envelope. Never sends or dispatches.

The caller must already possess the authorized, organization-bound source
snapshots. This is not an authentication, transport or persistence layer.
"""
from datetime import datetime,timedelta,timezone
import hashlib
import json

from tools.company_mc_dtr_active_shortlist import validate_projection
from tools.company_mc_dtr_shadow_pointer import validate_display_archive
from tools.company_mc_owner_tenders_view import _ATTEMPT_TEXT
from tools.company_mc_owner_registry import (
    RegistrySnapshot,TenderCard,ContractCard,REGISTRY_STAGES,tender_stage,_signed_contracts,
)
MSK=timezone(timedelta(hours=3))


def _json_sha(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def _utc(v):
    if isinstance(v,str):v=datetime.fromisoformat(v)
    if type(v) is not datetime or v.utcoffset() is None:raise ValueError("aware clock required")
    return v.astimezone(timezone.utc)


def _market(value,shadow,now):
    missing={"state":"UNAVAILABLE","current_market_complete":False,"observed_at_utc":None,
             "region_plan_codes":None,"coverage_by_law":None,"attempt":None,"scope_counts":None,
             "upcoming":[],"official_status_verified":False}
    if value is None:return missing
    try:v=validate_projection(value,now)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):return missing
    at=_utc(v["observed_at_utc"])
    coverage={p["law"]:{"state":p["state"],"verified":p["verified_cells"],"planned":p["planned_cells"],
                          "revision_holds":p["revision_holds"],"rejected_members":p["rejected_members"]}
              for p in v["profile_coverage"]["profiles"].values()}
    attempted=None
    if shadow is not None:
        try:
            a=validate_display_archive(shadow,v,now)["attempt"]
            if a["read_state"]=="OBSERVED":
                attempted={"status":a["status"],"observed_at_utc":a["observed_at_utc"]}
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):pass
    known=any(p["verified"] for p in coverage.values())
    rows=[r for r in v["rows"] if r["deadline_utc"] is None or _utc(r["deadline_utc"])>now]
    counts=None if not known else {
        "archive_candidates_without_expired_known_deadline":len(rows),
        "published_today_in_scope":sum(r["published_utc"] is not None and
             _utc(r["published_utc"]).astimezone(MSK).date()==now.astimezone(MSK).date() for r in rows),
        "data_review":sum(r["state"]=="NEEDS_REVIEW" for r in rows),
        "deadline_unknown":sum(r["deadline_utc"] is None for r in rows)}
    upcoming=sorted((r for r in rows if r["deadline_utc"] is not None),
                    key=lambda r:(_utc(r["deadline_utc"]),r["law"],r["registry_number"]))[:3]
    return dict(missing,state="DATED_STALE_ARCHIVE" if now-at>timedelta(days=1) else "DATED_ARCHIVE",
                observed_at_utc=v["observed_at_utc"],source_report_sha256=v["source_report_sha256"],
                source_shortlist_sha256=v["source_shortlist_sha256"],
                region_plan_codes=sorted({r["slice"].split("-")[4] for r in v["source_cells"]}),
                coverage_by_law=coverage,attempt=attempted,scope_counts=counts,
                upcoming=[{k:r[k] for k in ("registry_number","title","law","deadline_utc","official_url","state")}
                          for r in upcoming])


def _registry(snapshot,observed,now):
    unavailable={"state":"UNAVAILABLE","observed_at_utc":None,"counts":None,"source_revision_sha256":None}
    if snapshot is None:return unavailable
    if type(snapshot) is not RegistrySnapshot or snapshot.synthetic or observed is None:
        raise ValueError("actual owner snapshot and observation time required")
    at=_utc(observed)
    if at>now:raise ValueError("future registry observation")
    if len(snapshot.tenders)>1000 or len(snapshot.contracts)>1000:raise ValueError("bounded owner snapshot")
    if any(type(x) is not TenderCard for x in snapshot.tenders) or any(type(x) is not ContractCard for x in snapshot.contracts):
        raise ValueError("typed registry rows required")
    for rows,identity in ((snapshot.tenders,"deal_id"),(snapshot.contracts,"contract_id")):
        ids=[getattr(x,identity) for x in rows]
        if any(type(x) is not str or not x for x in ids) or len(ids)!=len(set(ids)):
            raise ValueError("invalid or duplicate owner row")
        if any(type(x.revision) is not int or x.revision<=0 for x in rows):
            raise ValueError("invalid revision")
    signed=_signed_contracts(snapshot.contracts)
    states={k:0 for k in REGISTRY_STAGES if k!="all"}
    for r in snapshot.tenders:states[tender_stage(r,signed)]+=1
    # Revision vector of this exact admitted cohort: no owner note, price, or title in digest identity.
    fingerprint=_json_sha({"tender":sorted((r.deal_id,r.revision) for r in snapshot.tenders),
                           "contract":sorted((r.contract_id,r.revision) for r in snapshot.contracts)})
    return {"state":"DATED_STALE_OWNER_SNAPSHOT" if now-at>timedelta(days=1) else "DATED_OWNER_SNAPSHOT",
            "observed_at_utc":at.isoformat(),"source_revision_sha256":fingerprint,
            "counts":{"owner_stages":states,"submitted_pending_outcome":states["awaiting"],
                      "total_registry_rows":len(snapshot.tenders)}}


def daily_digest(*,organization_id,now,dtr_active_export=None,dtr_shadow_status=None,
                 registry_snapshot=None,registry_observed_at=None):
    """Build one review-only daily slot, distinct from a provider notification.

    Caller enforces organization and read authorization, and must not pass
    partial pages as a full RegistrySnapshot. No APNs or corporate sender call.
    """
    if organization_id!="arvectum":raise ValueError("Arvectum-specific scope")
    now=_utc(now)
    day=now.astimezone(MSK).date().isoformat()
    market=_market(dtr_active_export,dtr_shadow_status,now)
    registry=_registry(registry_snapshot,registry_observed_at,now)
    # Separate stable daily dedupe key from changing evidence revision. The
    # owner-authorized existing sender, if any, must still perform native
    # dispatch, provider acknowledgments and its own protected idempotency.
    slot="arvectum:tenders:daily:"+day
    revision=_json_sha({"slot":slot,"market":market,
                        "registry":{k:v for k,v in registry.items() if k!="observed_at_utc"}})
    result={"schema":"company.mc.tender-daily-preview/1","organization_id":"arvectum","day_msk":day,
            "daily_slot_id":slot,"revision_sha256":revision,"market":market,"owner_registry":registry,
            "analysis_results":None,"agent_recommendations":None,"auction_schedule":None,
            "official_new_results":None,"delivery":{"state":"NOT_ATTEMPTED","allowed":False,"provider":None}}

    result["preview_text"]=_preview_text(result)
    return result


def _preview_text(d):
    lines=["Закупки Арвектума · "+d["day_msk"]+" (МСК)"]
    market=d["market"]
    if market["scope_counts"] is None:
        lines.append("Выдача: число кандидатов и сроки неизвестны.")
    else:
        c=market["scope_counts"]
        lines.append(f"Архивная выборка: {c['archive_candidates_without_expired_known_deadline']} кандидатов; опубликовано сегодня в этом срезе: {c['published_today_in_scope']}; требуют сверки: {c['data_review']}.")
    if market["coverage_by_law"] is not None:
        v=market["coverage_by_law"]
        lines.append("Архивный охват: "+" · ".join(("44-ФЗ" if law=="44fz" else "223-ФЗ")+f" {p['verified']}/{p['planned']}" for law,p in sorted(v.items(),reverse=True))+". Рынок не проверен полностью.")
        lines.append("Дата среза: "+_utc(market["observed_at_utc"]).astimezone(MSK).strftime("%d.%m.%Y %H:%M")+
                     ("; старше суток." if market["state"]=="DATED_STALE_ARCHIVE" else "."))
        if market["attempt"] is not None:
            # Exact typed operational status, no fabricated success.
            lines.append("Последняя наблюдавшаяся попытка обновления: "+_ATTEMPT_TEXT.get(market["attempt"]["status"],"состояние требует проверки")+".")
    r=d["owner_registry"]
    if r["counts"] is None:
        lines.append("Решения и участие: реестр недоступен в этом срезе.")
    else:
        c=r["counts"]["owner_stages"]
        lines.append(f"Реестр: решения не записаны — {c['decision']}; готовятся — {c['prepare']}; поданы и ожидают исхода — {c['awaiting']}.")
        if r["state"]=="DATED_STALE_OWNER_SNAPSHOT":lines.append("Снимок реестра старше суток.")
    lines.append("Подтверждённые анализы, рекомендации, расписание торгов и новые официальные результаты в этом контуре не установлены.")
    lines.append("Предпросмотр. Не отправлено.")
    return "\n".join(lines)
