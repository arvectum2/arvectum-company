// Optional all-local Chrome check via the actual owner GET handler, synthetic data only.
// CHROME, PYTHON, TEST_OUTPUT point at local binaries and a private scratch directory.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtemp, writeFile, rm, mkdir} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {once} from 'node:events';
const env=process.env, out=resolve(env.TEST_OUTPUT ?? '');
assert.ok(env.TEST_OUTPUT && out !== process.cwd(),'use a separate scratch output path');
await mkdir(out,{recursive:true,mode:0o700});
const tmp=await mkdtemp(join(out,'chrome-'));
const py=spawn(env.PYTHON ?? 'python3.15',['-B','-u','-c',String.raw`
import hashlib
from http.server import HTTPServer
from tools import company_mc_owner_registry as R
from tools import company_mc_owner_server as S
from tools.company_mc_owner_home import render_amc_home
from tests.test_company_mc_dtr_active_shortlist import T,parse,wire
from tests.test_company_mc_owner_sources_view import build,fixture
from tests.test_company_mc_tender_operator_flow import card,contract

class Service:
    def snapshot(self):
        return R.RegistrySnapshot("Synthetic AMC",(
            card("need"),card("pending",submitted=True),
            card("go",decision="GO"),card("won",submitted=True,outcome="WON"),
            card("archive",archived=True,outcome="LOST")),(
            contract("c-1","won",signed_state="SIGNED"),),True)

login="fixture@example.invalid"
cfg={"host":"pending","owner_login_sha256":hashlib.sha256(login.encode()).hexdigest()}
model=build(*fixture())
S.read_owner_body=lambda *_:render_amc_home(model,now=T,tender_inputs={"dtr_active_export":parse(*wire())}).encode()
with HTTPServer(("127.0.0.1",0),S.handler_for(cfg,Service())) as server:
    cfg["host"]="127.0.0.1:"+str(server.server_port)
    print(str(server.server_port),flush=True)
    server.serve_forever()
`],{stdio:['ignore','pipe','inherit']});
let chrome;
try {
  const port=await new Promise((ok,fail)=>{
    const timer=setTimeout(()=>fail(new Error('fixture server startup timeout')),10000);
    py.once('error',e=>{clearTimeout(timer);fail(e);});
    py.once('exit',code=>{clearTimeout(timer);fail(new Error('fixture server exited: '+code));});
    let output='';
    py.stdout.on('data',chunk=>{
      output+=chunk;
      if(output.includes('\n')){clearTimeout(timer);ok(output.split('\n',1)[0]);}
    });
  });
  const base='http://127.0.0.1:'+port;
  assert.match(base,/^http:\/\/127\.0\.0\.1:\d+$/);
  chrome=spawn(env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    ['--headless','--disable-gpu','--disable-background-networking','--disable-component-update',
     '--no-first-run','--no-default-browser-check','--remote-debugging-pipe','--user-data-dir='+tmp,'about:blank'],
    {stdio:['ignore','ignore','ignore','pipe','pipe']});
  let id=0,buffer=Buffer.alloc(0);
  const pending=new Map();
  chrome.stdio[4].on('data',b=>{
    buffer=Buffer.concat([buffer,b]);let end;
    while((end=buffer.indexOf(0))>=0){
      const m=JSON.parse(buffer.subarray(0,end).toString());buffer=buffer.subarray(end+1);
      if(m.id && pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}
    }
  });
  const cdp=(method,params={},sessionId)=>new Promise((ok,fail)=>{
    const k=++id,timer=setTimeout(()=>{pending.delete(k);fail(new Error(method+' timeout'));},10000);
    pending.set(k,m=>{clearTimeout(timer);return m.error?fail(new Error(JSON.stringify(m.error))):ok(m.result);});
    chrome.stdio[3].write(JSON.stringify({id:k,method,params,sessionId})+'\0');
  });
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  const send=(m,p)=>cdp(m,p,sessionId);
  const evalJS=async script=>{
    const r=await send('Runtime.evaluate',{expression:script,returnByValue:true});
    if(r.exceptionDetails)throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  async function waitFor(expr){
    for(let i=0;i<120;i++){if(await evalJS(expr))return;await new Promise(r=>setTimeout(r,30));}
    throw new Error('condition not reached: '+expr);
  }
  const shot=async n=>{
    const {data}=await send('Page.captureScreenshot',{format:'png',fromSurface:true});
    await writeFile(join(out,n+'.png'),Buffer.from(data,'base64'),{mode:0o600,flag:'wx'});
  };
  await send('Network.enable',{});
  await send('Network.setExtraHTTPHeaders',{headers:{'Tailscale-User-Login':'fixture@example.invalid'}});
  for(const width of [320,393,1280]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<600});
    await send('Page.navigate',{url:base+'/registry'});
    await waitFor('location.pathname==="/registry" && location.search==="" && !!document.querySelector(".registry-stage-nav")');
    assert.equal(await evalJS('document.querySelectorAll("#tenders article").length'),5);
    assert.ok(await evalJS('document.documentElement.scrollWidth===innerWidth'));
    await evalJS(`document.querySelector('.registry-stage-nav a[href*="stage=awaiting"]').click(); true`);
    await waitFor('location.search.includes("stage=awaiting") && document.querySelectorAll("#tenders article").length===1');
    assert.equal(await evalJS('document.querySelector("#tenders article").id'),'tender-pending');
    assert.match(await evalJS('document.querySelector(".registry-stage-nav [aria-current=page]").textContent'),/Поданы/);
    if(width===393)await shot('amc-registry-awaiting-393');
    await send('Page.navigate',{url:base+'/#arvectum-tenders'});
    await waitFor('location.pathname==="/" && !!document.querySelector("#arvectum-tenders .amc-tender-status")');
    assert.ok(await evalJS('document.documentElement.scrollWidth===innerWidth'));
    assert.equal(await evalJS('document.querySelector("#arvectum-tenders .amc-tender-preview").open'),false);
    assert.equal(await evalJS('document.querySelector("#arvectum-tenders .amc-tender-diagnostics").open'),false);
    assert.equal(await evalJS('!!document.querySelector("#sionika-tenders .amc-tender-status")'),false);
    assert.match(await evalJS('document.querySelector(".amc-tender-status").textContent'),/Рынок проверен не полностью/);
    if(width===393){
      await evalJS('document.querySelector("#arvectum-tenders .amc-tender-status").scrollIntoView({block:"center"}); true');
      await shot('amc-dtr-coverage-393');
    }
    console.log(width+': registry GET/filter and AMC DTR verified');
  }
} finally {
  if(chrome && chrome.exitCode===null && chrome.signalCode===null && chrome.pid){
    const done=once(chrome,'exit');chrome.kill('SIGTERM');await done;
  }
  py.kill('SIGTERM');
  await rm(tmp,{recursive:true,force:true});
}
