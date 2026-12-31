"""Standalone, loopback-only AMC owner service. No Tailscale changes or collectors."""
from datetime import datetime,timezone
from http.server import BaseHTTPRequestHandler,HTTPServer
import argparse
import hashlib,hmac,json,os,re,stat,sys
from pathlib import Path

from tools.company_mc_owner_home import render_amc_home, _awm_link

_LIMIT=131072
_CONFIG_KEYS={"schema","host","owner_login_sha256","listen_port","data_directory",
             "project_sha256","awm_child_url"}
_TENDER_KEYS={"dtr_receipt","sibur_shortlist","soap_scope","arvectum_manual","sionika_combined","dtr_active_export","dtr_shadow_status","geh_shortlist","dtr_partial_attempt"}
_CSP="default-src 'none'; style-src 'unsafe-inline'; script-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


def req(ok):
    if not ok:raise ValueError("unverified private AMC input")


def _unique(pairs):
    d={}
    for k,v in pairs:
        req(k not in d);d[k]=v
    return d


def _bad(_):raise ValueError("nonfinite private AMC input")


def _digest(x):return type(x) is str and re.fullmatch("[0-9a-f]{64}",x) is not None


def _state(s):
    return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read_fixed_bytes(directory,name,pin=None):
    req(name in ("owner-amc-config.json","owner-amc-projects.json","owner-amc-tenders.json","owner-amc-project-watch.json","owner-amc-project-current.json","owner-amc-project-pilot-policy.json","owner-amc-roadmap-policy.json","owner-amc-roadmap-board.md","owner-amc-roadmap-ledger.json","owner-amc-roadmap-receipt.json","owner-amc-roadmap-projection.json","owner-amc-dtr-finite-policy.json","owner-amc-dtr-scoped-policy.json","owner-amc-dtr-scoped-original.json","owner-amc-dtr-scoped-continuation.json","owner-amc-watch43-policy.json","owner-amc-watch43-baseline.json","owner-amc-watch43-addendum.json","owner-amc-p1-view-policy.json","owner-amc-p1-policy.json","owner-amc-p1-summary.json","owner-amc-private-canonical-summary.json","owner-amc-repository-presence.json","owner-amc-calculator-archive-summary.json"))
    req(pin is None or _digest(pin))
    p=Path(directory)
    req(p.is_absolute() and p.resolve(strict=True)==p)
    d=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        ds=os.fstat(d);req(ds.st_uid==os.geteuid() and stat.S_IMODE(ds.st_mode)==0o700)
        f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
        try:
            s=os.fstat(f);req(stat.S_ISREG(s.st_mode) and s.st_uid==ds.st_uid and s.st_nlink==1
                and stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=_LIMIT)
            b=bytearray()
            while len(b)<=_LIMIT:
                q=os.read(f,_LIMIT+1-len(b))
                if not q:break
                b.extend(q)
            req(len(b)==s.st_size and _state(s)==_state(os.fstat(f))
                and _state(s)==_state(os.stat(name,dir_fd=d,follow_symlinks=False)))
            req(pin is None or hashlib.sha256(b).hexdigest()==pin)
        finally:os.close(f)
    finally:os.close(d)
    return bytes(b)


def read_fixed(directory,name,pin=None):
    return json.loads(read_fixed_bytes(directory,name,pin).decode("utf-8"),object_pairs_hook=_unique,parse_constant=_bad)


