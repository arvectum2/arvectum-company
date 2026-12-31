"""AMC-003 preview for TA's finite admitted read projection; no provider or DB."""
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timezone
from decimal import Decimal
from html import escape
import re
from typing import Protocol
from urllib.parse import parse_qsl, urlencode
from zoneinfo import ZoneInfo

from tools.company_mc_owner_registry_bridge import OwnerBinding

PATH = "/procurement-search"
MSK = ZoneInfo("Europe/Moscow")
LAWS = {"44fz":"44-ФЗ","223fz":"223-ФЗ","commercial":"Коммерческие","UNKNOWN":"Не установлен"}
GROUPS = {"laws":"Закон","purchase_methods":"Способ закупки","regions":"Регион из сохранённых сведений"}
TEXT = {"text":"Название или номер закупки","buyer":"Заказчик","buyer_inn":"ИНН заказчика","source":"Источник"}
UNKNOWN = {"law":"Закон","purchase_method":"Способ","region":"Регион","buyer":"Заказчик",
           "buyer_inn":"ИНН","price":"НМЦ","currency":"Валюта","deadline":"Срок"}
COVERAGE = {"FINITE_ADMITTED_PROJECTION":"Конечная допущенная выборка",
            "PARTIAL_ADMITTED_PROJECTION":"Допущенная выборка прочитана не полностью"}

class SearchError(ValueError):pass

def need(ok):
    if not ok:raise SearchError("unverified search input")

def txt(v, limit=256, required=False):
    need(type(v) is str and len(v.encode())<=limit and all(c.isprintable() for c in v)
         and (not required or bool(v.strip())))
    return v.strip()

def day(v):
    if not v:return None
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}",v) is not None)
    return date.fromisoformat(v)

def bound(v, upper=False):
    return None if v is None else datetime.combine(v,time.max if upper else time.min,MSK).astimezone(timezone.utc)

def money(v):
    if not v:return None
    need(re.fullmatch(r"[0-9]{1,13}(?:[.,][0-9]{1,2})?",v) is not None)
    return Decimal(v.replace(",","."))

def scalar_money(v):return "" if v is None else format(v,"f")

def instant(v):
    need(type(v) is datetime and v.tzinfo is not None and v.utcoffset() is not None)
    return v.astimezone(MSK).strftime("%d.%m.%Y %H:%M МСК")

@dataclass(frozen=True)
class SearchCatalog:
    laws:tuple[str,...]=()
    purchase_methods:tuple[str,...]=()
    regions:tuple[str,...]=()
    sources:tuple[str,...]=()
    currencies:tuple[str,...]=()

    def __post_init__(self):
        for key in GROUPS:
            a=getattr(self,key)
            need(type(a) is tuple and len(a)<=100 and all(txt(v,180,True)==v for v in a))
            need(len({v.casefold() for v in a})==len(a))
        need(set(self.laws)<=set(LAWS))
        # Suggestions for existing single-value filters, not new authority.
        for values in (self.sources,self.currencies):
            need(type(values) is tuple and len(values)<=5000
                 and all(txt(v,256,True)==v for v in values))
            need(len({v.casefold() for v in values})==len(values))
        need(all(re.fullmatch("[A-Z]{3}",v) for v in self.currencies))

@dataclass(frozen=True)
class CatalogQuery:
    laws:tuple[str,...]=()
    purchase_methods:tuple[str,...]=()
    regions:tuple[str,...]=()
    source:str|None=None
    buyer:str|None=None
    buyer_inn:str|None=None
    text:str|None=None
    currency:str|None=None
    price_from:Decimal|None=None
    price_to:Decimal|None=None
    deadline_from:datetime|None=None
    deadline_to:datetime|None=None
    unknown_fields:tuple[str,...]=()
    limit:int=50
    offset:int=0

