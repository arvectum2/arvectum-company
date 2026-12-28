"""Explicit private AF_UNIX client for the tender-only ARC owner review port.

No default socket, key, launcher, HTTP route, credentials or remote transport.
The application has already authenticated the owner and verified POST Origin
and CSRF before invoking approve. Neither browser nor ARC OAuth token is sent.
"""
from datetime import datetime,timezone
from pathlib import Path
import hashlib,hmac,http.client,json,os,re,socket,stat
from tools.company_mc_owner_tender_approvals import (
    OwnerReviewBinding,OwnerReviewContext,ApprovalUnavailable,HEX,TICKET,NONCE,digest,now_ms,
)
SCHEMA="tender.arc-review-ipc/1"
VIEW="/v1/tender/review"
APPROVE="/v1/tender/approve"
MAX_RESPONSE=65536

def need(ok):
    if not ok:raise ApprovalUnavailable("Private tender approval IPC not confirmed.")

def _state(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def _parent(p):
    need(p.is_absolute() and p.parent.resolve(strict=True)==p.parent)
    s=p.parent.lstat();need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)

def _key(p):
    _parent(p);need(p.resolve(strict=True)==p)
    s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_nlink==1 and s.st_size==32)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno());need(_state(a)==_state(s));raw=f.read(33)
        need(len(raw)==32 and _state(os.fstat(f.fileno()))==_state(a))
    need(_state(p.lstat())==_state(s));return raw

def _socket(p):
    _parent(p);need(p.resolve(strict=True)==p and len(os.fsencode(p))<=100)
    s=p.lstat()
    need(stat.S_ISSOCK(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_nlink==1)
    return _state(s)

def _sha(b):return hashlib.sha256(b).hexdigest()
def _mac(key,parts):return hmac.new(key,"\n".join(parts).encode("ascii"),hashlib.sha256).hexdigest()

class _UnixHTTP(http.client.HTTPConnection):
    def __init__(self,path,timeout):
        super().__init__("localhost",timeout=timeout);self.path=path
    def connect(self):
        before=_socket(self.path)
        sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock.settimeout(self.timeout)
        try:
            sock.connect(os.fspath(self.path));need(_socket(self.path)==before)
        except Exception:sock.close();raise
        self.sock=sock

def _header(response,key):
    out=[v for k,v in response.getheaders() if k.lower()==key.lower()]
    need(len(out)==1);return out[0]

def _json(raw):
    def pairs(items):
        out=dict(items);need(len(out)==len(items));return out
    def reject(_):raise ApprovalUnavailable("Private tender approval IPC not confirmed.")
    v=json.loads(raw,object_pairs_hook=pairs,parse_constant=reject);need(type(v) is dict);return v

class UnixTenderApprovalPort:
    """Server-only composition point. No paths or key are accepted from forms."""
    def __init__(self,*,binding,socket_path,key_path,clock=None,timeout=5):
        need(type(binding) is OwnerReviewBinding and type(timeout) is int and 1<=timeout<=10)
        self.binding=binding;self.socket_path=Path(socket_path);self.key_path=Path(key_path)
        need(self.socket_path.is_absolute() and self.key_path.is_absolute())
        self.clock=clock or (lambda:datetime.now(timezone.utc));self.timeout=timeout
    def review(self,approval_id,owner_context):
        return self._call(VIEW,approval_id,owner_context)
    def approve(self,approval_id,review_ticket,decision,owner_context):
        return self._call(APPROVE,approval_id,owner_context,review_ticket,decision)
    def _call(self,path,approval_id,ctx,review_ticket=None,decision=None):
        try:
            action="VIEW" if path==VIEW else "APPROVE"
            need(path in (VIEW,APPROVE) and type(ctx) is OwnerReviewContext and ctx.binding==self.binding
                and ctx.action==action and ctx.approval_id==approval_id and type(approval_id) is str and HEX.fullmatch(approval_id)
                and type(ctx.verified_at_ms) is int and abs(now_ms(self.clock())-ctx.verified_at_ms)<=30000
                and type(ctx.nonce) is str and NONCE.fullmatch(ctx.nonce))
            v={"schema":SCHEMA,"action":action,"actor_id":self.binding.actor_id,"approval_id":approval_id}
            if path==APPROVE:
                need(decision=="APPROVE"==ctx.decision and type(review_ticket) is str and len(review_ticket)<=1024 and TICKET.fullmatch(review_ticket)
                    and digest(review_ticket)==ctx.review_ticket_sha256 and type(ctx.record_sha256) is str and HEX.fullmatch(ctx.record_sha256))
                v.update(review_ticket=review_ticket,decision=decision)
            else:need(review_ticket is None and decision is None and ctx.record_sha256 is None and ctx.review_ticket_sha256 is None)
            body=json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
            key=_key(self.key_path);stamp=str(ctx.verified_at_ms);nonce=ctx.nonce
            headers={"Content-Type":"application/json","X-ARC-Timestamp":stamp,"X-ARC-Nonce":nonce,
                     "X-ARC-Signature":_mac(key,[SCHEMA,"POST",path,stamp,nonce,_sha(body)])}
            c=_UnixHTTP(self.socket_path,self.timeout)
            try:
                c.request("POST",path,body=body,headers=headers);r=c.getresponse()
                need(r.status in (200,409) and _header(r,"Content-Type")=="application/json"
                     and not any(k.lower()=="transfer-encoding" for k,_ in r.getheaders()))
                length=_header(r,"Content-Length");need(re.fullmatch(r"[0-9]{1,6}",length) and 0<int(length)<=MAX_RESPONSE)
                signature=_header(r,"X-ARC-Response-Signature");need(HEX.fullmatch(signature))
                raw=r.read(MAX_RESPONSE+1);need(len(raw)==int(length))
                need(hmac.compare_digest(signature,_mac(key,[SCHEMA,"RESPONSE",nonce,str(r.status),_sha(raw)])))
                v=_json(raw)
                if r.status!=200:raise ApprovalUnavailable("Exact approval no longer available; do not retry unchecked.")
                return v
            finally:c.close()
        except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,http.client.HTTPException,ApprovalUnavailable) as exc:
            # Never retry an uncertain approval or expose raw socket/credential details.
            raise ApprovalUnavailable("Private tender approval IPC not confirmed; verify the original ID.") from None
