"""Trusted AMC procurement view: actionable rows first, source diagnostics second."""
from datetime import datetime,date,time,timedelta,timezone
from decimal import Decimal
import html
import re
from urllib.parse import urlsplit,parse_qsl
from dataclasses import dataclass

MSK=timezone(timedelta(hours=3))
DTR_RELEASE="41d24ddf0be6b1636243b013193eb7e5ed05d270"
DTR_READER="50b7fc8205ec01478b37cc55d664b47ad3d8a897d4c8372ffd92c23213ae6da9"
PROFILES={"arvectum44":("arvectum-it","44-ФЗ"),"arvectum223":("arvectum-it-223","223-ФЗ")}
_STATES={"PENDING","RUNNING","WAITING_HUMAN","WAITING_READINESS","WAITING_SUBMISSION",
         "WAITING_OUTCOME","COMPLETED_WITH_ERRORS","COMPLETED"}
_STAGES={"DISCOVER","DEDUPE","SCREEN","ACQUIRE_DOCS","INDEX_DATA_PLATFORM","ANALYZE",
         "SUMMARIZE","WAIT_HUMAN","POST_DECISION","TRACK_SUBMISSION","TRACK_OUTCOME","DONE","FAILED"}
_DTR_KEYS={"scope","run_id","status","stage","run_started_utc","last_record_change_utc",
           "minutes_since_last_record_change","error_present","item_counts","items_total"}


def req(ok):
    if not ok:raise ValueError("unverified tender projection")


def esc(x):return html.escape(x,quote=True)


def _text(x,n=2048):
    req(type(x) is str and 0<len(x.encode("utf-8"))<=n and x.isprintable() and x.strip()==x)
    return x


def _hex(x,n=64):return type(x) is str and re.fullmatch(rf"[0-9a-f]{{{n}}}",x) is not None


def _count(x):
    req(type(x) is int and 0<=x<=1_000_000);return x


