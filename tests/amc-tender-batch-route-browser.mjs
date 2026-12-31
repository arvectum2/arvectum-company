// Genuine browser POST through optional candidate HTTP handler, synthetic native/registry only.
// The ephemeral fixture TLS key pin is scoped solely to 127.0.0.1 temporary server.
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {mkdtemp,writeFile,mkdir,rm} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
const won=process.env.WON_FIXTURE==='1';
const count=won?4:5;
const tmp=await mkdtemp(join(tmpdir(),'amc-batch-route.'));
let py,chrome;
const run=(args,input)=>{
  const o=spawnSync('/usr/bin/openssl',args,{input});
  assert.equal(o.status,0,o.stderr.toString());return o.stdout;
};
try{
  const conf=join(tmp,'tls.cnf'),key=join(tmp,'key.pem'),cert=join(tmp,'cert.pem');
  await writeFile(conf,'[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=ext\n[dn]\nCN=127.0.0.1\n[ext]\nsubjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n',{mode:0o600});
  run(['req','-x509','-newkey','rsa:2048','-nodes','-days','1','-keyout',key,'-out',cert,'-config',conf]);
  const spki=run(['pkey','-pubin','-outform','DER'],run(['x509','-in',cert,'-pubkey','-noout']));
  const pin=createHash('sha256').update(spki).digest('base64');
  const ledger=join(tmp,'ledger');await mkdir(ledger,{mode:0o700});
  py=spawn(process.env.PYTHON??'/opt/homebrew/bin/python3.15',['-B','-u','-c',String.raw`
import json,ssl,sys
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
sys.path.insert(0,'tests')
from test_company_mc_owner_tender_batch_service import make_services
from tools import company_mc_owner_server as S
from tools import company_mc_owner_tender_batch_page as U
with HTTPServer(("127.0.0.1",0),BaseHTTPRequestHandler) as server:
    host="127.0.0.1:"+str(server.server_port)
    if sys.argv[4]=="won":
        from test_company_mc_owner_tender_batch_won import won_fixture
        from test_company_mc_owner_tender_batch_service import BIND,DIGEST,FakeNative,Registry
        from test_company_mc_owner_tender_batch_review import NOW
        from tools.company_mc_owner_tender_batch_service import OwnerBatchApprovalService,BatchLedger
        ids,reviews,rows,scope=won_fixture()
        cfg={"owner_login_sha256":DIGEST,"host":host}
        native=FakeNative(reviews);registry=Registry(rows)
        adapter=OwnerBatchApprovalService(binding=BIND,port=native,registry_port=registry,host=host,
                  ledger=BatchLedger(Path(sys.argv[1]).resolve(strict=True)),clock=lambda:NOW,won_scope=scope)
    else:
        cfg,ids,native,registry,adapter=make_services(Path(sys.argv[1]).resolve(strict=True),host)
    base=S.handler_for(cfg,registry,tender_approval_service=native,tender_batch_approval_service=adapter)
    class Owner(base):
        def do_POST(self):
            origins=self.headers.get_all("Origin",[])
            super().do_POST()
            print(json.dumps({"origin":origins,"approvals":len(native.approvals),"writes":registry.writes}),flush=True)
    server.RequestHandlerClass=Owner
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(sys.argv[2],sys.argv[3])
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    print(json.dumps({"host":host,"path":U.PATH+"?ids="+",".join(ids)}),flush=True)
    server.serve_forever()
`,ledger,cert,key,won?"won":"submit"],{stdio:['ignore','pipe','inherit']});
  let logs='',lines=[];
  py.stdout.on('data',b=>{logs+=b;let i;while((i=logs.indexOf('\n'))>=0){lines.push(JSON.parse(logs.slice(0,i)));logs=logs.slice(i+1);}});
  const wait=async test=>{for(let i=0;i<200;i++){if(test())return;await new Promise(r=>setTimeout(r,50));}throw new Error('fixture timeout');};
  await wait(()=>lines.length>0);
  const base='https://'+lines[0].host;
  assert.match(base,/^https:\/\/127\.0\.0\.1:\d+$/);
  chrome=spawn(process.env.CHROME??'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      ['--headless','--disable-gpu','--disable-background-networking','--disable-component-update',
       '--no-first-run','--no-default-browser-check','--ignore-certificate-errors-spki-list='+pin,
       '--remote-debugging-pipe','--user-data-dir='+join(tmp,'profile'),'about:blank'],
      {stdio:['ignore','ignore','ignore','pipe','pipe']});
  let id=0,buf=Buffer.alloc(0);const pending=new Map();
  chrome.stdio[4].on('data',b=>{
    buf=Buffer.concat([buf,b]);let end;
    while((end=buf.indexOf(0))>=0){
      const m=JSON.parse(buf.subarray(0,end).toString());buf=buf.subarray(end+1);
      if(m.id&&pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}
    }
  });
  const cdp=(method,params={},sessionId)=>new Promise((ok,fail)=>{
    const k=++id,timer=setTimeout(()=>{pending.delete(k);fail(new Error(method+' timeout'));},10000);
    pending.set(k,m=>{clearTimeout(timer);m.error?fail(new Error(JSON.stringify(m.error))):ok(m.result);});
    chrome.stdio[3].write(JSON.stringify({id:k,method,params,sessionId})+'\0');
  });
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  const send=(m,p)=>cdp(m,p,sessionId);
  const val=async expression=>{
    const r=await send('Runtime.evaluate',{expression,returnByValue:true});
    if(r.exceptionDetails)throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Network.enable',{});
  // Synthetic ingress username only, not a real owner credential.
  await send('Network.setExtraHTTPHeaders',{headers:{'Tailscale-User-Login':'batch-fixture@example.invalid'}});
  await send('Page.enable',{});
  await send('Page.navigate',{url:base+lines[0].path});
  for(let i=0;i<160;i++){
    if(await val('document.querySelectorAll(".cards section").length==='+count))break;
    await new Promise(r=>setTimeout(r,50));
  }
  assert.equal(await val('document.querySelectorAll(".cards section").length'),count);
  assert.equal(await val('document.forms.length'),1);
  assert.equal(await val('document.querySelector("button").textContent'),won?'Подтвердить все 4 точные операции':'Подтвердить все 5 точных операций');
  assert.equal(lines.length,1); // no native APPROVE before the synthetic owner click
  await val('document.querySelector("button").click()');
  await wait(()=>lines.length>=2);
  for(let i=0;i<160;i++){
    if(await val('document.body.innerText.includes("'+count+'/'+count+' разрешений ARC подтверждено")'))break;
    await new Promise(r=>setTimeout(r,50));
  }
  assert.equal(await val('document.body.innerText.includes("'+count+'/'+count+' разрешений ARC подтверждено")'),true);
  assert.equal(await val('document.body.innerText.includes("Работа с карточками ещё не выполнена")'),true);
  assert.deepEqual(lines[1],{origin:[base],approvals:count,writes:0});
  console.log(JSON.stringify({state:'SYNTHETIC_HTTPS_OWNER_POST_PASS',origin_same:true,native_fixture_approvals:count,registry_writes:0,real_native_calls:0}));
}finally{
  if(chrome){chrome.kill('SIGTERM');await new Promise(r=>setTimeout(r,500));}
  if(py)py.kill('SIGTERM');
  await rm(tmp,{recursive:true,force:true});
}
