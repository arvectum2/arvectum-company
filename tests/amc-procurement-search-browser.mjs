// Synthetic loopback owner HTTP only. Private isolated profile, no real sources.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtemp,writeFile,mkdir} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {once} from 'node:events';
const out=resolve(process.env.TEST_OUTPUT??'');
assert.ok(process.env.TEST_OUTPUT && out!==process.cwd());
await mkdir(out,{recursive:false,mode:0o700});
const tmp=await mkdtemp(join(out,'chrome-'));
const py=spawn('/opt/homebrew/bin/python3.15',['-B','-u','-c',String.raw`
from http.server import HTTPServer
from tools import company_mc_owner_server as S
from dataclasses import replace
from tests.test_company_mc_procurement_search import CFG,Port,BIND,FixtureService,ROW,page
cfg=dict(CFG); registry=FixtureService(); registry.binding=replace(BIND,label="Тестовый макет — не реальные закупки")
port=Port();port.binding=registry.binding
row=replace(ROW,title="Демонстрационная закупка: сопровождение сайта",buyer="Тестовый заказчик",registry_number="TEST-001")
port.result=lambda q:page(q,(row,),binding=port.binding)
with HTTPServer(("127.0.0.1",0),S.handler_for(cfg,registry,procurement_search_service=port)) as h:
    cfg["host"]="127.0.0.1:"+str(h.server_port)
    print(h.server_port,flush=True)
    h.serve_forever()
`],{stdio:['ignore','pipe','inherit']});
let chrome;
const done=async p=>{if(p?.exitCode===null){p.kill();await Promise.race([once(p,'exit'),new Promise(r=>setTimeout(r,2000))]);}};
try {
  const port=await new Promise((ok,fail)=>{
    const timer=setTimeout(()=>fail(new Error('fixture server startup timeout')),10000);
    py.once('error',e=>{clearTimeout(timer);fail(e)});py.once('exit',()=>{clearTimeout(timer);fail(new Error('fixture exited'))});
    let output='';py.stdout.on('data',b=>{output+=b;if(output.includes('\n')){clearTimeout(timer);ok(output.split('\n',1)[0])}});
  });
  const base='http://127.0.0.1:'+port,path='/procurement-search';
  assert.match(base,/^http:\/\/127\.0\.0\.1:\d+$/);
  chrome=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    ['--headless','--disable-gpu','--disable-background-networking','--disable-component-update',
     '--disable-sync','--no-first-run','--no-default-browser-check','--remote-debugging-pipe',
     '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost',
     '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1','--user-data-dir='+tmp,'about:blank'],
     {stdio:['ignore','ignore','ignore','pipe','pipe']});
  let id=0,buffer=Buffer.alloc(0);const pending=new Map();
  chrome.stdio[4].on('data',b=>{
    buffer=Buffer.concat([buffer,b]);let end;
    while((end=buffer.indexOf(0))>=0){
      const m=JSON.parse(buffer.subarray(0,end).toString());buffer=buffer.subarray(end+1);
      if(m.id&&pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id)}
    }
  });
  const cdp=(method,params={},sessionId)=>new Promise((ok,fail)=>{
    const k=++id,timer=setTimeout(()=>{pending.delete(k);fail(new Error(method+' timeout'))},10000);
    pending.set(k,m=>{clearTimeout(timer);m.error?fail(new Error(JSON.stringify(m.error))):ok(m.result)});
    chrome.stdio[3].write(JSON.stringify({id:k,method,params,sessionId})+'\0');
  });
  const {targetId}=await cdp('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await cdp('Target.attachToTarget',{targetId,flatten:true});
  const send=(m,p)=>cdp(m,p,sessionId);
  const ev=async expression=>{
    const r=await send('Runtime.evaluate',{expression,returnByValue:true});
    if(r.exceptionDetails)throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  const wait=async expr=>{for(let i=0;i<120;i++){if(await ev(expr))return;await new Promise(r=>setTimeout(r,35))}throw new Error('condition not reached: '+JSON.stringify(await ev('({path:location.pathname,title:document.title,text:document.body?.innerText?.slice(0,180),rows:document.querySelectorAll("tbody tr").length})')))};
  await send('Network.enable',{});await send('Network.setExtraHTTPHeaders',{headers:{'Tailscale-User-Login':'owner@fixture.invalid'}});
  await send('Page.enable',{});
  const sizes=[];
  for(const width of [320,393,768,1440]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<600});
    await send('Page.navigate',{url:base+path});
    await wait('location.pathname==="/procurement-search"&&document.querySelectorAll("tbody tr").length===1');
    assert.ok(await ev('document.documentElement.scrollWidth===innerWidth'));
    assert.ok(await ev('document.body.textContent.includes("Охват рынка неизвестен")'));
    assert.ok(await ev('document.querySelector("datalist#source-choices option[value=fixture]")!==null'));
    assert.ok(await ev('document.querySelector("datalist#currency-choices option[value=RUB]")!==null'));
    await ev('document.querySelector("input[name=text]").value="Сайт";document.querySelector("input[name=laws]").checked=true;document.querySelector("input[name=source]").value="fixture";document.querySelector("input[name=currency]").value="RUB";document.querySelector("form").requestSubmit();true');
    await wait('location.search.includes("laws=44fz")&&document.querySelector("input[name=laws]").checked');
    assert.ok(await ev('document.documentElement.scrollWidth===innerWidth'));
    assert.ok(await ev('document.querySelectorAll(".chip").length===4'));
    assert.ok(await ev('new URL(location.href).searchParams.get("source")==="fixture"&&new URL(location.href).searchParams.get("currency")==="RUB"'));
    if(width===393||width===1440){
      const {data}=await send('Page.captureScreenshot',{format:"png",fromSurface:true});
      await writeFile(join(out,"search-"+width+".png"),Buffer.from(data,'base64'),{mode:0o600,flag:'wx'});
    }
    sizes.push(width);
  }
  await writeFile(join(out,'result.json'),JSON.stringify({state:'SYNTHETIC_OWNER_HTTP_UI_PASS',widths:sizes,market_claim:false,real_source_calls:0})+'\n',{mode:0o600,flag:'wx'});
  console.log('synthetic browser GET/filter/no-overflow',sizes.join(','));
} finally {
  await done(chrome);await done(py);
}