def _clock(x):
    req(type(x) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
       r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",x) is not None)
    return datetime.fromisoformat(x).astimezone(timezone.utc)


def _utc(x,now):
    req(type(x) is str and x.endswith(("Z","+00:00")))
    t=_clock(x);req(t<=now);return t


def _fmt(x):return x.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")


def _dtr(receipt,now):
    base={"schema","source","release","reader_sha256","observed_at_utc","status"}
    req(type(receipt) is dict and receipt["schema"]=="tender.dtr-owner-readback/1"
        and receipt["source"]=="TENDER_DTR_PG_READ_ONLY" and receipt["release"]==DTR_RELEASE
        and receipt["reader_sha256"]==DTR_READER)
    observed=_utc(receipt["observed_at_utc"],now)
    if receipt["status"]=="UNAVAILABLE":
        req(set(receipt)==base)
        return "Последнее чтение БД недоступно: "+_fmt(observed)+"."
    req(receipt["status"]=="OBSERVED" and set(receipt)==base|{"snapshots"})
    rows=receipt["snapshots"];req(type(rows) is dict and set(rows)==set(PROFILES))
    result=[];ids=set()
    for key,(scope,label) in PROFILES.items():
        r=rows[key];req(type(r) is dict and r.get("scope")==scope)
        if r.get("status")=="NO_RUN":
            req(set(r)=={"scope","status","item_counts"} and r["item_counts"]=={})
            result.append(label+": запуск не зарегистрирован; количество неизвестно.")
            continue
        req(set(r)==_DTR_KEYS and r["status"] in _STATES and r["stage"] in _STAGES and type(r["error_present"]) is bool)
        rid=r["run_id"];req(type(rid) is str and re.fullmatch(r"DTR-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}",rid) is not None and rid not in ids)
        ids.add(rid)
        start=_utc(r["run_started_utc"],observed);changed=_utc(r["last_record_change_utc"],observed)
        id_time=datetime.strptime(rid[4:20],"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        req(id_time<=start<=changed and abs((observed-changed).total_seconds()//60-_count(r["minutes_since_last_record_change"]))<=1)
        counts=r["item_counts"];req(type(counts) is dict and all(type(k) is str and re.fullmatch("[A-Z_]{1,40}",k) for k in counts))
        req(sum(_count(x) for x in counts.values())==_count(r["items_total"]))
        incomplete=(r["error_present"] or r["status"]=="COMPLETED_WITH_ERRORS" or r["stage"]=="FAILED")
        result.append(label+": запись запуска "+_fmt(start)+("; поиск неполон." if incomplete else "; подборка по записи не подтверждена."))
    age=now-observed
    status="БД DTR прочитана" if age<=timedelta(minutes=15) else "Снимок чтения БД DTR устарел"
    return status+" "+_fmt(observed)+". "+" ".join(result)+" Это не число закупок на рынке."


def _soap(value,now):
    req(type(value) is dict and set(value)=={"schema","status","evaluated_at_utc","current_market_complete","profiles","plan_sha256"}
        and value["schema"]=="tender.dtr-soap-scope/1" and value["status"]=="OBSERVED_PROFILE_SCOPE"
        and value["current_market_complete"] is False and _hex(value["plan_sha256"]))
    observed=_utc(value["evaluated_at_utc"],now); rows=value["profiles"]
    req(type(rows) is list and len(rows)==2); out=[];seen=set()
    for r in rows:
        req(set(r)=={"profile_id","law","state","counts","planned_cells","verified_cells","current_market_complete"}
            and r["state"]=="OBSERVED_SCOPE_ONLY" and r["current_market_complete"] is False and r["law"] in ("44fz","223fz"))
        k=r["law"];req(k not in seen);seen.add(k)
        expected=("arvectum-it","PRIZ-2026-12-26-77", "44-ФЗ") if k=="44fz" else ("arvectum-it-223","RI223-2026-12-26-77","223-ФЗ")
        req(r["profile_id"]==expected[0] and r["planned_cells"]==[expected[1]] and type(r["verified_cells"]) is list and len(r["verified_cells"])==1)
        e=r["verified_cells"][0];req(set(e)=={"slice","receipt_sha256"} and e["slice"]==expected[1] and _hex(e["receipt_sha256"]))
        counts=r["counts"];req(set(counts)=={"screened","matched","review_queue","cancellation_review","cancellation_scope_verified","deferred"}
           and type(counts["cancellation_scope_verified"]) is bool)
        a,b=_count(counts["screened"]),_count(counts["matched"]);req(b<=a)
        out.append(f"{expected[2]}: {a} проверено, {b} совпадений в одной отдельной ячейке.")
    return "Ограниченная SOAP-проверка Москвы за 26.12.2026, "+_fmt(observed)+". "+" ".join(out)+" Это не общий поиск рынка."


def _url_registry(x,pages):
    if type(x) is not str:raise ValueError("registry URL")
    m=re.fullmatch(r"https://www\.sibur\.ru/ru/procurement/buy/\?PAGEN_1=([1-9][0-9]{0,2})&count=12&catMTR=all&catNMK=all",x)
    req(m is not None and int(m[1])<=pages)
    return x


def _sibur(value,now):
    base={"schema","state","scope","link_kind","items"}
    req(type(value) is dict and value.get("link_kind")=="OFFICIAL_REGISTRY_PAGE")
    schema=value.get("schema")
    req(schema in ("tender.sibur-private-shortlist/1","tender.sibur-private-shortlist/2","tender.sibur-private-shortlist/3"))
    lookup=schema=="tender.sibur-private-shortlist/3"
    context=schema!="tender.sibur-private-shortlist/1"
    if context:
        base=base|{"context_kind"}
        req(value.get("context_kind")=="ORGANIZER_AS_PUBLISHED_NOT_BUYER")
    if lookup:
        base=base|{"lookup_kind"}
        req(value.get("lookup_kind")=="PUBLISHED_PROCEDURE_NUMBER_AND_OPTIONAL_GENERIC_PORTAL")
    req(set(value)==base)
    req(value["state"] in ("VERIFIED_PUBLIC_SHORTLIST","STALE","UNAVAILABLE"))
    scope=value["scope"];req(type(scope) is dict and scope.get("schema")=="tender.sibur-private-source-slice/2"
       and scope.get("source")=="SIBUR_PUBLIC_LIST" and scope.get("source_only") is True)
    evaluated=_utc(scope["evaluated_at_utc"],now)
    if value["state"]!="VERIFIED_PUBLIC_SHORTLIST":
        req(value["items"] is None)
        return [],None,"Текущая подборка СИБУР не подтверждена."
    keys={"schema","state","source","source_only","evaluated_at_utc","run_id","oldest_observed_at_utc",
          "observed_at_utc","source_valid_until_utc","pages_verified","source_receipt_sha256",
          "normalized_sha256","public_source_ids","relevant_unexpired","shortlist"}
    req(set(scope)==keys and scope["state"]=="VERIFIED_PUBLIC_SNAPSHOT" and _hex(scope["source_receipt_sha256"])
        and _hex(scope["normalized_sha256"]) and type(scope["run_id"]) is str and re.fullmatch("[0-9]{8}T[0-9]{12}Z",scope["run_id"]))
    oldest=_utc(scope["oldest_observed_at_utc"],evaluated); seen=_utc(scope["observed_at_utc"],evaluated)
    until=_clock(scope["source_valid_until_utc"])
    req(oldest<=seen<=evaluated<=until and until==oldest+timedelta(hours=36))
    pages=_count(scope["pages_verified"]); total=_count(scope["public_source_ids"])
    relevant=_count(scope["relevant_unexpired"]); short=_count(scope["shortlist"])
    req(1<=pages<=500 and relevant<=total and short==min(14,relevant))
    items=value["items"]; req(type(items) is list and len(items)==short)
    out=[]; identities=set(); numbers=set()
    for row in items:
        keys={"title","url","deadline","deadline_precision","source_time_utc"}
        if context:keys|={"organizer_as_published","buyer_as_published","price_as_published"}
        if lookup:keys|={"procedure_number_as_published","portal_shortcut_url","portal_shortcut_kind"}
        req(type(row) is dict and set(row)==keys)
        title=_text(row["title"])
        url=_url_registry(row["url"],pages)
        at=_utc(row["source_time_utc"],evaluated);req(oldest<=at<=seen)
        deadline=row["deadline"]; precision=row["deadline_precision"]
        req(type(deadline) is str and precision in ("date_only","exact_time"))
        fmt="%d.%m.%Y" if precision=="date_only" else "%d.%m.%Y %H:%M:%S"
        parsed=datetime.strptime(deadline,fmt);req(parsed.strftime(fmt)==deadline)
        identity=(title,url,deadline);req(identity not in identities);identities.add(identity)
        expiry=(datetime.combine(parsed.date(),time.max) if precision=="date_only" else parsed).replace(tzinfo=MSK)
        organizer=None
        if context:
            req(row["buyer_as_published"] is None and row["price_as_published"] is None)
            if row["organizer_as_published"] is not None:organizer=_text(row["organizer_as_published"])
        number=None;portal=None
        if lookup:
            number=row["procedure_number_as_published"]
            req(type(number) is str and re.fullmatch(r"[0-9]{7}/[0-9]{1,32}",number) is not None and number not in numbers)
            numbers.add(number)
            portal=row["portal_shortcut_url"]
            kind=row["portal_shortcut_kind"]
            req((portal is None and kind=="UNAVAILABLE") or
                (type(portal) is str and portal=="https://srm.sibur.ru/" and kind=="OFFICIAL_SRM_PORTAL_NOT_DIRECT_CARD"))
        if expiry>=now:out.append((title,deadline+(" (время не указано)" if precision=="date_only" else " МСК"),url,organizer,number,portal))
    if now>until or now-evaluated>timedelta(minutes=15):
        return [],None,"Снимок СИБУР устарел; прежние карточки не показаны."
    caption=f"СИБУР: {relevant} релевантных с неистёкшим сроком на {_fmt(evaluated)}. Показано {len(out)} из {short} отобранных; источник {_fmt(seen)}."
    return out,short,caption


def _diagnostic(reader,value,now):
    if value is None:return "Подтверждённой записи источника нет."
    try:return reader(value,now)
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):return "Источник не подтверждён."


def _sibur_html(value,now):
    try:
        rows,known,caption=_sibur(value,now)
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
        rows=[];known=None;caption="Текущая подборка СИБУР не подтверждена."
    if not rows:
        content='<p class="amc-muted">'+esc("В проверенном срезе нет открытых отобранных карточек." if known==0 else caption if known is None else "Отобранные позиции больше не открыты; требуется новый срез.")+'</p>'
    else:
        cards=[]
        for title,deadline,url,organizer,number,portal in rows:
            org=("Организатор по публикации: "+organizer+"; заказчик не подтверждён.") if organizer else "Источник: СИБУР; заказчик не подтверждён."
            links='<a href="'+esc(url)+'" rel="noopener noreferrer">Страница официального реестра</a>'
            if number is not None:
                links+='<br>Номер процедуры: <strong>'+esc(number)+'</strong>'
                if portal is not None:
                    links+='<br><a href="'+esc(portal)+'" rel="noopener noreferrer">Открыть портал СИБУР</a> (поиск по номеру; не прямая карточка)'
            cards.append('<tr><th scope="row">'+esc(title)+'</th><td>'+esc(deadline)+'</td><td>Цена не подтверждена.</td><td>'+esc(org)+
              '</td><td>'+links+'</td><td>Релевантна, срок не истёк; допуск не проверен</td></tr>')
        content='<p>'+esc(caption)+'</p>'+_table(("Закупка","Срок","Цена","Заказчик / источник","Ссылка","Фильтр"),"".join(cards))
    return content


def _official(x,law,number):
    pattern=(r"https://zakupki\.gov\.ru/epz/order/notice/(?:ea20|ok20)/view/common-info\.html\?regNumber="+re.escape(number)
             if law=="44-ФЗ" else r"https://zakupki\.gov\.ru/epz/order/notice/notice223/common-info\.html\?regNumber="+re.escape(number))
    req(type(x) is str and re.fullmatch(pattern,x) is not None);return x


def _copy_url(x):
    req(type(x) is str and len(x)<=700 and re.fullmatch(r"https://[a-z0-9.-]+/[A-Za-z0-9_/-]+",x) is not None)
    p=urlsplit(x)
    req(p.scheme=="https" and p.netloc in {"tenderdata.net","sprosradar.ru","b2b.house","rostender.info"} and not p.query and not p.fragment)
    return x


def _manual(value,now):
    base={"schema","scope","market_coverage","observed_at","dtr_confirmed","eligibility_checked","official_card_checked","candidates"}
    req(type(value) is dict and set(value) in (base,base|{"selection","parent_sha256"})
        and value["schema"]=="arvectum.tender.manual-public-copy-candidates/1"
        and value["scope"]=="ARVECTUM_MANUAL_PUBLIC_COPY_NOT_DTR" and value["market_coverage"]=="NONE_CLAIMED")
    req(all(value[k] is False for k in ("dtr_confirmed","eligibility_checked","official_card_checked")))
    observed=_utc(value["observed_at"],now);rows=value["candidates"];req(type(rows) is list and len(rows)<=20)
    if "selection" in value:
        req(value["selection"]=="OWNER_SELECTED_TEMPORARY_CONTROL_ROWS" and _hex(value["parent_sha256"]) and len(rows)==2)
    out=[];ids=set()
    for r in rows:
        required={"buyer","copy_url","currency","deadline","law","official_url","price_decimal","registry_number","title"}
        req(type(r) is dict and set(r) in (required,required|{"deadline_copy_url"}))
        law={"44-FZ":"44-ФЗ","223-FZ":"223-ФЗ","44-ФЗ":"44-ФЗ","223-ФЗ":"223-ФЗ"}.get(r["law"]);number=r["registry_number"]
        req(law in ("44-ФЗ","223-ФЗ") and type(number) is str
            and re.fullmatch(r"[0-9]{%d}"%(19 if law=="44-ФЗ" else 11),number) and number not in ids)
        ids.add(number)
        title,buyer=(_text(r[k]) for k in ("title","buyer"))
        price=r["price_decimal"];req(type(price) is str and re.fullmatch(r"[0-9]{1,12}\.[0-9]{2}",price) and r["currency"]=="RUB")
        deadline=_clock(r["deadline"])
        official=_official(r["official_url"],law,number);copy=_copy_url(r["copy_url"])
        if "deadline_copy_url" in r:_copy_url(r["deadline_copy_url"])
        if deadline>now:
            out.append((title,buyer,format(Decimal(price),",.2f").replace(","," ")+" ₽",_fmt(deadline),law,official,copy))
    return out,observed


def _manual_html(value,now):
    try:rows,at=_manual(value,now)
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):return ""
    if not rows:return ""
    out=[]
    for title,buyer,price,deadline,law,official,copy in rows:
        out.append('<tr><th scope="row">'+esc(title)+'</th><td>'+esc(buyer)+'</td><td>'+esc(price)+
                   '</td><td>'+esc(deadline)+'</td><td>'+esc(law)+'</td><td><a href="'+esc(official)+'" rel="noopener noreferrer">Карточка ЕИС</a> · <a href="'+esc(copy)+'" rel="noopener noreferrer">Копия</a></td><td>Ручной кандидат; не DTR, условия не проверены</td></tr>')
    return ('<h3>Ручные контрольные примеры (не DTR)</h3><p class="amc-tender-warning">Найдены в копиях извещений '+esc(_fmt(at))+
        '. Сроки и цены приведены по датированным копиям. Официальные карточки и условия участия не перепроверены. Не считать автоматической выдачей.</p>'+
        _table(("Закупка","Заказчик","НМЦ","Срок подачи","Закон","Ссылка","Фильтр"),"".join(out)))


