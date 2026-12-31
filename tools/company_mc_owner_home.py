"""Standalone AMC owner page, with AWM as a child link and tender siblings."""
from datetime import datetime, timezone
import html
import re
from urllib.parse import urlsplit

from tools.company_mc_owner_sources_view import _CSS as _PROJECT_CSS, render_section
from tools.company_mc_owner_sources_view import MSK


_PAGE_CSS = """
:root{font:15px/1.48 system-ui,-apple-system,sans-serif;background:#eef3f4;color:#253544}
*{box-sizing:border-box}
body{max-width:1280px;margin:0 auto;padding:22px}
a{color:#176a64;overflow-wrap:anywhere}
header{margin-bottom:22px}
h1{font-size:clamp(1.65rem,4vw,2.35rem);line-height:1.2;margin:.25em 0;font-weight:750}
h2{font-size:1.25rem;margin:.2em 0 .6em}
p{margin:.35em 0 .65em}
.amc-eyebrow{font-size:.8rem;letter-spacing:.085em;text-transform:uppercase;font-weight:750;color:#176a64}
.amc-subtitle,.amc-meta,.amc-muted{color:#647381}
.amc-nav{position:sticky;top:0;z-index:5;display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px;padding:8px;background:#eef3f4;border:1px solid #d9e3e6;border-radius:12px;box-shadow:0 3px 8px #25354415}
.amc-nav [href="/"]{background:#176a64;color:#fff;border-color:#176a64}
main [id],#amc-home{scroll-margin-top:75px}
.amc-nav a{display:flex;align-items:center;justify-content:center;min-height:40px;min-width:0;text-align:center;background:#fff;border:1px solid #d6e2e3;border-radius:8px;padding:8px 12px;text-decoration:none;color:#244c4b;font-weight:650}
.amc-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:14px}
.amc-tile,.amc-panel,#amc-project-sources,#arvectum-tenders,#sionika-tenders{background:white;border:1px solid #d9e3e6;border-radius:14px;padding:16px}
.amc-tile h2{font-size:1rem;color:#61717d}
.amc-big{font-size:2rem;font-weight:740;line-height:1.2}
.amc-panel,#amc-project-sources,#arvectum-tenders,#sionika-tenders{margin-bottom:14px}
.amc-facts{font-size:.89rem;color:#607481}
.amc-child-link{display:inline-block;font-weight:700;border:1px solid #59a099;border-radius:8px;padding:9px 12px;text-decoration:none}
footer{color:#647381;font-size:.85rem;padding:8px 0}
@media(min-width:601px) and (max-width:900px){main [id],#amc-home{scroll-margin-top:125px}}
@media(max-width:600px){body{padding:12px}.amc-summary{grid-template-columns:1fr 1fr;gap:8px}.amc-tile{padding:12px}.amc-nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;padding:5px}.amc-nav a{font-size:.86rem;line-height:1.2;padding:5px;min-height:40px}.amc-nav .amc-up{grid-column:1 / -1}main [id],#amc-home{scroll-margin-top:155px}}
@media(max-width:330px){.amc-summary{grid-template-columns:1fr}}
"""


def _awm_link(value):
    """Render only an explicitly configured owner tailnet HTTPS root URL."""
    if value is None:
        return None
    if type(value) is not str or len(value)>250 or any(ord(c)<=32 for c in value):
        raise ValueError("invalid AWM child URL")
    try:
        u=urlsplit(value)
        host=u.hostname
        port=u.port
    except ValueError as exc:
        raise ValueError("invalid AWM child URL") from exc
    if (u.scheme!="https" or not host or not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.ts\.net",host)
            or u.username is not None or u.password is not None or u.query or u.fragment
            or u.path!="/" or u.netloc!=host+(":"+str(port) if port is not None else "")):
        raise ValueError("invalid AWM child URL")
    return value


def _unknown_tenders():
    return ('<section id="arvectum-tenders"><h2>Закупки · Арвектум</h2>'
            '<p class="amc-muted">Текущая подборка не подтверждена.</p></section>'
            '<section id="sionika-tenders"><h2>Закупки · Сионика</h2>'
            '<p class="amc-muted">Текущая подборка не подтверждена.</p></section>')


