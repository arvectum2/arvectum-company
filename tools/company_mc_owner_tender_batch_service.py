"""Optional owner-authenticated exact batch adapter for a candidate AMC release.

Only the existing tender-only native review port may grant each ID. This
module calls no tender mutation, never writes native approval records, never
takes identity or credentials from a form, and has no default composition.
"""
import json
import os
from pathlib import Path
import re
import stat
from datetime import datetime, timezone

from tools import company_mc_owner_tender_approvals as N
from tools import company_mc_owner_tender_batch_review as B
from tools import company_mc_owner_tender_batch_page as U
from tools.company_mc_owner_registry_bridge import OwnerBinding

MAX_RECORD = 1024 * 1024
NAME = re.compile(r"[a-f0-9]{32}\.(?:plan|claim|intent-[0-7]|receipt-[0-7])\.json")


def need(ok):
    B.need(ok)


def parse_batch_query(raw):
    f=N._pairs(raw,1024,1)
    if set(f)=={"ids"}:
        return "REVIEW", B._ids(f["ids"].split(","))
    if set(f)=={"status"}:
        need(N.NONCE.fullmatch(f["status"]))
        return "STATUS", f["status"]
    raise N.ApprovalFormError("Provide the exact batch IDs or status nonce.")


class BatchLedger:
    """Append-only private local app ledger, not the native ARC approval store."""
    def __init__(self,path):
        self.path=Path(path)
        self.directory_identity=None
        self.directory_identity=self._identity(self._directory())

    @staticmethod
    def _identity(s):
        return s.st_dev,s.st_ino,s.st_uid,s.st_mode

    def _directory(self):
        p=self.path
        need(p.is_absolute() and p.resolve(strict=True)==p)
        s=p.lstat()
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
             and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
        need(self.directory_identity is None or self.directory_identity==self._identity(s))
        return s

    def _open_dir(self):
        a=self._directory()
        fd=os.open(self.path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        b=os.fstat(fd)
        if (a.st_dev,a.st_ino,a.st_uid,a.st_mode)!=(b.st_dev,b.st_ino,b.st_uid,b.st_mode):
            os.close(fd)
            raise N.ApprovalFormError("Batch ledger directory changed.")
        return fd

    def _name(self,nonce,suffix):
        name=nonce+"."+suffix+".json"
        need(NAME.fullmatch(name))
        return name

    def put(self,nonce,suffix,value):
        name=self._name(nonce,suffix);raw=B.encode(value)
        need(0<len(raw)<=MAX_RECORD)
        dfd=self._open_dir()
        try:
            fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=dfd)
            try:
                with os.fdopen(fd,"wb") as f:
                    f.write(raw);f.flush();os.fsync(f.fileno())
                os.fsync(dfd)
            except Exception:
                # Keep any incomplete file. A later replay must not overwrite it.
                raise
        finally:
            os.close(dfd)

    def get(self,nonce,suffix):
        name=self._name(nonce,suffix);dfd=self._open_dir()
        try:
            try:
                fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dfd)
            except FileNotFoundError:
                return None
            with os.fdopen(fd,"rb") as f:
                s=os.fstat(f.fileno())
                need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1
                     and stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=MAX_RECORD)
                raw=f.read(MAX_RECORD+1)
                t=os.fstat(f.fileno())
                need((s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_size,t.st_mtime_ns,t.st_ctime_ns)
                     and len(raw)==s.st_size)
            current=os.stat(name,dir_fd=dfd,follow_symlinks=False)
            need((s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                 ==(current.st_dev,current.st_ino,current.st_mode,current.st_uid,current.st_size,current.st_mtime_ns,current.st_ctime_ns))
            v=json.loads(raw)
            need(type(v) is dict and B.encode(v)==raw)
            return v
        finally:
            os.close(dfd)



class OwnerBatchApprovalService:
    """Trusted optional composition. The HTTP handler must authenticate owner first."""
    def __init__(self,*,binding,port,registry_port,host,ledger,clock=None,won_scope=None):
        need(type(binding) is N.OwnerReviewBinding and port.binding==binding)
        rb=registry_port.binding
        need(type(rb) is OwnerBinding and rb.organization_id=="arvectum"
             and rb.actor_id==binding.actor_id and rb.owner_identity_sha256==binding.owner_identity_sha256)
        need(type(ledger) is BatchLedger)
        self.binding=binding;self.port=port;self.registry_port=registry_port;self.host=host
        U._host(host)
        need(won_scope is None or type(won_scope) is B.WonReviewScope)
        self.won_scope=won_scope
        self.ledger=ledger;self.clock=clock or (lambda:datetime.now(timezone.utc))
        import secrets
        self.secret=secrets.token_bytes(32)

    def _review(self,approval_id):
        now=self.clock()
        ctx=N.verified_context(self.binding,"VIEW",approval_id,now)
        return N.validate_review(self.port.review(approval_id,ctx),approval_id,self.clock())

    def _rows(self,deal_ids):
        need(len(deal_ids)==len(set(deal_ids)) and 1<=len(deal_ids)<=B.MAX_OPERATIONS)
        raw=self.registry_port.list()
        need(type(raw) in (list,tuple) and len(raw)<=5000)
        selected={}
        for row in raw:
            need(type(row) is dict and row.get("organization_id")=="arvectum")
            d=row.get("deal_id")
            if d in deal_ids:
                need(d not in selected);selected[d]=row
        need(set(selected)==set(deal_ids))
        # Canonical owner service returns full rows; only exact selected rows
        # leave this adapter, no alternate lookup by title/amount.
        return [selected[d] for d in deal_ids]

    def _deal_ids(self,reviews):
        return [B.lifecycle_args(r["exact_arguments"])["deal_id"] for r in reviews]

    def prepare(self,ids):
        ids=B._ids(ids)
        reviews=[self._review(i) for i in ids]
        rows=self._rows(self._deal_ids(reviews));now=self.clock()
        m=B.build_batch(self.binding,ids,reviews,now,won_scope=self.won_scope)
        p=U.build_review_page(m,self.binding,m.digest,rows,now,won_scope=self.won_scope)
        f=U.issue_form(p,self.binding,p.digest,self.host,self.secret,now,won_scope=self.won_scope)
        self.ledger.put(f["nonce"],"plan",{
            "schema":"amc.batch-plan/1","host":self.host,"actor":self.binding.actor_id,
            "owner_identity_sha256":self.binding.owner_identity_sha256,
            "reviewed_at":now.isoformat(),"batch_sha256":m.digest,"manifest":m.raw.decode("utf-8"),
            "page_sha256":p.digest,"page":p.raw.decode("utf-8"),"form":f,
        })
        return U.render_candidate(p,self.binding,p.digest,self.host,self.secret,self.clock(),issued=f,won_scope=self.won_scope)

    def _plan(self,nonce):
        v=self.ledger.get(nonce,"plan")
        need(type(v) is dict and set(v)=={"schema","host","actor","owner_identity_sha256","reviewed_at",
             "batch_sha256","manifest","page_sha256","page","form"})
        need(v["schema"]=="amc.batch-plan/1" and v["host"]==self.host and v["actor"]==self.binding.actor_id
             and v["owner_identity_sha256"]==self.binding.owner_identity_sha256
             and v["form"]["nonce"]==nonce)
        m=B.BatchReview(v["manifest"].encode("utf-8"),v["batch_sha256"])
        p=U.ReviewPage(v["page"].encode("utf-8"),v["page_sha256"])
        at=datetime.fromisoformat(v["reviewed_at"])
        B._validated(m,self.binding,m.digest,at,won_scope=self.won_scope)
        U._page(p,self.binding,p.digest,at,won_scope=self.won_scope)
        need(p.checked()["batch_sha256"]==m.digest)
        return v,m,p,at



    def _claim(self,nonce,m,p):
        self.ledger.put(nonce,"claim",{
            "schema":"amc.batch-claim/1","batch_sha256":m.digest,"page_sha256":p.digest,
            "owner_identity_sha256":self.binding.owner_identity_sha256,
        })

    def _expected_review(self,row):
        return {"state":"OWNER_REVIEW_REQUIRED",**{k:v for k,v in row.items() if k!="args_sha256"}}

    def _native_form(self,row):
        return {"id":row["approval_id"],"operation":row["operation"],
                "record_sha256":row["record_sha256"],"expires_at":str(row["expires_at"])}

    def _attempts(self,nonce,m,p):
        claim=self.ledger.get(nonce,"claim")
        if claim is None:
            return []
        need(claim=={"schema":"amc.batch-claim/1","batch_sha256":m.digest,"page_sha256":p.digest,
                     "owner_identity_sha256":self.binding.owner_identity_sha256})
        out=[]
        stopped=False
        for idx,row in enumerate(m.checked()["rows"]):
            wanted={"approval_id":row["approval_id"],"record_sha256":row["record_sha256"],
                    "args_sha256":row["args_sha256"],"batch_sha256":m.digest}
            intent=self.ledger.get(nonce,"intent-"+str(idx))
            receipt=self.ledger.get(nonce,"receipt-"+str(idx))
            if stopped or intent is None:
                # The writer stops on the first missing/uncertain prefix.
                # A later ledger artifact is inconsistent, not a confirmation.
                need(intent is None and receipt is None)
                stopped=True
                continue
            need(intent==wanted)
            response=None
            if receipt is not None:
                need(set(receipt)=={"approval_id","response"} and receipt["approval_id"]==row["approval_id"])
                try:
                    v=receipt["response"]
                    if type(v) is dict and v.get("state")=="NOT_DISPATCHED_BATCH_EXPIRED":
                        response=B.validate_not_dispatched_expired(v,row,m.checked()["expires_at"])
                    else:
                        response=N.validate_approved(v,self._native_form(row))
                except (ValueError,KeyError,TypeError,AttributeError):
                    response=None
            out.append({"approval_id":row["approval_id"],"response":response})
            if response is None or response.get("state")=="NOT_DISPATCHED_BATCH_EXPIRED":stopped=True
        return out

    def status(self,nonce):
        _,m,p,at=self._plan(nonce)
        attempts=self._attempts(nonce,m,p)
        now=self.clock()
        summary=B.reconcile_native_receipts(m,self.binding,m.digest,attempts,reviewed_at=at,now=now,won_scope=self.won_scope)
        html=U.render_receipt_candidate(m,self.binding,m.digest,p,p.digest,attempts,reviewed_at=at,now=now,won_scope=self.won_scope)
        # Nonce is not an authority or a native ticket; status is owner-only.
        html=html.replace("</main>",'<p><a href="'+U.PATH+'?status='+nonce+'">Обновить результат сверки</a></p></main>')
        code=200 if summary["state"]=="ALL_NATIVE_APPROVAL_RECEIPTS_CONFIRMED_NOT_EXECUTED" else 409
        return code,html

    def submit(self,raw,*,host_headers,origin_headers,method,path,content_type):
        # Called only from the actual authenticated owner POST route.
        need(type(raw) is bytes and 0<len(raw)<=U.MAX_FORM_BYTES)
        f=N._pairs(raw.decode("utf-8"),U.MAX_FORM_BYTES,len(U.FORM_KEYS))
        need(set(f)==U.FORM_KEYS and N.NONCE.fullmatch(f["nonce"]))
        nonce=f["nonce"];stored,m,p,_=self._plan(nonce)
        need({k:v for k,v in f.items() if k!="decision"}==stored["form"])
        args={"page":p,"held_page_digest":p.digest,"held_batch_digest":m.digest,
              "binding":self.binding,"host":self.host,"secret":self.secret,
              "host_headers":host_headers,"origin_headers":origin_headers,"method":method,
              "path":path,"content_type":content_type,"won_scope":self.won_scope}
        U.validate_form_binding(raw,**args,now=self.clock())
        # A prior claim is never replayed, even when it produced no receipt.
        if self.ledger.get(nonce,"claim") is not None:
            return self.status(nonce)
        ids=m.checked()["ordered_ids"]
        fresh=[self._review(i) for i in ids]
        rows=self._rows(self._deal_ids(fresh))
        U.validate_review_form(raw,manifest=m,**args,fresh_reviews=fresh,current_rows=rows,now=self.clock())
        try:
            self._claim(nonce,m,p)
        except FileExistsError:
            return self.status(nonce)
        # First side effect after explicit verified POST and durable one-use
        # claim is each normal native approval, never a registry write.
        for idx,(row,pagerow) in enumerate(zip(m.checked()["rows"],p.checked()["rows"],strict=True)):
            try:
                now=self.clock()
                need(N.now_ms(now)<m.checked()["expires_at"])
                native_row=self._review(row["approval_id"])
                need(B.encode(native_row)==B.encode(self._expected_review(row)))
                current=self._rows([pagerow["deal_id"]])[0]
                need(B.sha(B.encode(current))==pagerow["current_row_sha256"])
                now=self.clock()
                need(N.now_ms(now)<m.checked()["expires_at"])
                self.ledger.put(nonce,"intent-"+str(idx),{
                    "approval_id":row["approval_id"],"record_sha256":row["record_sha256"],
                    "args_sha256":row["args_sha256"],"batch_sha256":m.digest})
            except Exception:
                # No native call for this or any later operation.
                break
            response=None
            try:
                # The durable fsync above may have crossed the earliest batch
                # expiry even when this individual ticket is still valid.
                # Recheck authoritative time after intent, not before it.
                checked_at=self.clock()
                deadline=m.checked()["expires_at"]
                if N.now_ms(checked_at)>=deadline:
                    response={"state":"NOT_DISPATCHED_BATCH_EXPIRED","approval_id":row["approval_id"],
                              "record_sha256":row["record_sha256"],"observed_at_ms":N.now_ms(checked_at)}
                else:
                    ctx=N.verified_context(self.binding,"APPROVE",row["approval_id"],checked_at,
                        record_sha256=row["record_sha256"],review_ticket=row["review_ticket"])
                    # Final clock check after context creation; do not call
                    # native if a local delay consumed remaining batch time.
                    final_at=self.clock()
                    if N.now_ms(final_at)>=deadline:
                        response={"state":"NOT_DISPATCHED_BATCH_EXPIRED","approval_id":row["approval_id"],
                                  "record_sha256":row["record_sha256"],"observed_at_ms":N.now_ms(final_at)}
                    else:
                        need(N.now_ms(final_at)>=N.now_ms(checked_at))
                        response=N.validate_approved(
                            self.port.approve(row["approval_id"],row["review_ticket"],"APPROVE",ctx),
                            self._native_form(row))
            except Exception:
                # Timeout or malformed response may mean native grant exists.
                # Do not infer failure or retry, and stop before next ID.
                response=None
            try:
                self.ledger.put(nonce,"receipt-"+str(idx),{"approval_id":row["approval_id"],"response":response})
            except Exception:
                # Intent remains durable. Status treats missing receipt as unknown.
                break
            if response is None or response.get("state")=="NOT_DISPATCHED_BATCH_EXPIRED":
                break
        return self.status(nonce)