_MOBILE_FIELDS={"Заказчик":"buyer","Заказчик / источник":"buyer","НМЦ":"price","Цена":"price",
                "Срок подачи":"deadline","Срок":"deadline","Закон":"law",
                "Официальная ссылка":"link","Ссылка":"link","Фильтр":"filter"}


def _table(head,rows):
    """Keep the desktop table and duplicate only column labels for mobile cards.

    Row strings are generated by the trusted renderers above/below, with all
    source text escaped. Do not parse or modify any source values or links.
    """
    require_labels=tuple(_MOBILE_FIELDS[x] for x in head[1:])
    def row(m):
        inner=m.group(1)
        if re.fullmatch(r'<td colspan="[0-9]+">.*?</td>',inner,flags=re.S):
            return '<tr role="row">'+inner.replace('<td colspan=','<td role="cell" colspan=',1)+'</tr>'
        i=0
        def cell(match):
            nonlocal i
            req(i<len(require_labels));field=require_labels[i];caption=head[i+1];i+=1
            return ('<td role="cell" data-amc-field="'+field+'"><span class="amc-mobile-label" aria-hidden="true">'+esc(caption)+
                    '</span><span class="amc-cell-value">'+match.group(1)+'</span></td>')
        out=re.sub(r'<td>(.*?)</td>',cell,inner,flags=re.S)
        req(i==len(require_labels) and out.count('<th scope="row">')==1)
        out=out.replace('<th scope="row">','<th scope="row" role="rowheader">',1)
        return '<tr role="row">'+out+'</tr>'
    rendered=re.sub(r'<tr>(.*?)</tr>',row,rows,flags=re.S)
    return ('<div class="amc-tender-scroll"><table class="amc-tender-table" role="table"><thead role="rowgroup"><tr role="row">'+
            ''.join('<th scope="col" role="columnheader">'+esc(x)+'</th>' for x in head)+
            '</tr></thead><tbody role="rowgroup">'+rendered+'</tbody></table></div>')