def _tender_sections(tender_inputs,now,dtr_finite=None,dtr_partial_attempt=None,dtr_filters=None):
    """Use only the fixed trusted tender renderer, never caller-supplied HTML."""
    if tender_inputs is None:
        if dtr_finite is None and dtr_partial_attempt is None:return _unknown_tenders()
        tender_inputs={}
    if (type(tender_inputs) is not dict or
            not set(tender_inputs)<={"dtr_receipt","sibur_shortlist","soap_scope","arvectum_manual","sionika_combined","dtr_active_export","dtr_shadow_status","geh_shortlist"}):
        raise ValueError("invalid tender input contract")
    # Separate reviewed module. Source-only builds can render no tender input,
    # but cannot claim a present typed input was used without the real renderer.
    from tools.company_mc_owner_tenders_view import render_tender_sections
    scoped={}
    if dtr_finite is not None:scoped["dtr_finite"]=dtr_finite
    if dtr_partial_attempt is not None:scoped["dtr_partial_attempt"]=dtr_partial_attempt
    if dtr_filters is not None:scoped['dtr_filters']=dtr_filters
    return render_tender_sections(now=now,**scoped,**tender_inputs)


def render_amc_home(projection,awm_url=None,*,tender_inputs=None,project_watch=None,pilot_status=None,roadmap_tasks=None,roadmap_unavailable=False,dtr_finite=None,dtr_partial_attempt=None,expanded_watch=None,repository_presence=None,repository_presence_unavailable=False,p1_summary=None,private_canonical=None,canonical_enabled=False,calculator_archive=None,calculator_archive_unavailable=False,dtr_filters=None,now):
    """Compose a scriptless private AMC page; networking/auth belongs to serving."""
    if type(now) is not datetime or now.utcoffset() is None:
        raise ValueError("explicit aware clock required")
    url=_awm_link(awm_url)
    # Validate and render the accepted fixed 23 project data before showing counts.
    projects=render_section(projection,project_watch,now).replace("<details open>","<details>",1)
    tick=now.astimezone(timezone.utc)
    displayed=html.escape(tick.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК"))
    attr=html.escape(tick.isoformat(),quote=True)
    awm_link=('<a class="amc-child-link" href="'+html.escape(url,quote=True)+'">Открыть AWM</a>'
              if url is not None else '<span class="amc-muted">Доступ к панели AWM пока не подтверждён.</span>')
    if type(roadmap_unavailable) is not bool or (roadmap_unavailable and roadmap_tasks is not None):
        raise ValueError("invalid roadmap source state")
    roadmap_section=roadmap_css=nav_roadmap=""
    if roadmap_tasks is not None:
        from tools.company_mc_owner_roadmap_view import render_roadmap_section,CSS
        roadmap_section=render_roadmap_section(roadmap_tasks,now);roadmap_css=CSS
        nav_roadmap='<a href="#amc-roadmap">Задачи AMC</a>'
    elif roadmap_unavailable:
        roadmap_section='<section id="amc-roadmap" class="amc-panel"><h2>Дорожная карта AMC</h2><p class="amc-muted">Датированный источник задач не подтверждён.</p></section>'
        nav_roadmap='<a href="#amc-roadmap">Задачи AMC</a>'
    expanded_section=""
    if expanded_watch is not None:
        from tools.company_mc_owner_watch43_view import render_expanded_view
        expanded_section=render_expanded_view(expanded_watch,tick)
    repository_section=repository_css=""
    if type(repository_presence_unavailable) is not bool or (repository_presence_unavailable and repository_presence is not None):
        raise ValueError("invalid repository observation state")
    if repository_presence is not None:
        from tools.company_mc_owner_repository_presence import render_section as render_repositories,CSS
        repository_section=render_repositories(repository_presence,projection,tick,calculator_archive=calculator_archive,calculator_archive_unavailable=calculator_archive_unavailable);repository_css=CSS
    elif repository_presence_unavailable:
        repository_section='<section id="amc-repository-presence" class="amc-panel"><h2>Репозитории</h2><p class="amc-muted">Датированная сверка связей с репозиториями не подтверждена. Это не означает, что репозитории отсутствуют.</p></section>'
    p1_section=p1_css=""
    if p1_summary is not None:
        from tools.company_mc_owner_p1_view import render_summary,CSS
        p1_section=render_summary(p1_summary,tick);p1_css=CSS
    canonical_section=canonical_css=""
    if type(canonical_enabled) is not bool or (private_canonical is not None and not canonical_enabled):
        raise ValueError("invalid private canonical observation state")
    if canonical_enabled:
        from tools.company_mc_owner_private_canonical_view import render_summary as render_canonical,CSS
        canonical_section=render_canonical(private_canonical,tick,p1_summary);canonical_css=CSS
    nav_awm=('<a href="'+html.escape(url,quote=True)+'">AWM ↗</a>' if url else '<a href="#awm">AWM</a>')
    tiles=''.join('<article class="amc-tile"><h2>'+caption+'</h2><div class="amc-big">'+str(projection[key])+'</div></article>'
              for key,caption in (("projects","Проекты"),("dated_primary_projects","Датированные первичные сверки"),
                 ("recent_public_supplements","Отдельные публичные сверки"),("local_pilot_projects","Локальные проверки")))
    tender_sections=_tender_sections(tender_inputs,tick,dtr_finite,dtr_partial_attempt,dtr_filters)
    from tools.company_mc_owner_project_watch import watch_is_stale
    project_note=("Отметки в досках — датированный снимок; автоматическая сверка источников устарела, показано её историческое наблюдение."
        if project_watch is not None and watch_is_stale(project_watch,tick) else
        "Отметки в досках — датированный снимок. Последняя автоматическая сверка источников показана отдельно по проектам; отметки не становятся принятыми задачами."
        if project_watch is not None and project_watch["state"]=="OBSERVED" else
        "Отметки в досках — датированный снимок; автоматическая сверка источников сейчас не подтверждена."
        if project_watch is not None else
        "Раздел проектов — датированный снимок, автоматически пока не обновляется. Слои не складываются; это наблюдения, не приёмка и не общий счёт задач.")
    local_note=""
    if pilot_status is not None:
        if type(pilot_status) is not dict or set(pilot_status)!={"state","source_prepared_at"} or pilot_status["state"] not in ("OBSERVED","UNAVAILABLE","STALE"):
            raise ValueError("invalid pilot display status")
        raw=pilot_status["source_prepared_at"];stamp="дата не подтверждена"
        if raw is not None:
            date=datetime.fromisoformat(raw)
            if date.utcoffset() is None or date>tick:raise ValueError("invalid pilot display date")
            stamp=date.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")
        state=pilot_status["state"]
        if state=="OBSERVED":
            if raw is None:raise ValueError("missing pilot source date")
            local_note="Локальные отметки по последнему подтверждённому отчёту: 3 проекта / 41 доска; подготовлен "+stamp+". Даты отдельных наблюдений сохранены."
        elif state=="STALE":
            local_note="Локальный отчёт устарел; показаны последние подтверждённые датированные отметки. Отчёт "+stamp+"."
        else:
            local_note="Свежий локальный отчёт не подтверждён; показаны предыдущие датированные отметки. Последний источник: "+stamp+"."
        local_note='<p class="amc-facts">'+html.escape(local_note)+'</p>'
    return ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            '<title>Arvectum Mission Control · Кабинет владельца</title><style>'+_PAGE_CSS+_PROJECT_CSS+roadmap_css+repository_css+p1_css+canonical_css+'</style>'
            '</head><body><header id="amc-home"><p class="amc-eyebrow">Arvectum Mission Control</p>'
            '<h1>Кабинет владельца</h1><p class="amc-subtitle">Проекты, обслуживание сайтов и закупки в одной точке входа.</p>'
            '<p class="amc-meta">Страница сформирована: <time datetime="'+attr+'">'+displayed+'</time>. Это не время обновления источников.</p>'
            '</header><nav aria-label="Разделы кабинета" class="amc-nav"><a href="/">AMC</a><a href="#amc-project-sources">Проекты</a>'+nav_awm+
            '<a href="#arvectum-tenders">DTR · Арвектум</a><a href="#sionika-tenders">Сионика</a>'+nav_roadmap+
            '<a class="amc-up" href="#amc-home">↑ Наверх</a></nav>'
            '<main><section class="amc-summary" aria-label="Сводка источников проектов">'+tiles+'</section>'
            '<p class="amc-facts">'+html.escape(project_note)+'</p>'
            +local_note+ projects+repository_section+expanded_section+p1_section+canonical_section+roadmap_section+
            '<section id="awm" class="amc-panel"><h2>AWM · Обслуживание сайтов</h2>'
            '<p>Отдельная рабочая панель мониторинга, резервного копирования и исполнения договоров. В AMC ведёт ссылка, состояние проверяйте в AWM.</p>'
            +awm_link+'</section>'+tender_sections+
            '</main><footer>Частный кабинет. Источники и даты видны в соответствующих разделах.</footer></body></html>')
