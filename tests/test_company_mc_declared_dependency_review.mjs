import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import {projectDeclaredDependencyReview as project} from '../tools/company_mc_declared_dependency_review.mjs';

const ledgerSchema='arvectum.company.roadmap-traceability-candidate/1';
const makeTask=(id,state='open',depends_on=[],extra={})=>({
 id,milestone:'queues',description:'SYNTHETIC_PRIVATE_TEXT { : }',requirements:['MC-R001'],
 depends_on,state,evidence:state==='verified'?[{ref:'SYNTHETIC_PRIVATE_REF',criterion:'fixture',version:'v1',outcome:'pass'}]:[],...extra});
const fixture={schema:ledgerSchema,status:'draft',milestones:['queues'],
 requirements:[{id:'MC-R001',description:'Synthetic requirement',source:'fixture',state:'open'}],
 tasks:[makeTask('MC-T001'),makeTask('MC-T002','open',['MC-T001']),
 makeTask('MC-T003','implemented',['MC-T002']),makeTask('MC-T004','verified'),
 makeTask('MC-T005','open',['MC-T004']),
 makeTask('MC-T006','cancelled',[],{disposition_reason:'fixture',decision_ref:'fixture'}),
 makeTask('MC-T007','open',['MC-T006']),
 makeTask('MC-T008','superseded',[],{disposition_reason:'fixture',decision_ref:'fixture',successor:'MC-T005'})]};
const copy=x=>JSON.parse(JSON.stringify(x));
const boardFor=v=>v.tasks.map(t=>'- ['+(t.state==='verified'?'x':' ')+'] '+t.id+
 ' fixture Requirements: '+t.requirements.join(', ')+'. Dependencies: '+
 (t.depends_on.length?t.depends_on.join(', '):'none')+'.').join('\n');
const spec='- MC-R001 — synthetic';
const blob=s=>{const b=Buffer.from(s);return createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');};
const textsFor=(v=fixture,prior=fixture)=>({ledger:JSON.stringify(v),prior:JSON.stringify(prior),spec,board:boardFor(v)});
const pinsFor=t=>({source_commit:'a'.repeat(40),prior_commit:'b'.repeat(40),
 ...Object.fromEntries(Object.entries(t).map(([k,v])=>[k,blob(v)]))});
let cases=0;
const check=(t,p=pinsFor(t))=>{cases++;return project(t,p);};
const held=check(textsFor());
assert.equal(held.state,'DECLARED_DEPENDENCY_REVIEW_ONLY');
assert.deepEqual(held.counts,{registered_ids_total:8,active_ids:6,historical_disposition_ids:2,
 active_ids_with_unverified_declared_dependencies:3,active_ids_without_unverified_declared_dependencies:3,
 declared_state_counts:{open:4,in_progress:0,implemented:1,blocked:0,waiting_external:0,deferred:0,
 verified:1,cancelled:1,superseded:1}});
assert.deepEqual(held.rows[1].unverified_declared_dependencies,
 [{task_id:'MC-T001',declared_state:'open',review_condition:'REQUIRES_DECLARED_VERIFIED_DEPENDENCY'}]);
assert.deepEqual(held.rows[6].unverified_declared_dependencies,
 [{task_id:'MC-T006',declared_state:'cancelled',review_condition:'REVIEW_EXPLICIT_DEPENDENCY_DISPOSITION'}]);
assert.equal(held.rows[0].dependency_review,'NO_UNVERIFIED_DECLARED_DEPENDENCY');
assert.equal(held.rows[4].dependency_review,'NO_UNVERIFIED_DECLARED_DEPENDENCY');
assert.equal(held.rows[7].dependency_review,'HISTORICAL_DISPOSITION');
assert.ok(held.rows.every(r=>r.actual_readiness==='NOT_ASSESSED'));
for(const key of ['source_completeness_verified','remote_current_verified','actual_acceptance_verified',
 'execution_authorized','authority_access_freshness_assessed'])assert.equal(held[key],false);
assert.equal(held.source.commit_mapping_verified_here,false);
assert.equal(held.source.pin_match,true);
assert.doesNotMatch(JSON.stringify(held),/SYNTHETIC_PRIVATE/);

function hold(t,p=pinsFor(t)){
 const r=check(t,p);assert.equal(r.state,'HOLD');assert.equal(r.counts,null);
 assert.equal(r.source,null);assert.deepEqual(r.rows,[]);assert.equal(r.execution_authorized,false);
 assert.doesNotMatch(JSON.stringify(r),/SYNTHETIC_PRIVATE/);
}
const original=textsFor(),pins=pinsFor(original);
for(const k of ['ledger','prior','spec','board'])hold({...original,[k]:original[k]+'\n'},pins);
hold(original,{...pins,source_commit:'a'.repeat(39)});
hold({...original,extra:'secret'},pins);
hold({...original,ledger:'{PRIVATE_PARSE_MARKER'});
hold({...original,ledger:original.ledger.replace('"id":"MC-T001"','"id":"MC-T999","\\u0069d":"MC-T001"')});
hold({...original,ledger:original.ledger.replace('"state":"open"','"state":"verified","state":"open"')});
hold({...original,board:original.board.replace('Dependencies: MC-T001.','Dependencies: none.')});
hold({...original,board:original.board.replace('Requirements: MC-R001.','Requirements: MC-R001, MC-R001.')});
for(const f of [x=>x.tasks.push(copy(x.tasks[0])),
 x=>x.tasks[0].depends_on=['MC-T999'],
 x=>x.tasks[0].depends_on=['MC-T002'],
 x=>x.tasks[0].depends_on=['MC-T001'],
 x=>x.tasks[0].state='verified',
 x=>x.tasks[0].state='ready',
 x=>x.tasks[1].depends_on=['MC-T001','MC-T001'],
 x=>x.tasks.pop()]){
 const v=copy(fixture);f(v);hold(textsFor(v));
}
const reorder=copy(fixture);reorder.tasks.reverse();
const sorted=check(textsFor(reorder));
assert.deepEqual(sorted.rows,held.rows);assert.deepEqual(sorted.counts,held.counts);
const nested=copy(fixture);nested.tasks.push(makeTask('MC-T009','open',[],{parent_task:'MC-T001'}));
const hierarchy=check(textsFor(nested));
assert.equal(hierarchy.parent_child_relationships_declared,true);
assert.match(hierarchy.scope,/NOT_PORTFOLIO_DENOMINATOR/);
assert.equal(hierarchy.counts.registered_ids_total,9);
// Pinned source is never a source completeness or live readiness assertion.
const nativeRead=fs.readFileSync,nativeStat=fs.statSync;
try{
 fs.readFileSync=fs.statSync=()=>{throw new Error('unexpected external file access');};
 assert.deepEqual(check(textsFor()),held);
}finally{fs.readFileSync=nativeRead;fs.statSync=nativeStat;}
console.log('Declared dependency review: '+cases+' synthetic cases PASS; no readiness or authority inferred.');