def parse_query(raw,catalog):
    """Only typed filters; tenancy comes from the existing owner-bound port."""
    need(type(raw) is str and len(raw.encode())<=8192 and type(catalog) is SearchCatalog)
    need(not re.search(r"%(?![0-9A-Fa-f]{2})",raw))
    pairs=parse_qsl(raw,keep_blank_values=True,strict_parsing=True,max_num_fields=128,encoding="utf-8",errors="strict")
    grouped={}
    allowed=set(GROUPS)|set(TEXT)|{"currency","price_from","price_to","deadline_from","deadline_to","unknown_fields","offset"}
    for k,v in pairs:
        need(k in allowed)
        grouped.setdefault(k,[]).append(v)
    def one(k):
        a=grouped.get(k,[]);need(len(a)<=1)
        return a[0] if a else ""
    def multi(k,choices,maximum):
        a=grouped.get(k,[])
        need(len(a)<=maximum and len(set(a))==len(a) and set(a)<=set(choices))
        return tuple(a)
    vals={k:" ".join(txt(one(k)).split()) or None for k in TEXT}
    inn=vals["buyer_inn"]
    groups={k:multi(k,getattr(catalog,k),4 if k=="laws" else 50) for k in GROUPS}
    unknown=multi("unknown_fields",UNKNOWN,8)
    currency=one("currency").upper() or None
    need(currency is None or re.fullmatch(r"[A-Z]{3}",currency) is not None)
    low,high=money(one("price_from")),money(one("price_to"))
    need((low is None and high is None) or currency is not None)
    need(low is None or high is None or low<=high)
    start,end=day(one("deadline_from")),day(one("deadline_to"))
    need(start is None or end is None or start<=end)
    conflicts={"law":groups["laws"],"purchase_method":groups["purchase_methods"],"region":groups["regions"],
               "buyer":vals["buyer"],"buyer_inn":inn,"price":low is not None or high is not None,
               "currency":currency,"deadline":start is not None or end is not None}
    need(not any(conflicts[k] for k in unknown))
    off=one("offset") or "0";need(re.fullmatch(r"[0-9]{1,4}",off) is not None and int(off)<=5000)
    return CatalogQuery(**vals,**groups,currency=currency,price_from=low,price_to=high,
        deadline_from=bound(start),deadline_to=bound(end,True),unknown_fields=unknown,offset=int(off))

def params(q):
    out=[]
    for k in TEXT:
        if getattr(q,k):out.append((k,getattr(q,k)))
    for k in GROUPS:out.extend((k,v) for v in getattr(q,k))
    if q.currency:out.append(("currency",q.currency))
    for k in ("price_from","price_to"):
        if getattr(q,k) is not None:out.append((k,scalar_money(getattr(q,k))))
    for k in ("deadline_from","deadline_to"):
        if getattr(q,k) is not None:out.append((k,getattr(q,k).astimezone(MSK).date().isoformat()))
    out.extend(("unknown_fields",v) for v in q.unknown_fields)
    if q.offset:out.append(("offset",str(q.offset)))
    return out

def href(q):
    a=params(q);return PATH+("?" + urlencode(a) if a else "")

@dataclass(frozen=True)
class CatalogRow:
    id:str
    source:str
    external_id:str
    registry_number:str|None
    title:str
    law:str
    purchase_method:str|None
    region:str|None
    buyer:str|None
    buyer_inn:str|None
    price:Decimal|None
    currency:str|None
    deadline:datetime|None
    unknown_fields:tuple[str,...]
    value_basis:str="LEGACY_CURRENT_PROJECTION"

    def __post_init__(self):
        from uuid import UUID
        need(type(self.id) is str and str(UUID(self.id))==self.id)
        for v in (self.source,self.external_id):need(txt(v,256,True)==v)
        need(type(self.title) is str and len(self.title.encode())<=8192 and all(c.isprintable() or c in "\n\t" for c in self.title))
        for v in (self.registry_number,self.purchase_method,self.region,self.buyer,self.buyer_inn):
            if v is not None:need(txt(v,2048,True)==v)
        need(self.law in LAWS and self.value_basis=="LEGACY_CURRENT_PROJECTION")
        need(self.price is None or (type(self.price) is Decimal and self.price.is_finite() and 0<=self.price<=Decimal("1e15") and self.price.as_tuple().exponent>=-400))
        need(self.currency is None or type(self.currency) is str and re.fullmatch("[A-Z]{3}",self.currency))
        if self.deadline is not None:instant(self.deadline)
        need(type(self.unknown_fields) is tuple and len(set(self.unknown_fields))==len(self.unknown_fields) and set(self.unknown_fields)<=set(UNKNOWN))
        need(set(self.unknown_fields)=={k for k in UNKNOWN if getattr(self,k) is None or k=="law" and self.law=="UNKNOWN"})

