// Read-only dependency review of an explicitly pinned MC traceability ledger.
// No collector, storage, clock, authority admission or task state transitions.
import {createHash} from 'node:crypto';
import {validate} from './roadmap_traceability.mjs';

const SCHEMA='company.mc.declared-dependency-review/1';
const SCOPE='REGISTERED_MISSION_CONTROL_TASK_IDS_NOT_PORTFOLIO_DENOMINATOR';
const LEDGER='arvectum.company.roadmap-traceability-candidate/1';
const STATES=['open','in_progress','implemented','blocked','waiting_external','deferred',
              'verified','cancelled','superseded'];
const HISTORY=new Set(['cancelled','superseded']);
const MAX_TEXT=1024*1024,MAX_TASKS=1000,MAX_REQUIREMENTS=2000;
const KEYS=['ledger','prior','spec','board'];
const oid=x=>typeof x==='string'&&/^[0-9a-f]{40}$/.test(x);
const taskId=x=>typeof x==='string'&&/^MC-T[0-9]{1,9}$/.test(x);
const shape=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&
 Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const state=x=>typeof x==='string'&&STATES.includes(x);
function blob(text){
 if(typeof text!=='string'||!text.length||Buffer.byteLength(text,'utf8')>MAX_TEXT)return null;
 const raw=Buffer.from(text,'utf8');
 if(raw.toString('utf8')!==text)return null;
 return createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex');
}
// JSON.parse establishes syntax; this bounded lexical pass rejects ambiguous
// duplicate object keys (including escaped spellings) before using its value.
function parseUniqueJSON(text){
 const value=JSON.parse(text),stack=[];
 const tokens=/"(?:[^"\\]|\\.)*"|[{}\[\]]/gs,keyTail=/[ \t\r\n]*:/y;
 for(const match of text.matchAll(tokens)){
  const token=match[0];
  if(token==='{')stack.push(new Set());
  else if(token==='[')stack.push(null);
  else if(token==='}'||token===']')stack.pop();
  else {
   keyTail.lastIndex=match.index+token.length;
   if(keyTail.test(text)){
    const keys=stack.at(-1),key=JSON.parse(token);
    if(!(keys instanceof Set)||keys.has(key))throw new TypeError('ambiguous object key');
    keys.add(key);
   }
  }
 }
 return value;
}
function boundedLedger(v){
 return v!==null&&typeof v==='object'&&v.schema===LEDGER&&
  Array.isArray(v.tasks)&&v.tasks.length>0&&v.tasks.length<=MAX_TASKS&&
  Array.isArray(v.requirements)&&v.requirements.length>0&&v.requirements.length<=MAX_REQUIREMENTS&&
  v.tasks.every(t=>t&&taskId(t.id)&&state(t.state)&&Array.isArray(t.depends_on)&&
    t.depends_on.length<=MAX_TASKS&&t.depends_on.every(taskId));
}
const context=()=>({schema:SCHEMA,scope:SCOPE,source_completeness_verified:false,
 remote_current_verified:false,actual_acceptance_verified:false,execution_authorized:false,
 authority_access_freshness_assessed:false});
const hold=reason=>({...context(),state:'HOLD',reason,source:null,counts:null,rows:[]});

/**
 * Review declared dependencies only. Texts must be the exact UTF-8 source
 * bytes as strings; held pins are explicit caller-supplied verified Git
 * blob identities, not values derived from an untrusted input envelope.
 * Commit-to-blob mapping and prior-ledger authority remain the caller's
 * responsibility. A structural PASS is not business/evidence authentication.
 */
export function projectDeclaredDependencyReview(texts,held){
 if(!shape(texts,KEYS)||!shape(held,['source_commit','prior_commit',...KEYS])||
    !oid(held.source_commit)||!oid(held.prior_commit)||
    !KEYS.every(k=>oid(held[k])&&blob(texts[k])===held[k]))return hold('SOURCE_PIN_OR_SHAPE');
 let ledger,prior;
 try{
  ledger=parseUniqueJSON(texts.ledger);prior=parseUniqueJSON(texts.prior);
  if(!boundedLedger(ledger)||!boundedLedger(prior))return hold('LEDGER_BOUNDS_OR_SHAPE');
  if(validate(ledger,prior,texts.spec,texts.board).length)return hold('STRUCTURAL_GATE_FAILED');
 }catch{return hold('STRUCTURAL_GATE_FAILED');}
 const tasks=new Map(ledger.tasks.map(t=>[t.id,t]));
 if(tasks.size!==ledger.tasks.length)return hold('STRUCTURAL_GATE_FAILED');
 const counts={registered_ids_total:tasks.size,active_ids:0,historical_disposition_ids:0,
  active_ids_with_unverified_declared_dependencies:0,
  active_ids_without_unverified_declared_dependencies:0,
  declared_state_counts:Object.fromEntries(STATES.map(s=>[s,0]))};
 const rows=[...tasks.values()].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0).map(task=>{
  counts.declared_state_counts[task.state]++;
  const unverified=task.depends_on.filter(id=>tasks.get(id).state!=='verified')
   .sort().map(id=>({task_id:id,declared_state:tasks.get(id).state,
     review_condition:HISTORY.has(tasks.get(id).state)?
       'REVIEW_EXPLICIT_DEPENDENCY_DISPOSITION':'REQUIRES_DECLARED_VERIFIED_DEPENDENCY'}));
  const historical=HISTORY.has(task.state);
  if(historical)counts.historical_disposition_ids++;
  else{
   counts.active_ids++;
   if(unverified.length)counts.active_ids_with_unverified_declared_dependencies++;
   else counts.active_ids_without_unverified_declared_dependencies++;
  }
  return {task_id:task.id,declared_state:task.state,
   dependency_review:historical?'HISTORICAL_DISPOSITION':
     unverified.length?'UNVERIFIED_DECLARED_DEPENDENCIES':'NO_UNVERIFIED_DECLARED_DEPENDENCY',
   unverified_declared_dependencies:unverified,actual_readiness:'NOT_ASSESSED'};
 });
 return {...context(),state:'DECLARED_DEPENDENCY_REVIEW_ONLY',source:{
   source_commit:held.source_commit,prior_commit:held.prior_commit,
   ledger_blob:held.ledger,prior_blob:held.prior,spec_blob:held.spec,board_blob:held.board,
   pin_match:true,commit_mapping_verified_here:false},counts,rows,
   parent_child_relationships_declared:ledger.tasks.some(t=>t.parent_task!=null)};
}