def _geh_html(value,now):
    """Separate verified GEH source slice, never an eligibility/market claim."""
    from tools.company_mc_owner_geh_shortlist import validate_geh_shortlist,RECOVERED,AGE,utc
    try:v=validate_geh_shortlist(value,now)
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
        return '<p class="amc-tender-warning">Подтверждённая подборка ГЭХ не предоставлена.</p>'
    if v["publication_state"]!="ADMITTED":
        return '<p class="amc-tender-warning">'+esc("Новая публикация ГЭХ не подтверждена. Последний проверенный отчёт "+_fmt(utc(v["generated_at_utc"]))+"; историческая подборка скрыта до подтверждения нового отчёта.")+'</p>'
    out=[];research=[];expired=0;stale=0
    for r in v["rows"]:
        if utc(r["deadline_utc"])<=now:expired+=1;continue
        if now-utc(r["observed_at_utc"])>AGE:stale+=1;continue
        buyer=esc(r["buyer_as_published"] or "Не опубликован")
        if r["organizer_as_published"]:buyer+="<br>Организатор: "+esc(r["organizer_as_published"])
        label="Запрос цен · исследование рынка; не тендер" if r["evidence_status"]=="MARKET_RESEARCH_ONLY" else "Карточка публичного реестра; перепроверить статус"
        label+=". Наблюдение "+_fmt(utc(r["observed_at_utc"]))+"."
        title=esc(r["title"])
        if r["procurement_number_as_published"]:title+="<br>№ "+esc(r["procurement_number_as_published"])
        row=('<tr><th scope="row">'+title+'</th><td>'+buyer+'</td><td>'+
            esc(r["price_as_published"] or "Не опубликована")+'</td><td>'+esc(_fmt(utc(r["deadline_utc"])))+
            '</td><td><a href="'+esc(r["first_party_source_url"])+'" rel="noopener noreferrer">Карточка ЭТП ГПБ</a></td><td>'+esc(label)+'</td></tr>')
        (research if r["evidence_status"]=="MARKET_RESEARCH_ONLY" else out).append(row)
    generated=_fmt(utc(v["generated_at_utc"]));c=v["counts"]
    msg=("В подтверждённом исходном срезе на дату отчёта "+generated+": "+
         str(c["matching_unexpired"])+" тематических совпадений; исходная подборка "+str(len(v["rows"]))+
         ". Отображено "+str(len(out))+" карточек и "+str(len(research))+" запросов цен. "+
         "Охват рынка, условия и право участия, текущий статус не подтверждены.")
    if v["capture_status"]==RECOVERED:msg+=" Восстановлена проверенная запись прежнего среза; нового сбора это не означает."
    if expired:msg+=" Истекло по указанным срокам: "+str(expired)+"."
    if stale:msg+=" Снимок старше 36 часов: "+str(stale)+" не показано."
    header=("Закупка","Заказчик / источник","Цена","Срок","Официальная ссылка","Фильтр")
    empty='<p class="amc-tender-warning">Нет отображаемых карточек подтверждённой подборки. Это не означает отсутствие закупок на рынке.</p>'
    return ('<p class="amc-tender-warning">'+esc(msg)+'</p>'+
        (_table(header,"".join(out)) if out else empty)+
        ('<h4>Запросы цен · отдельно</h4>'+_table(header,"".join(research)) if research else ""))


def _combined(value,now):
    req(type(value) is dict and set(value)=={"schema","sionika"} and value["schema"]=="tender.owner-status-input/1")
    root=value["sionika"];req(type(root) is dict and set(root)<={"source","last_attempt","last_success"}
        and root.get("source")=="SIONIKA_GEH_SIBUR_COMMERCIAL_WATCH")
    row=root.get("last_attempt")
    if row is None:return "Комбинированная попытка СИБУР/ГЭХ не подтверждена."
    base={"source_schema","status","run_id"}
    req(type(row) is dict and row.get("status") in ("blocked","in_progress","completed")
        and row.get("source_schema")=="UNVERSIONED_RECEIPT" and type(row.get("run_id")) is str
        and re.fullmatch("[0-9]{8}T[0-9]{12}Z",row["run_id"]))
    state=row["status"]
    if state=="blocked":
        req(set(row)==base|{"started_at","finished_at"})
        start=_utc(row["started_at"],now);when=_utc(row["finished_at"],now);req(start<=when)
        return "Комбинированная попытка СИБУР/ГЭХ заблокирована, "+_fmt(when)+"."
    stamp="started_at" if state=="in_progress" else "completed_at"
    optional={"sibur_relevant","geh_relevant"} if state=="completed" else set()
    req(base|{stamp}<=set(row)<=base|{stamp}|optional)
    for key in set(row)&optional:_count(row[key])
    when=_utc(row[stamp],now)
    return "Комбинированная попытка СИБУР/ГЭХ: "+("начата" if state=="in_progress" else "записано завершение")+", "+_fmt(when)+". Полнота не подтверждена."


_ATTEMPT_TEXT={
    "PASS":"обработка завершилась","NO_WORK":"нет новых доступных срезов",
    "DAILY_TICK_CAP":"пауза до следующего дня","PAUSE_RESOURCE":"пауза по ресурсам",
    "PAUSED":"приостановлено","HOLD":"требуется проверка",
    "HOLD_SOURCE_REVIEW":"источник требует проверки",
    "STOPPED_OWNER_OR_REVIEW":"остановлено или требует проверки",
    "PILOT_EXPIRED":"срок пилота истёк",
    "HOLD_PREVIOUS_INCOMPLETE_TICK":"предыдущая попытка неполная",
    "HOLD_CLOCK_OR_RECEIPT":"проверка часов или записи",
    "HOLD_INPUT_OR_EVIDENCE":"входные данные требуют проверки",
}