@dataclass(frozen=True)
class CatalogPage:
    # AMC binding/query echo comes from the trusted embedding adapter.
    binding:OwnerBinding
    query:CatalogQuery
    rows:tuple[CatalogRow,...]
    scope_count:int
    read_count:int
    missing_count:int
    matched_count:int
    coverage_state:str
    market_coverage:str
    unknown_counts:dict[str,int]
    facets:dict[str,dict[str,int]]
    offset:int
    limit:int
    has_more:bool

    def __post_init__(self):
        need(type(self.binding) is OwnerBinding and type(self.query) is CatalogQuery)
        for x in (self.scope_count,self.read_count,self.missing_count,self.matched_count,self.offset,self.limit):
            need(type(x) is int and x>=0)
        need(self.read_count+self.missing_count==self.scope_count and self.matched_count<=self.read_count and self.scope_count<=5000)
        need(self.coverage_state in COVERAGE and self.market_coverage=="UNKNOWN")
        need((self.missing_count==0)==(self.coverage_state=="FINITE_ADMITTED_PROJECTION"))
        need(self.offset==self.query.offset and self.limit==self.query.limit and type(self.has_more) is bool)
        need(type(self.rows) is tuple and all(type(x) is CatalogRow for x in self.rows)
             and len(self.rows)==min(self.limit,max(0,self.matched_count-self.offset)))
        need(len({x.id for x in self.rows})==len(self.rows) and [x.id for x in self.rows]==sorted(x.id for x in self.rows))
        need(self.has_more==(self.offset+len(self.rows)<self.matched_count))
        need(type(self.unknown_counts) is dict and set(self.unknown_counts)==set(UNKNOWN))
        need(type(self.facets) is dict and set(self.facets)=={"law","purchase_method","region","source","currency"})
        for count in self.unknown_counts.values():need(type(count) is int and 0<=count<=self.matched_count)
        unseen=self.matched_count-len(self.rows)
        for name,count in self.unknown_counts.items():
            visible_unknown=sum(name in row.unknown_fields for row in self.rows)
            need(visible_unknown<=count<=visible_unknown+unseen)
        for name,values in self.facets.items():
            need(type(values) is dict and len(values)<=5000)
            folded={}
            for label,count in values.items():
                need(txt(label,512,True)==label and type(count) is int and 0<count<=self.matched_count)
                if name=="law":need(label in LAWS and label!="UNKNOWN")
                if name=="currency":need(re.fullmatch("[A-Z]{3}",label) is not None)
                # TA groups exact labels by casefold, choosing the lexical minimum.
                # Do not re-normalize native labels or recompute domain matches.
                key=label.casefold()
                need(key not in folded)
                folded[key]=(label,count)
            need(sum(values.values())+self.unknown_counts.get(name,0)==self.matched_count)
            visible={}
            for row in self.rows:
                label=getattr(row,name)
                if label is None or name=="law" and label=="UNKNOWN":continue
                key=label.casefold()
                prior,n=visible.get(key,(label,0))
                visible[key]=(min(prior,label),n+1)
            for key,(label,count) in visible.items():
                need(key in folded)
                representative,total=folded[key]
                need(count<=total and representative<=label)
                if total==count:need(representative==label)
            # With no unseen rows this also verifies every label and count exactly.

class SearchPort(Protocol):
    binding:OwnerBinding
    def catalog(self)->SearchCatalog:...
    def search(self,query:CatalogQuery)->CatalogPage:...

def verify_page(page,binding,query):
    need(type(page) is CatalogPage and page.binding==binding and page.query==query)
    # Revalidate mutable dictionaries from the producer before rendering.
    page.__post_init__()
    return page

