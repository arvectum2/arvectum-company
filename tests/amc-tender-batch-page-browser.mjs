// Synthetic local-file Chrome acceptance; no server route, network or native call.
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {mkdtemp, writeFile, rm} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
const tmp=await mkdtemp(join(tmpdir(),'amc-batch-page.'));
let chrome;
try {
  const py=spawnSync(process.env.PYTHON ?? '/opt/homebrew/bin/python3.15',['-B','-c',String.raw`
import sys
sys.path.insert(0,'tests')
from test_company_mc_owner_tender_batch_page import setup,BIND,NOW,HOST,SECRET
from tools.company_mc_owner_tender_batch_page import render_candidate
_,_,_,_,p=setup()
print(render_candidate(p,BIND,p.digest,HOST,SECRET,NOW))
`],{encoding:'utf8'});
  assert.equal(py.status,0,py.stderr);
  const path=join(tmp,'fixture.html');
  await writeFile(path,py.stdout,{mode:0o600,flag:'wx'});
  chrome=spawn(process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
     ['--headless','--disable-gpu','--disable-background-networking','--disable-component-update',
      '--no-first-run','--no-default-browser-check','--remote-debugging-pipe','--user-data-dir='+join(tmp,'profile'),'about:blank'],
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
  await send('Page.enable',{});
  await send('Page.navigate',{url:pathToFileURL(path).href});
  const evaluate=async expression=>{
    const r=await send('Runtime.evaluate',{expression,returnByValue:true});
    if(r.exceptionDetails)throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  for(let t=0;t<100;t++){
    if(await evaluate('document.readyState==="complete"&&document.querySelectorAll(".cards section").length===5'))break;
    await new Promise(r=>setTimeout(r,50));
  }
  const metrics=[];
  for(const [width,height] of [[320,844],[390,844],[768,1024],[1440,900]]){
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
    const values=await evaluate(`(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,
      cards:document.querySelectorAll('.cards section').length,forms:document.forms.length,
      buttons:document.querySelectorAll('button').length,buttonText:document.querySelector('button').textContent,
      approvalButtonY:Math.round(document.querySelector('button').getBoundingClientRect().top)}))()`);
    assert.equal(values.width,width);assert.equal(values.scroll,width);
    assert.equal(values.cards,5);assert.equal(values.forms,1);assert.equal(values.buttons,1);
    assert.equal(values.buttonText,'Подтвердить все 5 точных операций');
    metrics.push(values);
  }
  console.log(JSON.stringify({state:'STATIC_SOURCE_REVIEW_PASS',metrics,submitted:false,endpointWired:false}));
}finally{
  if(chrome){chrome.kill('SIGTERM');await new Promise(r=>setTimeout(r,500));}
  await rm(tmp,{recursive:true,force:true});
}