def _archive_operator_status(v,now,shadow):
    profiles=v["profile_coverage"]["profiles"]
    slices=[("44-ФЗ" if x["law"]=="44fz" else "223-ФЗ")+": "
            +str(x["verified_cells"])+"/"+str(x["planned_cells"])
            for x in profiles.values() if x["planned_cells"]]
    regions=sorted({x["slice"].split("-")[4] for x in v["source_cells"]})
    archive_at=_clock(v["observed_at_utc"])
    age=" · старше суток" if now-archive_at>timedelta(days=1) else ""
    a=shadow["attempt"] if shadow is not None else None
    attempt="Последняя попытка публикации архивного среза не подтверждена."
    if a is not None and a["read_state"]=="OBSERVED":
        at=_clock(a["observed_at_utc"])
        attempt="Последняя попытка публикации архивного среза "+_fmt(at)+": "+_ATTEMPT_TEXT[a["status"]]+"."
        if now-at>timedelta(minutes=30):attempt+=" Более свежих сведений о публикации архивного среза нет."
    return ('<div class="amc-tender-status"><p><strong>Рынок проверен не полностью.</strong> '
        'Срез: '+esc(_fmt(archive_at)+age)+'.</p><p>'+
        esc(("Регионы в плане: "+", ".join(regions)+". ") if regions else "")+
        esc(("Проверено в плане · "+" · ".join(slices)+". ") if slices else "")+
        esc(attempt)+'</p></div>')


_DTR_REVIEW_TEXT={
    "METHOD_UNCONFIRMED":"способ закупки",
    "PUBLICATION_UNCONFIRMED":"дата публикации",
    "BUYER_UNCONFIRMED":"заказчик",
    "DEADLINE_UNCONFIRMED":"срок подачи",
    "DEADLINE_CHRONOLOGY_UNCONFIRMED":"противоречие в датах",
    "PRICE_UNCONFIRMED":"начальная цена",
    "OFFICIAL_LINK_UNCONFIRMED":"официальная ссылка",
}


def _daily_preview(v,rows,now):
    # Read-only preview inside AMC; no send, no alert, no plan-completeness claim.
    p='<details class="amc-tender-preview"><summary>Предпросмотр закупочной сводки</summary>'
    if not any(x["verified_cells"] for x in v["profile_coverage"]["profiles"].values()):
        return p+'<p>Нет подтверждённого объёма. Число кандидатов и сроки неизвестны.</p></details>'
    visible=[r for r,_ in rows]
    new=sum(r["published_utc"] is not None and _clock(r["published_utc"]).astimezone(MSK).date()==now.astimezone(MSK).date()
            for r in visible)
    review=sum(r["state"]=="NEEDS_REVIEW" for r in visible)
    upcoming=sorted(((d,r) for r,d in rows if d is not None),
                    key=lambda item:(item[0],item[1]["law"],item[1]["registry_number"]))[:3]
    items=[]
    for d,r in upcoming:
        name=esc(r["title"])
        items.append('<li>'+esc(_fmt(d))+' · '+name+('</li>' if r["state"]!="NEEDS_REVIEW" else ' · нужна проверка</li>'))
    return p+('<p>Только этот датированный срез. Карточек с датой публикации сегодня: '
        +str(new)+'. Требуют проверки данных: '+str(review)+'.</p>'+
        ('<p>Ближайшие известные сроки из извещений:</p><ol>'+''.join(items)+'</ol>' if items else
         '<p>Ближайшие сроки в этом срезе не подтверждены.</p>')+
        '<p>Статусы подачи, решения и результаты смотрите в реестре участия. '
        'Не является отправленным уведомлением или проверкой текущего статуса ЕИС.</p></details>')


@dataclass(frozen=True)
class DTRTableFilter:
    query:str=""
    law:str=""
    max_price:Decimal|None=None

    def matches(self,row):
        q=self.query.casefold()
        if q and not any(q in (row[k] or "").casefold() for k in ("title","registry_number")):
            return False
        if self.law and row["law"]!=self.law:return False
        return self.max_price is None or (row["price_rub"] is not None and Decimal(row["price_rub"])<=self.max_price)


def parse_dtr_filter(raw):
    """Only a bounded local view of the verified dated shortlist."""
    req(type(raw) is str and len(raw.encode())<=2048 and not re.search(r"%(?![0-9A-Fa-f]{2})",raw))
    pairs=parse_qsl(raw,keep_blank_values=True,strict_parsing=True,max_num_fields=3,encoding="utf-8",errors="strict")
    data=dict(pairs)
    req(len(data)==len(pairs) and set(data)<={"dtr_q","dtr_law","dtr_max_price"})
    query=data.get("dtr_q","")
    req(len(query.encode())<=180 and all(c.isprintable() for c in query))
    law=data.get("dtr_law","");req(law in ("","44fz","223fz"))
    price=data.get("dtr_max_price","").replace(",",".")
    req(not price or re.fullmatch(r"[0-9]{1,13}(?:\.[0-9]{1,2})?",price))
    return DTRTableFilter(query.strip(),law,Decimal(price) if price else None)


def _dated_filter_controls(filters,matched,total):
    req(type(filters) is DTRTableFilter and 0<=matched<=total)
    options="".join('<option value="'+code+'"'+(' selected' if filters.law==code else '')+'>'+name+'</option>'
                    for code,name in (("","Все"),("44fz","44-ФЗ"),("223fz","223-ФЗ")))
    price="" if filters.max_price is None else format(filters.max_price,"f")
    return ('<form class="amc-dated-filter" method="get" action="/#arvectum-tenders">'
            '<p><strong>Фильтр по последней датированной выгрузке</strong></p>'
            '<div class="amc-dated-fields"><label>Название / номер<input name="dtr_q" maxlength="180" value="'+esc(filters.query)+'"></label>'
            '<label>Закон<select name="dtr_law">'+options+'</select></label>'
            '<label>НМЦ до, ₽<input name="dtr_max_price" inputmode="decimal" placeholder="Без ограничения" value="'+esc(price)+'"></label>'
            '<button type="submit">Показать</button><a href="/#arvectum-tenders">Сбросить</a></div>'
            '<p>Показано '+str(matched)+' из '+str(total)+' карточек с неистёкшим или неизвестным сроком. '+
            ('Карточки без подтверждённой цены исключены при ограничении. ' if filters.max_price is not None else '')+
            'Только эта выгрузка, не весь рынок.</p></form>')


