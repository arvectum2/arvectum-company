"""Separate dated authenticated private-main receipt; never a live remote poll."""
from datetime import timedelta,timezone
import html
from tools.company_mc_private_canonical_summary import SUMMARY_SCHEMA,SCOPE,MARKS
from tools.company_mc_owner_project_watch import instant,hexpin

KEYS={"label","state","attempts","exit","immutable_commit_verified","source_observed_at_utc","boards","expected","literal_marker_counts","duplicate_ids","unparsed","failure_kind"}
MSK=timezone(timedelta(hours=3))

def req(ok):
    if not ok:raise ValueError("unverified private-main display")

def count(x):return type(x) is int and 0<=x<=10**7

def validate(summary,now):
    req(type(summary) is dict and set(summary)=={"schema","source_report_sha256","actual_acceptance_verified","rows"} and summary["schema"]==SUMMARY_SCHEMA
         and hexpin(summary["source_report_sha256"]) and summary["actual_acceptance_verified"] is False and type(summary["rows"]) is list and len(summary["rows"])==2)
    seen=set()
    for r in summary["rows"]:
        req(type(r) is dict and set(r)==KEYS and r["label"] in SCOPE and r["label"] not in seen and r["state"]=="OBSERVED"
             and type(r["attempts"]) is int and r["attempts"]==1 and type(r["exit"]) is int and r["exit"]==0 and r["immutable_commit_verified"] is True
             and type(r["boards"]) is int and r["boards"]==SCOPE[r["label"]]==r["expected"] and r["failure_kind"] is None)
        seen.add(r["label"]);instant(r["source_observed_at_utc"],now)
        c=r["literal_marker_counts"];req(type(c) is dict and set(c)<=MARKS and all(count(x) for x in c.values())
              and count(r["duplicate_ids"]) and count(r["unparsed"]) and c.get("unknown_duplicate_id",0)==r["duplicate_ids"])
    req(seen==set(SCOPE));return summary

def render_summary(summary,now,p1_summary=None):
    esc=lambda x:html.escape(x,quote=True)
    stamp=lambda t:instant(t,now).astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
    out='<section id="amc-private-canonical" class="amc-panel"><details><summary>Закрытые main · отдельная сверка двух проектов</summary>'
    if summary is None:return out+'<p class="amc-muted">Отдельная датированная сверка закрытых main не подтверждена. Это не означает отсутствие репозитория.</p></details></section>'
    validate(summary,now)
    out+='<p>Подтверждённые на указанные даты Git-объекты по 31 доске. Это те же проекты, часть которых входит в локальный объём P1 (49 путей); числа не складываются. Непрерывная актуальность удалённого main и фактическая приёмка задач не подтверждались.</p>'
    if p1_summary is not None:
        from tools.company_mc_owner_p1_view import validate_display
        local=validate_display(p1_summary,now);mark=local["last_confirmed"]
        if mark:msg="Для сравнения: последняя подтверждённая локальная сверка P1 "+stamp(mark["source_observed_at_utc"])+"."
        else:msg="Для сравнения: первый штатный локальный отчёт P1 пока ожидается."
        out+='<p class="amc-muted">'+esc(msg)+'</p>'
    out+='<ul class="amc-private-main-list">'
    for r in summary["rows"]:
        historic=now-instant(r["source_observed_at_utc"],now)>timedelta(hours=30);c=r["literal_marker_counts"]
        note=("Исторический снимок закрытого main: " if historic else "Датированная сверка закрытого main: ")+stamp(r["source_observed_at_utc"])
        marks="Открытых отметок "+str(c.get("open",0))+", отмеченных без приёмки "+str(c.get("checked_unverified",0))+"."
        if r["duplicate_ids"] or r["unparsed"]:marks+=" Неоднозначные или нераспознанные отметки: есть."
        out+='<li><strong>'+esc(r["label"])+'</strong> · '+str(r["boards"])+'/'+str(r["expected"])+' досок<span>'+esc(note)+'</span><span>'+esc(marks)+'</span></li>'
    return out+'</ul></details></section>'

CSS="""
#amc-private-canonical summary{font-weight:680;font-size:1.16rem;cursor:pointer;padding:.7em 0}
.amc-private-main-list{list-style:none;margin:1em 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:8px}
.amc-private-main-list li{border:1px solid #d9e3e6;border-radius:8px;padding:10px;min-width:0;overflow-wrap:anywhere}
.amc-private-main-list li span{display:block;margin:.35em 0;font-size:.88rem}
"""
