"""Fixed owner-private archival Calculator status, not a current project feed."""
from datetime import datetime,timedelta,timezone
import html
from tools.company_mc_owner_project_watch import instant,hexpin

SCHEMA="company.mc.owner-held-calculator-status/1"
LABEL="Калькулятор закупок"
STATE="HELD_ARCHIVE_VERIFIED_CURRENT_CANONICAL_UNCONFIRMED"
KEYS={"schema","source_report_sha256","observed_at_utc","label","state","archive_disposition","portfolio_role",
      "complete_history_bundle_verified","legacy_main_commit_date","isolated_review_commit_date",
      "current_canonical_source_verified","actual_acceptance_verified","current_milestone_status","current_daily_feed","next_action"}
MSK=timezone(timedelta(hours=3))

def req(ok):
    if not ok:raise ValueError("unverified Calculator archive status")

def validate(v,now):
    req(type(v) is dict and set(v)==KEYS and v["schema"]==SCHEMA and v["label"]==LABEL and v["state"]==STATE
         and hexpin(v["source_report_sha256"]) and v["archive_disposition"]=="KEEP_IN_PLACE" and v["portfolio_role"]=="contain"
         and v["complete_history_bundle_verified"] is True and v["current_canonical_source_verified"] is v["actual_acceptance_verified"] is v["current_daily_feed"] is False
         and v["current_milestone_status"]=="UNKNOWN_NOT_ASSESSED" and v["next_action"]=="OWNER_DEFINE_CANONICAL_REPOSITORY_IF_RESUMING")
    point=instant(v["observed_at_utc"],now)
    for k in ("legacy_main_commit_date","isolated_review_commit_date"):
        req(type(v[k]) is str);d=datetime.fromisoformat(v[k]);req(d.utcoffset() is not None and d<=point)
    return v

def render_extra(v,now):
    v=validate(v,now)
    date=instant(v["observed_at_utc"],now).astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
    text="Архив проекта сохранён, полная история проверена ("+date+"). Текущий канонический источник не установлен. Активного ежедневного потока нет."
    action="Возобновление — только после явного определения рабочего репозитория и ветки владельцем. Фактическая готовность задач не проверена."
    return '<span>'+html.escape(text)+'</span><span class="amc-muted">'+html.escape(action)+'</span>'