def _active_archive_html(value,now,shadow_status=None,*,show_archive_operator_status=True,filters=None):
    # An immutable source slice is never promoted into whole-market or live
    # legal-status confirmation. Known expired dates disappear, while unknown
    # deadlines/prices remain explicitly separate review rows.
    from tools.company_mc_dtr_active_shortlist import validate_projection
    v=validate_projection(value,now)
    stamp=_fmt(_clock(v["observed_at_utc"]))
    shown=[];review=[];eligible=[];expired=0
    for r in v["rows"]:
        expiry=_clock(r["deadline_utc"]) if r["deadline_utc"] is not None else None
        if expiry is not None and expiry<=now:
            expired+=1;continue
        eligible.append((r,expiry))
        if filters is not None and not filters.matches(r):continue
        price=format(Decimal(r["price_rub"]),",.2f").replace(","," ")+" ₽" if r["price_rub"] is not None else "Не подтверждена"
        link='<a href="'+esc(r["official_url"])+'" rel="noopener noreferrer">Карточка ЕИС</a>' if r["official_url"] is not None else "Не подтверждена"
        desc=("Релевантна DTR. Проверить условия участия и текущий статус."
              if r["state"]=="OBSERVED_CANDIDATE" else "Сверить: "+
              ", ".join(_DTR_REVIEW_TEXT[k] for k in r["review_reasons"])+". Допуск не подтверждён.")
        law="44-ФЗ" if r["law"]=="44fz" else "223-ФЗ"
        row='<tr><th scope="row">'+esc(r["title"])+'</th><td>'+esc(r["buyer"] or "Не подтверждён")+'</td><td>'+esc(price)+'</td><td>'+esc(_fmt(expiry) if expiry is not None else "Не подтверждён")+'</td><td>'+law+'</td><td>'+link+'</td><td>'+esc(desc)+'</td></tr>'
        (shown if r["state"]=="OBSERVED_CANDIDATE" else review).append(row)
    head=("Закупка","Заказчик","НМЦ","Срок подачи","Закон","Официальная ссылка","Фильтр")
    if shadow_status is None:
        summary='<p class="amc-tender-warning">Срез архива ЕИС от '+esc(stamp)+'. Автоматическое сопоставление DTR, НМЦ до 2 млн ₽. Сроки из архивных извещений, текущий юридический статус и допуск не проверены. Это не полная выдача рынка.</p>'
    else:
        attempt=shadow_status["attempt"]
        current_unconfirmed=(shadow_status["state"]=="UNAVAILABLE" or attempt["read_state"]=="UNAVAILABLE"
              or attempt["status"] not in ("PASS","NO_WORK") or attempt["relation"]!="AT_OR_AFTER_PUBLICATION"
              or (attempt["observed_at_utc"] is not None and now-_clock(attempt["observed_at_utc"])>timedelta(minutes=30)))
        prefix=("Последняя подтверждённая подборка DTR; новая выгрузка не подтверждена. "
                if current_unconfirmed else "Последняя подтверждённая подборка DTR по архивным извещениям. ")
        summary='<p class="amc-tender-warning">'+esc(prefix+"Последняя оценка: "+stamp+". НМЦ до 2 млн ₽; сроки по извещениям. Текущий статус и допуск не проверены.")+'</p>'
    verified=sum(q["verified_cells"] for q in v["profile_coverage"]["profiles"].values())
    empty=("В подтверждённых срезах нет открытых отобранных карточек; это не означает отсутствие закупок."
           if verified else "Ни один запланированный срез не подтверждён; подборка неизвестна.")
    if filters is not None and (filters.query or filters.law or filters.max_price is not None) and eligible:
        empty="В выбранном фильтре нет отобранных карточек. Это не означает отсутствие закупок."
    body=_table(head,"".join(shown) if shown else '<tr><td colspan="7">'+esc(empty)+'</td></tr>')
    if review:body+='<h4>Отдельно: требуется проверка данных</h4>'+_table(head,"".join(review))
    coverage=[]
    for profile,row in v["profile_coverage"]["profiles"].items():
        label="44-ФЗ" if row["law"]=="44fz" else "223-ФЗ"
        n=v["observed_counts"][profile]
        t=label+": архивных срезов "+str(row["verified_cells"])+"/"+str(row["planned_cells"])+". "
        if row["state"]=="OBSERVED_SCOPE_ONLY":
            t+="В проверенном объёме "+str(row["counts"]["screened"])+" извещений; на дату среза отобрано "+str(n["observed"])+", требуют проверки "+str(n["needs_review"])+"."
        else:
            t+="Охват неполный; общий итог неизвестен. Подтверждённые источником карточки на дату среза: "+str(n["observed"])+", для проверки "+str(n["needs_review"])+"."
            if row["revision_holds"]:t+=" Не разрешены версии извещений: "+str(row["revision_holds"])+"."
        coverage.append(t)
    if expired:coverage.append("Не показаны карточки с истёкшим указанным сроком: "+str(expired)+".")
    controls=_dated_filter_controls(filters,len(shown)+len(review),len(eligible)) if filters is not None and verified else ""
    return (_archive_operator_status(v,now,shadow_status) if show_archive_operator_status else "")+_daily_preview(v,eligible,now)+summary+controls+body," ".join(coverage)


def _shadow_diagnostic(v,archive,now):
    from tools.company_mc_dtr_shadow_pointer import validate_display_archive
    status=validate_display_archive(v,archive,now)
    req(archive is not None)
    a=status["attempt"];q=status["latest"]
    text="Новая автоматическая выгрузка не подтверждена." if q is None else (
       "Подтверждена публикация "+_fmt(_clock(q["publication_utc"]))+
       "; ограниченный план регионов 77 / 78, закрыто по "+q["closed_through"]+". ")
    if q is not None:
        if q["closed_through"]<q["scope_first_day"]:
            text+="Новые даты пилота ещё не закрыты; показаны более ранние архивные срезы. "
        elif q["current_plan_cell_states"].get("NOT_DUE",0)>0:
            text+="Часть запланированных дат ещё не закрыта. "
        states=q["current_plan_cell_states"]
        text+="Проверенные ячейки плана: "+str(states.get("VERIFIED",0))+" из "+str(sum(states.values()))+". "
    days=sorted({x["slice"].split("-",1)[1][:10] for x in archive["source_cells"] if x["status"]=="VERIFIED"})
    if days:text+="Даты подтверждённых архивных срезов: "+", ".join(days)+". "
    if a["read_state"]=="OBSERVED":
        text+="Последняя опубликованная попытка: "+_ATTEMPT_TEXT.get(a["status"],"состояние не подтверждено")+" "+_fmt(_clock(a["observed_at_utc"]))+"."
        if now-_clock(a["observed_at_utc"])>timedelta(minutes=30):text+=" Более 30 минут назад; новое состояние запуска не подтверждено."
    else:text+="Запись опубликованной попытки не подтверждена."
    return status,text+" Это не общая выдача рынка."