def query_payload(q):
    """Exact JSON-compatible TA CatalogQuery shape, no owner/tenant supplied."""
    need(type(q) is CatalogQuery)
    d=asdict(q)
    for k in ("price_from","price_to"):
        if d[k] is not None:d[k]=scalar_money(d[k])
    for k in ("deadline_from","deadline_to"):
        if d[k] is not None:d[k]=d[k].isoformat()
    for k in ("laws","purchase_methods","regions","unknown_fields"):d[k]=list(d[k])
    return d

def page_from_wire(raw,binding,q):
    """Decode exact TA projection response; adapter owns authorization and echo."""
    keys=set(CatalogPage.__dataclass_fields__)-{"binding","query"}
    need(type(raw) is dict and set(raw)==keys and type(raw["rows"]) is list)
    need(len(raw["rows"])<=q.limit)
    rows=[]
    for item in raw["rows"]:
        need(type(item) is dict and set(item)==set(CatalogRow.__dataclass_fields__))
        d=dict(item)
        if d["price"] is not None:
            v=d["price"];need(type(v) is str and len(v)<=512)
            try:d["price"]=Decimal(v)
            except ArithmeticError:raise SearchError("invalid price") from None
        if d["deadline"] is not None:
            v=d["deadline"];need(type(v) is str and len(v)<=64 and "T" in v)
            d["deadline"]=datetime.fromisoformat(v.replace("Z","+00:00"))
        need(type(d["unknown_fields"]) is list)
        d["unknown_fields"]=tuple(d["unknown_fields"])
        rows.append(CatalogRow(**d))
    data=dict(raw);data["rows"]=tuple(rows)
    return CatalogPage(binding,q,**data)

def esc(v):return escape(str(v),quote=True)

def field(name,label,value="",kind="text",extra=""):
    return f'<label>{esc(label)}<input name="{name}" type="{kind}" value="{esc(value or "")}" {extra}></label>'

def suggested_field(name,caption,value,options,matched):
    """Suggest admitted native values without changing the typed text filter."""
    datalist=name+"-choices"
    # The parser canonicalizes whitespace; omit labels that cannot round trip.
    choices=tuple(v for v in options if " ".join(v.split())==v)
    labels={v.casefold():n for v,n in matched.items()}
    inner=[]
    for v in choices[:100]:
        n=labels.get(v.casefold())
        label=f"{v} (совпадений сейчас: {n})" if n is not None else v
        inner.append(f'<option value="{esc(v)}" label="{esc(label)}"></option>')
    hint=('<p class="muted">Показаны первые 100 вариантов; можно ввести точное значение.</p>'
          if len(choices)>100 else "")
    if not choices:hint='<p class="muted">Нет подтверждённых вариантов для подсказки.</p>'
    extra=f'list="{datalist}"'+(' maxlength="3"' if name=="currency" else "")
    return field(name,caption,value,extra=extra)+f'<datalist id="{datalist}">'+''.join(inner)+'</datalist>'+hint

def _chosen(q):
    first=replace(q,offset=0);chips=[]
    def chip(label,v):
        chips.append(f'<a class="chip" href="{esc(href(v))}" aria-label="Снять фильтр {esc(label)}">{esc(label)} ×</a>')
    for k,label in TEXT.items():
        if getattr(q,k):chip(label+": "+getattr(q,k),replace(first,**{k:None}))
    for k,label in GROUPS.items():
        for v in getattr(q,k):
            chip(label+": "+(LAWS[v] if k=="laws" else v),replace(first,**{k:tuple(x for x in getattr(q,k) if x!=v)}))
    if q.currency:chip("Валюта: "+q.currency,replace(first,currency=None,price_from=None,price_to=None))
    for k,label in (("price_from","НМЦ от"),("price_to","НМЦ до"),("deadline_from","Срок от"),("deadline_to","Срок до")):
        value=getattr(q,k)
        if value is not None:
            display=scalar_money(value) if k.startswith("price") else value.astimezone(MSK).date().isoformat()
            chip(label+": "+display,replace(first,**{k:None}))
    for v in q.unknown_fields:
        chip("Неизвестно: "+UNKNOWN[v],replace(first,unknown_fields=tuple(x for x in q.unknown_fields if x!=v)))
    return '<nav class="chips" aria-label="Активные фильтры">'+''.join(chips)+'</nav>' if chips else ""