def config_from(directory,pin=None):
    c=read_fixed(directory,"owner-amc-config.json",pin)
    req(type(c) is dict and _CONFIG_KEYS<=set(c)<=_CONFIG_KEYS|{"project_pilot_policy_sha256","project_roadmap_policy_sha256","dtr_finite_policy_sha256","dtr_scoped_policy_sha256","project_watch43_policy_sha256","project_p1_view_policy_sha256","project_private_canonical_sha256","project_repository_presence_sha256","project_calculator_archive_sha256"} and c["schema"]=="company.mc.owner-server-config/1"
        and _digest(c["owner_login_sha256"]) and _digest(c["project_sha256"]))
    for key in ("project_pilot_policy_sha256","project_roadmap_policy_sha256","dtr_finite_policy_sha256","dtr_scoped_policy_sha256","project_watch43_policy_sha256","project_p1_view_policy_sha256","project_private_canonical_sha256","project_repository_presence_sha256","project_calculator_archive_sha256"):
        if key in c:req(_digest(c[key]))
    req(type(c["host"]) is str and re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.ts\.net:[0-9]{1,5}",c["host"]))
    req(1<=int(c["host"].rsplit(":",1)[1])<=65535)
    req(type(c["listen_port"]) is int and 1024<=c["listen_port"]<=65535)
    req(type(c["data_directory"]) is str and Path(c["data_directory"]).is_absolute())
    _awm_link(c["awm_child_url"])
    req(c["awm_child_url"] is None or c["awm_child_url"]!="https://"+c["host"]+"/")
    return c


def authorized(headers,config):
    v=headers.get_all("Tailscale-User-Login",[])
    if headers.get_all("Host",[])!=[config["host"]] or len(v)!=1 or type(v[0]) is not str or not 0<len(v[0])<=512:
        return False
    try:return hmac.compare_digest(hashlib.sha256(v[0].encode("utf-8")).hexdigest(),config["owner_login_sha256"])
    except UnicodeError:return False


def read_owner_body(config,now,*,dtr_filters=None):
    directory=config["data_directory"]
    p=read_fixed(directory,"owner-amc-projects.json",config["project_sha256"])
    inputs=None
    try:
        t=read_fixed(directory,"owner-amc-tenders.json")
        req(type(t) is dict and set(t)=={"schema","generated_at_utc","inputs"} and t["schema"]=="company.mc.owner-tender-inputs/1")
        when=datetime.fromisoformat(t["generated_at_utc"])
        req(type(t["generated_at_utc"]) is str and t["generated_at_utc"].endswith(("Z","+00:00")) and when<=now
            and type(t["inputs"]) is dict and set(t["inputs"])<=_TENDER_KEYS)
        # A cached partial projection is not independent receipt authority.
        inputs={k:v for k,v in t["inputs"].items() if k!="dtr_partial_attempt"}
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError):
        pass
    pilot_status=None
    if "project_pilot_policy_sha256" in config:
        from tools.company_mc_owner_project_current import validate_current
        pilot_status={"state":"UNAVAILABLE","source_prepared_at":None}
        try:
            policy=read_fixed(directory,"owner-amc-project-pilot-policy.json",config["project_pilot_policy_sha256"])
            base_raw=read_fixed_bytes(directory,"owner-amc-projects.json",config["project_sha256"])
            latest=read_fixed(directory,"owner-amc-project-current.json")
            p,pilot_status=validate_current(latest,base_raw,config["project_sha256"],policy,now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    project_watch=None
    from tools.company_mc_owner_project_watch import validate_watch,watcher_labels
    try:
        w=read_fixed(directory,"owner-amc-project-watch.json")
        project_watch=validate_watch(w,watcher_labels(p),now)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
        pass
    roadmap=None;roadmap_unavailable="project_roadmap_policy_sha256" in config
    if roadmap_unavailable:
        from tools.company_mc_owner_roadmap_view import validate_policy
        from tools.company_mc_owner_roadmap_tasks import validate_roadmap_tasks
        try:
            policy=validate_policy(read_fixed(directory,"owner-amc-roadmap-policy.json",config["project_roadmap_policy_sha256"]))
            files=policy["files"]
            board=read_fixed_bytes(directory,"owner-amc-roadmap-board.md",files["owner-amc-roadmap-board.md"])
            ledger=read_fixed_bytes(directory,"owner-amc-roadmap-ledger.json",files["owner-amc-roadmap-ledger.json"])
            receipt=read_fixed(directory,"owner-amc-roadmap-receipt.json",files["owner-amc-roadmap-receipt.json"])
            value=read_fixed(directory,"owner-amc-roadmap-projection.json",files["owner-amc-roadmap-projection.json"])
            roadmap=validate_roadmap_tasks(value,board,ledger,receipt,now)
            roadmap_unavailable=False
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    expanded_watch=None
    if "project_watch43_policy_sha256" in config:
        from tools.company_mc_owner_watch43_view import validate_policy,read_expanded_view,unavailable
        expanded_watch=unavailable()
        try:
            policy=validate_policy(read_fixed(directory,"owner-amc-watch43-policy.json",config["project_watch43_policy_sha256"]))
            base_raw=read_fixed_bytes(directory,"owner-amc-watch43-baseline.json",policy["baseline_sha256"])
            add_raw=read_fixed_bytes(directory,"owner-amc-watch43-addendum.json",policy["addendum_sha256"])
            expanded_watch=read_expanded_view(policy,base_raw,add_raw,now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    repository_presence=None;repository_presence_unavailable="project_repository_presence_sha256" in config
    if repository_presence_unavailable:
        from tools.company_mc_owner_repository_presence import validate
        try:
            raw=read_fixed(directory,"owner-amc-repository-presence.json",config["project_repository_presence_sha256"])
            repository_presence=validate(raw,p,now);repository_presence_unavailable=False
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    p1_summary=None
    if "project_p1_view_policy_sha256" in config:
        from tools.company_mc_owner_p1_view import validate_policy as p1_policy,read_verified_display as p1_verify,unavailable as p1_unavailable
        p1_summary=p1_unavailable()
        try:
            policy=p1_policy(read_fixed(directory,"owner-amc-p1-view-policy.json",config["project_p1_view_policy_sha256"]))
            raw_policy=read_fixed_bytes(directory,"owner-amc-p1-policy.json",policy["source_policy_sha256"])
            p1_summary=p1_verify(read_fixed(directory,"owner-amc-p1-summary.json"),policy,raw_policy,now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    private_canonical=None;canonical_enabled="project_private_canonical_sha256" in config
    if canonical_enabled:
        from tools.company_mc_owner_private_canonical_view import validate as canonical_validate
        try:
            private_canonical=canonical_validate(read_fixed(directory,"owner-amc-private-canonical-summary.json",config["project_private_canonical_sha256"]),now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    calculator_archive=None;calculator_archive_unavailable="project_calculator_archive_sha256" in config
    if calculator_archive_unavailable and repository_presence is not None:
        from tools.company_mc_owner_calculator_archive import validate as calculator_validate,LABEL
        try:
            v=calculator_validate(read_fixed(directory,"owner-amc-calculator-archive-summary.json",config["project_calculator_archive_sha256"]),now)
            link=next(r for r in repository_presence["rows"] if r["label"]==LABEL)
            req(link["repository_presence"]=="CONFIRMED_PRESENT" and link["source_basis"]=="HELD_REFERENCE")
            calculator_archive=v;calculator_archive_unavailable=False
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError,StopIteration):
            pass
    finite=None
    if "dtr_finite_policy_sha256" in config:
        from tools.company_mc_dtr_finite import read_finite
        finite={"state":"UNAVAILABLE"}
        try:
            finite=read_finite(read_fixed(directory,"owner-amc-dtr-finite-policy.json",config["dtr_finite_policy_sha256"]),now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    partial=None
    if "dtr_scoped_policy_sha256" in config:
        from tools.company_mc_dtr_scoped_read import read_scoped_policy,POLICY
        partial={}
        try:
            partial=read_scoped_policy(read_fixed(directory,POLICY,config["dtr_scoped_policy_sha256"]),
                lambda name,pin:read_fixed_bytes(directory,name,pin),(inputs or {}).get("dtr_active_export"),now)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError):
            pass
    return render_amc_home(p,config["awm_child_url"],tender_inputs=inputs,project_watch=project_watch,pilot_status=pilot_status,
                           roadmap_tasks=roadmap,roadmap_unavailable=roadmap_unavailable,dtr_finite=finite,dtr_partial_attempt=partial,expanded_watch=expanded_watch,
                           repository_presence=repository_presence,repository_presence_unavailable=repository_presence_unavailable,p1_summary=p1_summary,private_canonical=private_canonical,canonical_enabled=canonical_enabled,calculator_archive=calculator_archive,calculator_archive_unavailable=calculator_archive_unavailable,dtr_filters=dtr_filters,now=now).encode("utf-8")


def handler_for(config,registry_service=None,analysis_service=None,tender_approval_service=None,tender_batch_approval_service=None,*,procurement_search_service=None):
    """Authenticate exact private proxy identity before any source access."""
    # Optional explicit embedding boundary only. CLI cannot configure a writer.
    registry_secret=os.urandom(32) if registry_service is not None else None
    if analysis_service is not None:
        from tools.company_mc_owner_registry_bridge import OwnerBinding
        req(registry_service is not None and type(analysis_service.binding) is OwnerBinding
            and type(registry_service.binding) is OwnerBinding and analysis_service.binding==registry_service.binding
            and analysis_service.binding.owner_identity_sha256==config["owner_login_sha256"])
    analysis_secret=os.urandom(32) if analysis_service is not None else None
    if tender_approval_service is not None:
        from tools.company_mc_owner_registry_bridge import OwnerBinding
        from tools.company_mc_owner_tender_approvals import OwnerReviewBinding
        req(registry_service is not None and type(registry_service.binding) is OwnerBinding
            and registry_service.binding.organization_id=="arvectum"
            and type(tender_approval_service.binding) is OwnerReviewBinding
            and tender_approval_service.binding.owner_identity_sha256==config["owner_login_sha256"]==registry_service.binding.owner_identity_sha256
            and tender_approval_service.binding.actor_id==registry_service.binding.actor_id)
    approval_secret=os.urandom(32) if tender_approval_service is not None else None
    # Candidate optional composition only; no CLI/default/live launcher enables it.
    if tender_batch_approval_service is not None:
        from tools.company_mc_owner_tender_batch_service import OwnerBatchApprovalService
        req(type(tender_batch_approval_service) is OwnerBatchApprovalService
            and tender_approval_service is not None
            and tender_batch_approval_service.port is tender_approval_service
            and tender_batch_approval_service.binding==tender_approval_service.binding
            and tender_batch_approval_service.registry_port is registry_service.tenders
            and tender_batch_approval_service.host==config["host"])
    # Optional read-only preview port; the existing native composition and CLI
    # do not construct one. Bind the same owner and private-register scope.
    search_binding=None
    if procurement_search_service is not None:
        from tools.company_mc_owner_registry_bridge import OwnerBinding
        search_binding=procurement_search_service.binding
        req(type(search_binding) is OwnerBinding and search_binding.owner_identity_sha256==config["owner_login_sha256"]
            and (registry_service is None or search_binding==registry_service.binding))
    def mutation_view(service):
        if getattr(service,"protected_mutations_required",False) is not True:return None
        from tools.company_mc_owner_mutation_policy import MutationPolicyView
        return MutationPolicyView(getattr(service,"append_enabled",False) is True,getattr(service,"protected_enabled",False) is True)
    def mutation_result_body(readback,record_kind,record_id,revision):
        from html import escape
        from urllib.parse import urlencode
        from tools.company_mc_owner_mutation_policy import MutationReadback,render_mutation_readback,safe_id
        req(type(readback) is MutationReadback and (readback.record_kind,readback.record_id,readback.current_revision)==(record_kind,record_id,revision) and safe_id(record_id))
        link="/registry/analysis?"+urlencode({"deal_id":record_id}) if record_kind=="analysis" else "/registry#tender-"+record_id
        return ('<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Результат сохранения</title><h1>Результат операции</h1>'+
                render_mutation_readback(readback)+'<p><a href="'+escape(link,quote=True)+'">Открыть актуальную карточку</a></p></html>').encode()
    class Owner(BaseHTTPRequestHandler):
        server_version="AMC";sys_version=""
        def log_message(self,*args):pass
        def reply(self,code,body=b"",kind="text/plain; charset=utf-8",*,registry=False,redirect=False,location=None,dtr_filter_form=False):
            self.send_response(code)
            self.send_header("Content-Type",kind)
            if self.command!="HEAD":self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Referrer-Policy","same-origin" if registry else "no-referrer")
            self.send_header("Content-Security-Policy",_CSP.replace("form-action 'none'","form-action 'self'") if registry or dtr_filter_form else _CSP)
            if redirect:self.send_header("Location","/registry")
            if location is not None:self.send_header("Location",location)
            self.end_headers()
            if self.command!="HEAD":self.wfile.write(body)
        def do_GET(self):
            if not authorized(self.headers,config):return self.reply(403,b"Owner access required")
            if self.path=="/procurement-search" or self.path.startswith("/procurement-search?"):
                from tools.company_mc_procurement_search import parse_query,render_page,verify_page,SearchCatalog
                if procurement_search_service is None:
                    return self.reply(503,"Поиск закупок пока не подключён. Охват и результаты не подтверждены.".encode())
                if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",registry=True)
                try:
                    req(procurement_search_service.binding==search_binding)
                    catalog=procurement_search_service.catalog();req(type(catalog) is SearchCatalog)
                except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,OverflowError):
                    return self.reply(503,"Поиск закупок недоступен. Результаты неизвестны.".encode())
                try:q=parse_query(self.path.partition("?")[2],catalog)
                except (ValueError,TypeError,OverflowError):
                    return self.reply(400,"Некорректные фильтры. Проверьте валюту, сроки и конфликт известных/неизвестных полей.".encode(),registry=True)
                try:
                    page=verify_page(procurement_search_service.search(q),search_binding,q)
                    req(procurement_search_service.binding==search_binding)
                    body=render_page(page,q,catalog,registry_enabled=registry_service is not None)
                    return self.reply(200,body.encode(),"text/html; charset=utf-8",registry=True)
                except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,OverflowError,RecursionError):
                    return self.reply(503,"Поиск закупок недоступен. Результаты неизвестны.".encode())
            if tender_batch_approval_service is not None and (self.path=="/tender-approvals/batch" or self.path.startswith("/tender-approvals/batch?")):
                from tools.company_mc_owner_tender_batch_service import parse_batch_query
                from tools.company_mc_owner_tender_approvals import ApprovalFormError
                try:action,value=parse_batch_query(self.path.partition("?")[2])
                except (ApprovalFormError,ValueError,TypeError):return self.reply(400,"Неверный точный набор подтверждений.".encode(),registry=True)
                if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",registry=True)
                try:
                    if action=="REVIEW":code,body=200,tender_batch_approval_service.prepare(value)
                    else:code,body=tender_batch_approval_service.status(value)
                    return self.reply(code,body.encode(),"text/html; charset=utf-8",registry=True)
                except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError,RecursionError):
                    return self.reply(409,"Точный пакет недоступен. Проверьте исходные ID; выполнение не запущено.".encode(),registry=True)
            if tender_approval_service is not None and (self.path=="/tender-approvals" or self.path.startswith("/tender-approvals?")):
                from tools.company_mc_owner_tender_approvals import (parse_review_query,render_lookup,render_review,
                     validate_review,verified_context,ApprovalFormError)
                try:approval_id=parse_review_query(self.path.partition("?")[2])
                except ApprovalFormError:return self.reply(400,"Некорректный ID подтверждения.".encode(),registry=True)
                if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",registry=True)
                if approval_id is None:return self.reply(200,render_lookup().encode(),"text/html; charset=utf-8",registry=True)
                try:
                    now=datetime.now(timezone.utc);binding=tender_approval_service.binding
                    context=verified_context(binding,"VIEW",approval_id,now)
                    review=validate_review(tender_approval_service.review(approval_id,context),approval_id,datetime.now(timezone.utc))
                    body=render_review(review,approval_secret,binding,datetime.now(timezone.utc))
                    return self.reply(200,body.encode(),"text/html; charset=utf-8",registry=True)
                except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError,RecursionError):
                    return self.reply(409,"Точное ожидающее подтверждение недоступно. Проверьте ID и срок.".encode(),registry=True)
            if analysis_service is not None and (self.path=="/registry/analysis" or self.path.startswith("/registry/analysis?")):
                from tools.company_mc_owner_analysis import parse_query,render_page,render_card,AnalysisQuery,CardView
                from tools.company_mc_owner_registry import FormError,RegistryConflict
                try:
                    specs=analysis_service.catalog();coverage_enabled=getattr(analysis_service,"coverage_enabled",False) is True
                    q=parse_query(self.path.partition("?")[2],specs,coverage_enabled=coverage_enabled)
                    if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",registry=True)
                    if type(q) is AnalysisQuery:body=render_page(analysis_service.search(q),q,specs,coverage_enabled=coverage_enabled)
                    else:body=render_card(analysis_service.get(q.deal_id if type(q) is CardView else q),specs,analysis_secret,datetime.now(timezone.utc),view=q.view if type(q) is CardView else "all",
                        mutation_policy=mutation_view(analysis_service),protected=getattr(analysis_service,"protected_mutations_required",False) is True,
                        append_enabled=getattr(analysis_service,"append_enabled",False) is True)
                    return self.reply(200,body.encode(),"text/html; charset=utf-8",registry=True)
                except FormError:return self.reply(400,"Некорректный фильтр или сортировка. Откройте /registry/analysis.".encode(),registry=True)
                except RegistryConflict:return self.reply(409,"Выборка изменилась. Откройте первую страницу.".encode(),registry=True)
                except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError):return self.reply(503,b"Analysis unavailable")
            if registry_service is not None and (self.path=="/registry" or self.path.startswith("/registry?")):
                from tools.company_mc_owner_registry import render_registry,parse_registry_query,FormError
                try:query=parse_registry_query(self.path.partition("?")[2],ranking_enabled=getattr(registry_service,"ranking_enabled",False) is True)
                except FormError:return self.reply(400,"Некорректный поиск или сортировка.".encode(),registry=True)
                if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",registry=True)
                try:
                    body=render_registry(registry_service.snapshot(),registry_secret,datetime.now(timezone.utc),
                        query=query,analysis_enabled=analysis_service is not None,mutation_policy=mutation_view(registry_service),
                        append_enabled=getattr(registry_service,"append_enabled",False) is True).encode("utf-8")
                    if procurement_search_service is not None:
                        marker=b'<main>';req(body.count(marker)==1);body=body.replace(marker,marker+b'<p><a href="/procurement-search">'+ "Поиск закупок".encode()+b'</a></p>',1)
                    if analysis_service is not None:
                        marker=b'<main>';req(body.count(marker)==1);body=body.replace(marker,marker+b'<p><a href="/registry/analysis">'+ "Анализ закупок: поля и фильтры".encode()+b'</a></p>',1)
                    if tender_approval_service is not None:
                        marker=b'<main>';req(body.count(marker)==1);body=body.replace(marker,marker+b'<p><a href="/tender-approvals">'+ "Подтверждение точной операции с закупкой".encode()+b'</a></p>',1)
                    return self.reply(200,body,"text/html; charset=utf-8",registry=True)
                except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError):
                    return self.reply(503,b"Registry unavailable")
            if self.path!="/" and not self.path.startswith("/?"):return self.reply(404,b"Not found")
            from tools.company_mc_owner_tenders_view import parse_dtr_filter
            query=self.path.partition("?")[2]
            try:filters=parse_dtr_filter(query)
            except (ValueError,TypeError,UnicodeError,OverflowError):
                return self.reply(400,"Некорректный фильтр датированной выгрузки.".encode())
            if self.command=="HEAD":return self.reply(200,b"",kind="text/html; charset=utf-8",dtr_filter_form=True)
            try:
                body=read_owner_body(config,datetime.now(timezone.utc),**({"dtr_filters":filters} if query else {}))
                if registry_service is not None:
                    marker=b'<main>'
                    req(body.count(marker)==1)
                    body=body.replace(marker,marker+b'<p class="amc-facts"><a href="/registry">'+ "Мои заявки и договоры".encode()+b'</a></p>',1)
                if procurement_search_service is not None:
                    marker=b'<main>';req(body.count(marker)==1)
                    body=body.replace(marker,marker+b'<p class="amc-facts"><a href="/procurement-search">'+ "Поиск закупок".encode()+b'</a></p>',1)
                self.reply(200,body,"text/html; charset=utf-8",dtr_filter_form=True)
            except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError):
                self.reply(503,b"Owner data unavailable")
        do_HEAD=do_GET
        def do_POST(self):
            if registry_service is None:return self.reply(405,b"Read only")
            if not authorized(self.headers,config):return self.reply(403,b"Owner access required")
            is_analysis=self.path=="/registry/analysis" and analysis_service is not None
            is_approval=self.path=="/tender-approvals" and tender_approval_service is not None
            is_batch=self.path=="/tender-approvals/batch" and tender_batch_approval_service is not None
            if self.path!="/registry" and not is_analysis and not is_approval and not is_batch:return self.reply(405,b"Read only")
            # Browser-origin and CSRF checks before any mutation/service call.
            if self.headers.get_all("Origin",[])!=["https://"+config["host"]]:return self.reply(403,b"Origin required")
            if self.headers.get_all("Transfer-Encoding",[]):return self.reply(400,b"Invalid request")
            ct=self.headers.get_all("Content-Type",[])
            lengths=self.headers.get_all("Content-Length",[])
            from tools.company_mc_owner_registry import parse_command,MAX_BODY,FormError,RegistryConflict,RegistryResult
            from tools.company_mc_owner_ui_mutation_bridge import MutationReadbackUncertain
            if len(ct)!=1 or ct[0].split(";")[0]!="application/x-www-form-urlencoded" or len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,6}",lengths[0]):
                return self.reply(400,b"Invalid form")
            length=int(lengths[0])
            if not 0<length<=MAX_BODY:return self.reply(413,b"Form too large")
            try:
                self.connection.settimeout(5)
                body=self.rfile.read(length)
                req(len(body)==length)
                if is_batch:
                    from tools.company_mc_owner_tender_approvals import ApprovalFormError
                    try:
                        code,response=tender_batch_approval_service.submit(body,
                            host_headers=self.headers.get_all("Host",[]),origin_headers=self.headers.get_all("Origin",[]),
                            method=self.command,path=self.path,content_type=ct[0])
                        return self.reply(code,response.encode(),"text/html; charset=utf-8",registry=True)
                    except ApprovalFormError:
                        return self.reply(409,"Пакет не подтверждён. Проверьте исходный статус; не повторяйте вслепую.".encode(),registry=True)
                    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError,RecursionError):
                        return self.reply(409,"Состояние пакета не удостоверено. Проверьте статус; не повторяйте вслепую.".encode(),registry=True)
                if is_approval:
                    from tools.company_mc_owner_tender_approvals import (parse_approval_form,verified_context,
                        validate_approved,render_approved,ApprovalFormError)
                    binding=tender_approval_service.binding;now=datetime.now(timezone.utc)
                    try:form=parse_approval_form(body,approval_secret,binding,now)
                    except ApprovalFormError:return self.reply(400,"Неверное или просроченное подтверждение.".encode(),registry=True)
                    # Only explicit owner POST after matching Origin and CSRF. Do not
                    # pass raw arguments, browser identity, credentials or any executor.
                    context=verified_context(binding,"APPROVE",form["id"],now,record_sha256=form["record_sha256"],review_ticket=form["review_ticket"])
                    try:
                        result=tender_approval_service.approve(form["id"],form["review_ticket"],form["decision"],context)
                        validate_approved(result,form)
                    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,OverflowError,RecursionError):
                        return self.reply(409,"Подтверждение не удостоверено. Проверьте исходный ID; действие с закупкой не запускается.".encode(),registry=True)
                    return self.reply(200,render_approved(result).encode(),"text/html; charset=utf-8",registry=True)
                if is_analysis:
                    from tools.company_mc_owner_analysis import parse_command as parse_analysis,AnalysisResult,PATH
                    from urllib.parse import urlencode
                    cmd=parse_analysis(body,analysis_secret,config["owner_login_sha256"],datetime.now(timezone.utc),analysis_service.catalog(),protected=getattr(analysis_service,"protected_mutations_required",False) is True)
                    result=analysis_service.execute(cmd);req(type(result) is AnalysisResult and result.deal_id==cmd.deal_id and result.analysis_revision>0)
                    if result.mutation_readback is not None:
                        return self.reply(200,mutation_result_body(result.mutation_readback,"analysis",result.deal_id,result.analysis_revision),"text/html; charset=utf-8",registry=True)
                    return self.reply(303,b"",registry=True,location=PATH+"?"+urlencode({"deal_id":result.deal_id}))
                result=registry_service.execute(parse_command(body,registry_secret,config["owner_login_sha256"],datetime.now(timezone.utc),ranking_enabled=getattr(registry_service,"ranking_enabled",False) is True,append_enabled=getattr(registry_service,"append_enabled",False) is True))
                req(type(result) is RegistryResult and result.revision>0)
                if result.mutation_readback is not None:
                    return self.reply(200,mutation_result_body(result.mutation_readback,"tender",result.record_id,result.revision),"text/html; charset=utf-8",registry=True)
                return self.reply(303,b"",registry=True,redirect=True)
            except MutationReadbackUncertain:
                return self.reply(409,'<!doctype html><meta charset="utf-8"><h1>Результат не подтверждён</h1><p>Сохранение могло завершиться. Не повторяйте операцию вслепую.</p><a href="/registry">Открыть реестр и проверить карточку</a>'.encode(),"text/html; charset=utf-8",registry=True)
            except FormError as e:
                from html import escape
                h=('<!doctype html><meta charset="utf-8"><h1>Не удалось сохранить</h1><p>'+escape(str(e))+'</p><a href="/registry">Открыть свежую форму</a>').encode()
                return self.reply(400,h,"text/html; charset=utf-8",registry=True)
            except RegistryConflict:
                return self.reply(409,"Карточка изменилась. Откройте свежую форму.".encode())
            except (OSError,ValueError,RuntimeError,TypeError,KeyError,AttributeError,OverflowError):
                return self.reply(503,b"Registry unavailable")
        def do_PUT(self):self.reply(405,b"Read only")
        do_DELETE=do_PATCH=do_PUT
    return Owner


def main():
    req(sys.version_info[:3]==(3,15,3))
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--config-dir",required=True,type=Path)
    args.add_argument("--serve",action="store_true")
    o=args.parse_args()
    config=config_from(o.config_dir)
    if not o.serve:
        b=read_owner_body(config,datetime.now(timezone.utc))
        print(json.dumps({"state":"OWNER_AMC_PREVIEW_VALIDATED","html_sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}))
        return
    HTTPServer(("127.0.0.1",config["listen_port"]),handler_for(config)).serve_forever()


if __name__=="__main__":main()