def _finite_operator_summary(coverage,archive,stamp,observed,now):
    # Group progress and the wider archived shortlist are distinct scopes.
    # An old observation is always dated, never a live run/market claim.
    verified,pending,missing=(coverage[k] for k in ("verified","pending","missing"))
    if not observed:
        headline="Последний датированный архивный охват; новый результат не подтверждён"
        context="Показатели на дату среза"
    elif verified==16:
        headline="Проверены все 16 групп ограниченного архивного плана"
        context="Последнее подтверждённое наблюдение"
    else:
        headline="Архивный поиск: охват неполный"
        context="Последнее подтверждённое наблюдение"
    counts={"OBSERVED_CANDIDATE":0,"NEEDS_REVIEW":0}
    for row in archive["rows"]:
        expiry=_clock(row["deadline_utc"]) if row["deadline_utc"] is not None else None
        if expiry is None or expiry>now:counts[row["state"]]+=1
    archived_verified=sum(v["verified_cells"] for v in archive["profile_coverage"]["profiles"].values())
    candidate_text=('Подборка из всей подтверждённой архивной истории: <strong>'+str(counts["OBSERVED_CANDIDATE"])+
        ' отобрано, '+str(counts["NEEDS_REVIEW"])+ ' требуют проверки.</strong> По указанным срокам; текущий юридический статус не проверен.'
        if archived_verified else 'Подборка неизвестна: подтверждённых архивных срезов нет. Это не означает отсутствие закупок.')
    return ('<section class="amc-finite-overview" aria-label="Архивный охват DTR" data-amc-finite-observation="'+
        ('recent' if observed else 'dated')+'"><h4>'+esc(headline)+'</h4><p class="amc-finite-date">'+esc(context+': '+stamp+'. Не весь рынок.')+'</p>'+
        '<dl class="amc-finite-grid"><div><dt>Проверено</dt><dd>'+str(verified)+('/16 групп')+'</dd></div>'+
        '<div><dt>В обработке'+('' if observed else ' на дату среза')+'</dt><dd>'+str(pending)+'</dd></div>'+
        '<div><dt>Без подтверждения</dt><dd>'+str(missing)+'</dd></div></dl>'+
        '<p class="amc-finite-candidates">'+candidate_text+'</p></section>')


