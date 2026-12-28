"""Optional cross-language AF_UNIX synthetic fixture. Explicit fixture path only."""
from datetime import datetime,timezone
from pathlib import Path
import json,secrets,shutil,subprocess,sys
from tools.company_mc_owner_tender_approvals import OwnerReviewBinding,verified_context,validate_review,ApprovalUnavailable
from tools.company_mc_owner_tender_approval_ipc import UnixTenderApprovalPort

if len(sys.argv)!=3 or Path(sys.argv[2]).name!="tender-review-ipc-fixture.mjs":
    raise SystemExit("explicit synthetic Node fixture required")
tmp=Path("/tmp").resolve()/("arc-tender-fixture-"+secrets.token_hex(8));tmp.mkdir(mode=0o700)
p=None
try:
    for n in ("approvals","nonces"):(tmp/n).mkdir(mode=0o700)
    key=tmp/"key";key.write_bytes(secrets.token_bytes(32));key.chmod(0o600)
    p=subprocess.Popen([sys.argv[1],sys.argv[2],str(tmp)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    raw=p.stdout.readline();v=json.loads(raw)
    assert v["fixture"] and v["no_actual_write"] and v["socket_path"]==str(tmp/"sock")
    binding=OwnerReviewBinding("a"*64,v["actor_id"])
    c=UnixTenderApprovalPort(binding=binding,socket_path=tmp/"sock",key_path=key)
    i=v["approval_id"];ctx=verified_context(binding,"VIEW",i,datetime.now(timezone.utc))
    r=validate_review(c.review(i,ctx),i,datetime.now(timezone.utc))
    assert r["operation"]=="tender_archive" and r["exact_arguments"]["deal_id"]=="DL-FIXTURE"
    ctx=verified_context(binding,"APPROVE",i,datetime.now(timezone.utc),record_sha256=r["record_sha256"],review_ticket=r["review_ticket"])
    out=c.approve(i,r["review_ticket"],"APPROVE",ctx)
    assert out["state"]=="APPROVED_ONCE_RETRY_EXACT_TOOL" and out["executed"] is False and out["record_sha256"]==r["record_sha256"]
    for replay in (ctx,verified_context(binding,"APPROVE",i,datetime.now(timezone.utc),record_sha256=r["record_sha256"],review_ticket=r["review_ticket"])):
        try:c.approve(i,r["review_ticket"],"APPROVE",replay)
        except ApprovalUnavailable:pass
        else:raise AssertionError("approval replay succeeded")
    print("SYNTHETIC_PYTHON_NODE_APPROVAL_IPC_PASS exact review, approval once, replay denied, no execution")
finally:
    if p is not None:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
    shutil.rmtree(tmp)