STYLE='''<style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;color:#263443;margin:0;background:#f5f7fa}main{max-width:1440px;margin:auto;padding:20px}a{color:#126c83;text-underline-offset:3px}nav{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:16px}h1{margin:.2em 0}h2{font-size:1.2rem}.muted{color:#526476}.scope,.empty{padding:12px;border-radius:8px;background:#fff5d8}.grid{display:grid;grid-template-columns:minmax(245px,320px) minmax(0,1fr);gap:16px}.filters,.results{background:white;border:1px solid #dbe2e9;border-radius:12px;padding:16px;min-width:0}label{display:block;margin:.5em 0}input:not([type=checkbox]){display:block;width:100%;padding:8px;border:1px solid #aab7c2;border-radius:6px;font:inherit}input[type=checkbox]{margin-right:6px}fieldset{border:0;border-top:1px solid #e2e8ee;padding:8px 0;margin:.7em 0;min-width:0}legend{font-weight:600}.options{max-height:12rem;overflow:auto}.chip,.button,button{padding:7px 10px;border-radius:8px;background:#e3f4f5;display:inline-block;color:#125568;border:0;font:inherit;font-weight:600}button{cursor:pointer}.chips{gap:6px;margin:10px 0}.chips a{overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{text-align:left;vertical-align:top;padding:10px 6px;border-bottom:1px solid #e4e8ee;overflow-wrap:anywhere}td p{margin:.35em 0}a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid #0786aa;outline-offset:2px}
@media(max-width:980px){.grid{grid-template-columns:1fr}table,tbody,tr,td{display:block}thead{position:absolute;left:-10000px}tr{border:1px solid #dbe2e9;border-radius:8px;margin:10px 0;padding:10px}td{border:0;padding:4px 0}td:before{content:attr(data-label) ": ";font-weight:600;color:#526476}}@media(max-width:440px){main{padding:10px}.filters,.results{padding:12px}}
</style>'''