def render_tender_sections(*,dtr_receipt=None,sibur_shortlist=None,soap_scope=None,arvectum_manual=None,sionika_combined=None,dtr_active_export=None,dtr_shadow_status=None,geh_shortlist=None,dtr_partial_attempt=None,dtr_finite=None,dtr_filters=None,now):
    """Pure parent view. No collector, network, eligibility, or market inference."""
    req(type(now) is datetime and now.utcoffset() is not None)
    now=now.astimezone(timezone.utc)
    filters=DTRTableFilter() if dtr_filters is None else dtr_filters
    req(type(filters) is DTRTableFilter)
    # No actionable DTR rows have been admitted. Never convert technical stored
    # row counts or manually discovered controls to automatic shortlist rows.
    # Only the independently admitted narrow SOAP evidence licenses "partially
    # restored"; an absent or malformed source remains plain unknown.
    try:
        soap=_soap(soap_scope,now)
        note="Поиск восстановлен частично, выдача пока неполная. "
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
        soap="Ограниченная SOAP-проверка не подтверждена."
        note="Актуальная автоматическая выдача не подтверждена. "
    auto=('<details class="amc-tender-preview"><summary>Предпросмотр закупочной сводки</summary><p>Подтверждённая выгрузка недоступна; число кандидатов и сроки неизвестны.</p></details>'+_table(("Закупка","Заказчик","НМЦ","Срок подачи","Закон","Официальная ссылка","Фильтр"),
        '<tr><td colspan="7">'+esc(note+"Подтверждённые автоматические карточки не получены; это не означает отсутствие закупок.")+'</td></tr>'))
    active_diagnostic=None;shadow_diagnostic=None;shadow=None;legacy_available=False;finite_active=False;finite_diagnostic=None
    if dtr_shadow_status is not None:
        try:shadow,shadow_diagnostic=_shadow_diagnostic(dtr_shadow_status,dtr_active_export,now)
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
            shadow_diagnostic="Публикация нового источника не подтверждена."
    if dtr_active_export is not None:
        try:
            auto,active_diagnostic=_active_archive_html(dtr_active_export,now,shadow,filters=filters if dtr_finite is None else None);legacy_available=True
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
            active_diagnostic="Срез архива не подтверждён."
    if dtr_finite is not None:
        try:
            req(type(dtr_finite) is dict and dtr_finite["state"] in ("OBSERVED","DATED_ONLY"))
            c=dtr_finite["coverage"]
            req(set(c)=={"verified","pending","missing","documents"} and all(type(x) is int and x>=0 for x in c.values()) and c["verified"]+c["pending"]+c["missing"]==16)
            stamp=_fmt(_clock(dtr_finite["observed_at_utc"]))
            req(_clock(dtr_finite["observed_at_utc"])<=now and dtr_finite["archive"]["observed_at_utc"]==dtr_finite["observed_at_utc"])
            observed=dtr_finite["state"]=="OBSERVED" and now-_clock(dtr_finite["observed_at_utc"])<=timedelta(minutes=45)
            main,diag=_active_archive_html(dtr_finite["archive"],now,show_archive_operator_status=False,filters=filters)
            overview=_finite_operator_summary(c,dtr_finite["archive"],stamp,observed,now)
            previous=('<details class="amc-tender-diagnostics"><summary>Предыдущий архивный срез</summary>'+auto+
                ('<p>'+esc(active_diagnostic)+'</p>' if active_diagnostic else "")+'</details>') if legacy_available else ""
            auto=overview+main+previous
            finite_active=True;finite_diagnostic=f"Обработано XML в ограниченном групповом плане: {c['documents']}. Это не количество закупок."
            active_diagnostic=diag
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
            if legacy_available:
                auto,active_diagnostic=_active_archive_html(dtr_active_export,now,shadow,filters=filters)
            fallback="Сохранён прежний датированный срез." if legacy_available else "Прежний подтверждённый срез недоступен."
            auto='<p class="amc-tender-status">Текущий групповой архивный поиск не подтверждён. '+fallback+'</p>'+auto
    dtr=_diagnostic(_dtr,dtr_receipt,now)
    partial=""
    if dtr_partial_attempt is not None:
        from tools.company_mc_dtr_partial_attempt import progress_text
        try:partial_text=progress_text(dtr_partial_attempt,dtr_active_export,now)
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError,RecursionError):
            partial_text="Частичная проверка архивов не подтверждена."
        partial='<p class="amc-tender-status"><strong>Проверка архивов:</strong> '+esc(partial_text)+'</p>'
    combined=_diagnostic(_combined,sionika_combined,now)
    run_status='<p class="amc-tender-status"><strong>Состояние запусков DTR:</strong> '+esc(dtr)+'</p>'
    run_diagnostics=(run_status+partial+'<p>'+esc(finite_diagnostic)+'</p>') if finite_active else ""
    operator_status="" if finite_active else run_status+partial
    style=('<style>.amc-tender-scroll{overflow-x:auto;width:100%;border:1px solid #dbe5e5;border-radius:9px}'
      '.amc-tender-table{width:100%;min-width:730px;border-collapse:collapse;text-align:left}'
      '.amc-tender-table th,.amc-tender-table td{padding:10px;border-bottom:1px solid #e4e9ed;vertical-align:top}'
      '.amc-tender-table thead{background:#eef5f4}.amc-tender-table th[scope=row]{min-width:220px}'
      '.amc-tender-warning{border-left:3px solid #b5843c;padding-left:10px}.amc-tender-diagnostics{color:#647381;margin-top:12px;font-size:.88rem}'
      '.amc-tender-diagnostics summary,.amc-tender-preview summary{cursor:pointer}'
      '.amc-tender-status{padding:.45rem .8rem;background:#fff5e4;border:1px solid #e9ca91;border-radius:9px;margin-bottom:.65rem}'
      '.amc-tender-preview{padding:.5rem .8rem;border:1px solid #dbe5e5;border-radius:9px;margin-bottom:.65rem}'
      '.amc-tender-preview li,.amc-tender-preview a{overflow-wrap:anywhere}'
      '.amc-dated-filter{border:1px solid #dbe5e5;border-radius:9px;padding:12px;margin-bottom:10px}'
      '.amc-dated-fields{display:flex;flex-wrap:wrap;align-items:end;gap:10px}.amc-dated-fields label{display:grid;gap:4px;flex:1 1 140px;min-width:0}'
      '.amc-dated-fields input,.amc-dated-fields select,.amc-dated-fields button{font:inherit;padding:8px;max-width:100%;box-sizing:border-box}.amc-dated-fields button{cursor:pointer}'
      '.amc-finite-overview{border:1px solid #c9d9db;background:#f6fafa;border-radius:10px;padding:14px;margin-bottom:14px}'
      '.amc-finite-overview h4{margin:0 0 6px;font-size:1.05rem;color:#254753}.amc-finite-date{margin:0;color:#52606b;font-size:.9rem}'
      '.amc-finite-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:12px 0}'
      '.amc-finite-grid>div{background:white;border:1px solid #dbe5e5;border-radius:8px;padding:8px;min-width:0}'
      '.amc-finite-grid dt{font-size:.82rem;color:#52606b;overflow-wrap:anywhere}.amc-finite-grid dd{margin:3px 0 0;font-size:1.3rem;font-weight:650;color:#254753}'
      '.amc-finite-candidates{margin:0;font-size:.9rem;line-height:1.5}'
      '.amc-mobile-label{display:none}'
      '@media(max-width:600px){'
      '.amc-tender-scroll{overflow:visible;border:0;border-radius:0}'
      '.amc-tender-table{display:block;width:100%;min-width:0}'
      '.amc-tender-table thead{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);clip-path:inset(50%);white-space:nowrap;border:0}'
      '.amc-tender-table tbody{display:grid;gap:10px}'
      '.amc-tender-table tbody tr{display:flex;flex-direction:column;border:1px solid #dbe5e5;border-radius:10px;overflow:hidden;background:white}'
      '.amc-tender-table tbody th[scope=row]{display:block;min-width:0;order:0;padding:12px;background:#eef5f4;font-size:1rem;overflow-wrap:anywhere}'
      '.amc-tender-table tbody td{display:grid;grid-template-columns:minmax(85px,33%) minmax(0,1fr);gap:8px;padding:9px 12px;align-items:start;order:6}'
      '.amc-tender-table tbody td[data-amc-field=deadline]{order:1}.amc-tender-table tbody td[data-amc-field=price]{order:2}'
      '.amc-tender-table tbody td[data-amc-field=link]{order:3}.amc-tender-table tbody td[data-amc-field=buyer]{order:4}'
      '.amc-tender-table tbody td[data-amc-field=law]{order:5}.amc-tender-table tbody td[data-amc-field=filter]{order:6;border-bottom:0}'
      '.amc-mobile-label{display:block;font-size:.82rem;font-weight:650;color:#647381}'
      '.amc-cell-value{display:block;min-width:0;overflow-wrap:anywhere;word-break:normal}'
      '.amc-tender-table tbody td[colspan]{display:block;order:0;border:0}'
      '}</style>')
    return (style+'<section id="arvectum-tenders"><h2>Закупки · Арвектум</h2><h3>Автоматическая выдача DTR</h3>'+operator_status+auto+
       _manual_html(arvectum_manual,now)+ '<details class="amc-tender-diagnostics"><summary>Состояние источников и диагностика</summary>'+run_diagnostics+'<p>'+esc(soap)+'</p>'+('<p>'+esc(active_diagnostic)+'</p>' if active_diagnostic else '')+('<p>'+esc(shadow_diagnostic)+'</p>' if shadow_diagnostic else '')+'</details></section>'+
       '<section id="sionika-tenders"><h2>Закупки · Сионика</h2><h3>СИБУР — отдельная подтверждённая подборка</h3>'+
       _sibur_html(sibur_shortlist,now)+'<h3>ГЭХ / ЭТП ГПБ — отдельная подтверждённая подборка</h3>'+_geh_html(geh_shortlist,now)+
       '<details class="amc-tender-diagnostics"><summary>Ограничения источников</summary><p>СИБУР и ГЭХ — независимые наблюдения. Полнота рынка и право участия не подтверждены; совокупное состояние не выводится из этих подборок.</p><p>'+esc(combined)+'</p></details></section>')