def render_page(page,q,catalog,*,registry_enabled=False):
    """Only render producer-supplied results; no local filtering or market claims."""
    def facet(k):
        options=getattr(catalog,k)
        inner=page.facets[{"laws":"law","purchase_methods":"purchase_method","regions":"region"}[k]]
        if not options:return f'<fieldset><legend>{esc(GROUPS[k])}</legend><p class="muted">Нет подтверждённых вариантов</p></fieldset>'
        return f'<fieldset><legend>{esc(GROUPS[k])}</legend><div class="options">'+''.join(
            f'<label><input type="checkbox" name="{k}" value="{esc(x)}"'+(' checked' if x in getattr(q,k) else '')+
            f'>{esc(LAWS[x] if k=="laws" else x)}'+(f' ({inner[x]})' if x in inner else '')+'</label>' for x in options)+'</div></fieldset>'
    def datum(v):return esc(v) if v is not None else '<span class="muted">Не установлено</span>'
    def row(r):
        price=esc(scalar_money(r.price))+" "+datum(r.currency) if r.price is not None else 'НМЦ не установлена'
        cells=(("Закупка",'<strong>'+datum(r.title or None)+'</strong><p>№ '+datum(r.registry_number)+' · '+esc(r.source)+' / '+esc(r.external_id)+'</p>'),
            ("Заказчик",datum(r.buyer)+'<br>'+datum(r.buyer_inn)),("Закон / способ",esc(LAWS[r.law])+'<br>'+datum(r.purchase_method)),
            ("Регион",datum(r.region)),("НМЦ",price),("Срок / статус",(esc(instant(r.deadline)) if r.deadline is not None else 'Срок не установлен')+'<br><span class="muted">Статус не подтверждён</span>'),
            ("Источник",'Ссылка пока не выдаётся'))
        return '<tr>'+''.join(f'<td data-label="{k}">{v}</td>' for k,v in cells)+'</tr>'
    evidence=COVERAGE[page.coverage_state]+f': прочитано {page.read_count} из {page.scope_count} допущенных записей; недоступно {page.missing_count}. Охват рынка неизвестен.'
    results=('<table><thead><tr>'+''.join(f'<th scope="col">{h}</th>' for h in ("Закупка","Заказчик","Закон / способ","Регион","НМЦ","Срок / статус","Источник"))+'</tr></thead><tbody>'+''.join(row(r) for r in page.rows)+'</tbody></table>' if page.rows else
             '<p class="empty">На этой странице нет полученных совпадений. Это не означает отсутствие закупок на рынке. Измените фильтры или проверьте охват.</p>')
    pager=''
    if page.has_more and q.offset+q.limit<=5000:pager+='<a class="button" href="'+esc(href(replace(q,offset=q.offset+q.limit)))+'">Следующая страница</a>'
    if q.offset:pager+=' <a href="'+esc(href(replace(q,offset=max(0,q.offset-q.limit))))+'">Предыдущая страница</a>'
    if page.has_more and q.offset+q.limit>5000:pager+=' <p class="muted">Уточните фильтры: достигнут предел пагинации.</p>'
    text_fields=''.join(field(k,v,getattr(q,k)) for k,v in TEXT.items() if k!="source")
    text_fields+=suggested_field("source",TEXT["source"]+" (точное значение)",q.source,catalog.sources,page.facets["source"])
    currency_field=suggested_field("currency","Валюта (код, например RUB)",q.currency,catalog.currencies,page.facets["currency"])
    time_fields=''.join(field(k,label,getattr(q,k).astimezone(MSK).date() if getattr(q,k) is not None else "", "date") for k,label in (("deadline_from","Срок подачи от (МСК)"),("deadline_to","Срок подачи до (МСК)")))
    unknowns='<fieldset><legend>Искать записи с неизвестным полем</legend><div class="options">'+''.join(f'<label><input type="checkbox" name="unknown_fields" value="{k}"'+(' checked' if k in q.unknown_fields else '')+'>'+esc(v)+f' ({page.unknown_counts[k]})</label>' for k,v in UNKNOWN.items())+'</div></fieldset>'
    nav='<nav aria-label="Закупки"><a href="/">AMC</a><strong aria-current="page">Поиск закупок</strong>'+('<a href="/registry">Мои закупки</a>' if registry_enabled else '')+'</nav>'
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Поиск закупок · AMC</title>'+STYLE+'<main>'+nav+'<h1>Поиск закупок</h1><p>Область доступа: '+esc(page.binding.label)+' · Поиск не запускает сбор и не создаёт карточки участия.</p><p class="scope">'+esc(evidence)+'</p>'+_chosen(q)+'<div class="grid"><aside class="filters"><h2>Фильтры</h2><form method="get" action="'+PATH+'">'+text_fields+''.join(facet(k) for k in GROUPS)+currency_field+field("price_from","НМЦ от",scalar_money(q.price_from))+field("price_to","НМЦ до",scalar_money(q.price_to))+time_fields+'<label>Статус<input disabled value="Фильтр пока недоступен"></label>'+unknowns+'<button type="submit">Найти</button> <a href="'+PATH+'">Сбросить</a></form><p class="muted">Внутри группы — любое выбранное значение, между группами — все условия. Числа у фильтров относятся к текущим совпадениям, не ко всему рынку. Неизвестное — отдельный фильтр; цена сравнивается только в выбранной валюте. Тип региона (заказчик или место поставки) не подтверждён.</p></aside><section class="results"><h2>Результаты поиска</h2><p>Совпадений среди прочитанных допущенных записей: '+str(page.matched_count)+'.</p><p class="muted">Сохранённые значения: актуальность извещения не подтверждена. Страницы могут изменяться при обновлении базы.</p>'+results+'<nav aria-label="Страницы">'+pager+'</nav></section></div></main></html>'
