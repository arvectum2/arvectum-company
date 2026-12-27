import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {validate,validateSourceInventoryCandidate,normalizeSourceInventoryCandidate} from '../tools/roadmap_traceability.mjs';
const dir='specs/001-mission-control-roadmap-traceability';const ledger=JSON.parse(fs.readFileSync(dir+'/traceability.json','utf8'));const spec=fs.readFileSync(dir+'/spec.md','utf8');const board=fs.readFileSync(dir+'/tasks.md','utf8');const clone=x=>JSON.parse(JSON.stringify(x));
const cases=[["valid",x=>{},false],
["lost task",x=>x.tasks.pop(),true],
["lost req",x=>x.requirements.pop(),true],
["orphan",x=>x.tasks[0].requirements=[],true],
["duplicate",x=>x.tasks.push(clone(x.tasks[0])),true],
["bad dependency",x=>x.tasks[0].depends_on=["MISSING"],true],
["cycle",x=>x.tasks[0].depends_on=["MC-T009"],true],
["false complete",x=>x.tasks[0].state="verified",true],
["cancellation",x=>x.tasks[0].state="cancelled",true],
["rewrite",x=>x.tasks[0].description="changed",true],
["false req",x=>x.requirements[0].state="verified",true]];
for(const[n,f,b]of cases){const x=clone(ledger);f(x);assert.equal(Boolean(validate(x,ledger,spec,board).length),b,n);}
assert.ok(validate(ledger,ledger,spec,board.replace('[ ] MC-T001','[x] MC-T001')).length);const nested=clone(ledger);nested.tasks.push({id:'MC-T999',milestone:'inventory',parent_task:'MC-T001',requirements:['MC-R001'],depends_on:[],description:'Nested criterion',state:'open',evidence:[]});
const nestedBoard=board+'\n- [ ] MC-T999 nested. Requirements: MC-R001. Dependencies: none.\n';
assert.deepEqual(validate(nested,ledger,spec,nestedBoard),[],'valid nested task');
const missing=clone(nested);missing.tasks.pop();assert.ok(validate(missing,nested,spec,board).some(x=>x.includes('MC-T999 lost')),'deleted child');
const early=clone(nested);early.tasks[0].state='verified';early.tasks[0].evidence=[{ref:'fixture',criterion:'fixture',version:'v1',outcome:'pass'}];assert.ok(validate(early,nested,spec,nestedBoard.replace('[ ] MC-T001','[x] MC-T001')).some(x=>x.includes('open child')),'parent closure');
const cycle=clone(nested);cycle.tasks[0].parent_task='MC-T999';assert.ok(validate(cycle,nested,spec,nestedBoard).some(x=>x.includes('parent cycle')),'parent cycle');
const moved=clone(nested);moved.tasks.at(-1).parent_task='MC-T002';assert.ok(validate(moved,nested,spec,nestedBoard).some(x=>x.includes('untracked scope/link change')),'silent reparent');
const unlink=clone(ledger);unlink.tasks[0].requirements=['MC-R001'];assert.ok(validate(unlink,ledger,spec,board).some(x=>x.includes('untracked scope/link change')),'silent unlink');
console.log('18 structural cases PASS');

const boardLines=(id,rewrite)=>board.replace(new RegExp('(^- \\[ \\] '+id+'\\b[^\\r\\n]*$)','m'),rewrite);
for(const [name,id,rewrite,error] of [
 ["wrong requirement","MC-T010",s=>s.replace("MC-R001, MC-R011, MC-R014","MC-R001, MC-R011, MC-R013"),"requirements mismatch"],
 ["missing dependency by explicit none","MC-T010",s=>s.replace("Dependencies: MC-T001.","Dependencies: none."),"dependencies mismatch"],
 ["wrong dependency","MC-T010",s=>s.replace("Dependencies: MC-T001.","Dependencies: MC-T009."),"dependencies mismatch"],
 ["duplicate requirement","MC-T010",s=>s.replace("MC-R001, MC-R011, MC-R014","MC-R001, MC-R011, MC-R011"),"requirements mismatch"],
 ["duplicate dependency","MC-T010",s=>s.replace("Dependencies: MC-T001.","Dependencies: MC-T001, MC-T001."),"dependencies mismatch"],
 ["absent dependency declaration","MC-T010",s=>s.replace(" Dependencies: MC-T001.",""),"malformed or missing"],
 ["absent requirement declaration","MC-T010",s=>s.replace("Requirements: MC-R001, MC-R011, MC-R014. ",""),"malformed or missing"],
 ["malformed dependency","MC-T010",s=>s.replace("Dependencies: MC-T001.","Dependencies: unknown."),"malformed or missing"],
 ["ambiguous repeated field","MC-T010",s=>s.replace("Requirements:","Requirements: MC-R001. Requirements:"),"malformed or missing"],
 ["whitespace near declaration","MC-T010",s=>s.replace("Requirements:","Dependencies : none. Requirements:"),"malformed or missing"],
 ["NBSP near declaration","MC-T010",s=>s.replace("Requirements:","Dependencies\u00a0: none. Requirements:"),"malformed or missing"],
 ["lowercase near declaration","MC-T010",s=>s.replace("Requirements:","dependencies: MC-T009. Requirements:"),"malformed or missing"],
 ["invented prerequisite","MC-T001",s=>s.replace("Dependencies: none.","Dependencies: MC-T002."),"dependencies mismatch"],
]){
 const mutated=boardLines(id,rewrite);assert.notEqual(mutated,board,name);
 assert.ok(validate(ledger,ledger,spec,mutated).some(x=>x.includes(id)&&x.includes(error)),name);
}
const reorderedLinks=boardLines("MC-T006",s=>s.replace("MC-R003, MC-R007, MC-R008","MC-R008, MC-R003, MC-R007").replace("MC-T003, MC-T004","MC-T004, MC-T003"));
assert.notEqual(reorderedLinks,board);
assert.deepEqual(validate(ledger,ledger,spec,reorderedLinks),[],"declared order is not semantics");
assert.deepEqual(validate(ledger,ledger,spec,board.replace(/\n/g,"\r\n")),[],"CRLF task board");
for(const token of ["MC-T010-extra","mc-t010"]){
 const near=board.replace("- [ ] MC-T010 ","- [ ] "+token+" ");
 assert.notEqual(near,board);
 assert.ok(validate(ledger,ledger,spec,near).includes("task board mismatch"),"wrong task ID token");
}
const malformedExtra=board+"\n- [ ] MC-T010-extra duplicate. Requirements: MC-R001. Dependencies: none.\n";
assert.ok(validate(ledger,ledger,spec,malformedExtra).includes("task board mismatch"),"extra near-anchor");
const legitimateProse=boardLines("MC-T010",s=>s.replace("Requirements:","Mention pre-dependencies: notes and requirements without a colon. Requirements:"));
assert.deepEqual(validate(ledger,ledger,spec,legitimateProse),[],"unrelated prose is not a declaration");
const extraSpacing=board+"\n- [ ]  MC-T010-duplicate Requirements: MC-R001. Dependencies: none.\n";
assert.ok(validate(ledger,ledger,spec,extraSpacing).includes("task board mismatch"),"near anchor with two spaces after checkbox");
const validSpacing=board.replace("- [ ] MC-T010 ","- [ ]  MC-T010 ");
assert.deepEqual(validate(ledger,ledger,spec,validSpacing),[],"valid Markdown spacing after checkbox");
console.log("MC board link consistency: 17 negative and 4 compatibility cases PASS");


// Synthetic portfolio inventory only. The original ledger test above remains unchanged.
const H="a".repeat(40),B="b".repeat(40),D="c".repeat(64);
const o=(commit=H)=>({state:"local_blob_observed",commit,blob_oid:B,sha256:D,bytes:123,last_path_commit_at:"2026-12-25T00:00:00Z"});
const u=()=>({state:"unknown",reason:"not_observed"});
const hist=(repo,path,scope,ref,prior,current)=>({baseline_ref:{repo,path,scope,ref},baseline_object_observation:prior,current_path_observation:current,current_path_authority:"local_path_evidence_only_not_admitted"});
const cand=(repo,path,current)=>({repo,path,reason:"synthetic candidate",current_path_observation:current,current_path_authority:"candidate_not_canonical_admission"});
const project=(label,historical_refs,new_roadmap_candidates=[],basis="existing_2026-11-20_baseline")=>({label,source_basis:basis,source_as_of:"2026-11-20",owner:null,business_stage:"unknown_not_reassessed",acceptance_verified:false,historical_refs,new_roadmap_candidates});
const inventory={schema:"arvectum.company.mc-roadmap-source-inventory-candidate/1",status:"review_only_partial",company_main_commit:H,
 as_of:"2026-12-25",legacy_source_manifest:{path:"legacy.json",sha256:D,projects:14},notes:["synthetic provenance"],
 baseline:{path:"baseline.json",sha256:D,as_of:"2026-11-20"},complete_company_coverage:false,execution_authorized:false,actual_acceptance_verified:false,unobserved:["synthetic archives not observed"],
 repository_observations:[{repository:"alpha",local_main:H,cached_origin_main:null,remote_current_verified:false},{repository:"missing",local_main:null,cached_origin_main:null,remote_current_verified:false}],
 projects:[project("Alpha",[hist("alpha","ROADMAP.md","canonical_commit",H,o(),o()),hist("alpha","ROADMAP.md","isolated_local_commit","a".repeat(38),u(),o())]),
 project("Missing",[hist("missing","ROADMAP.md","canonical_commit",H,u(),u())]),
 project("New source",[],[cand("alpha","NEW_ROADMAP.md",o())],"company_main_2026-12-17_section13"),
 ...Array.from({length:20},(_,i)=>project("Synthetic "+(i+4),[hist("missing","SOURCE-"+i+".md","local_commit",H,u(),u())]))]};
function countRefs(d){
 const h=d.projects.flatMap(p=>p.historical_refs),n=d.projects.flatMap(p=>p.new_roadmap_candidates);
 d.counts={baseline_projects:d.projects.filter(p=>p.source_basis==="existing_2026-11-20_baseline").length,projects_total:d.projects.length,historical_refs:h.length,
  baseline_objects_observed:h.filter(r=>r.baseline_object_observation.state==="local_blob_observed").length,
  historical_main_paths_observed:h.filter(r=>r.current_path_observation.state==="local_blob_observed").length,
  historical_main_paths_unknown:h.filter(r=>r.current_path_observation.state==="unknown").length,
  new_roadmap_candidates:n.length,candidate_main_paths_observed:n.filter(r=>r.current_path_observation.state==="local_blob_observed").length};
 return d;
}
inventory.projects[0].historical_refs[0].baseline_ref.sha256=D;
countRefs(inventory);
assert.equal(inventory.projects.length,23);
assert.deepEqual(validateSourceInventoryCandidate(inventory),[]);
const normalized=normalizeSourceInventoryCandidate(inventory);
assert.equal(normalized.projects.length,23);
assert.equal(normalized.counts.historical_refs,23);
assert.equal(normalized.counts.historical_main_paths_unknown,21);
assert.equal(normalized.actual_acceptance_verified,false);
assert.deepEqual(normalized.unobserved,inventory.unobserved);
assert.equal(normalized.as_of,inventory.as_of);
assert.deepEqual(normalized.legacy_source_manifest,inventory.legacy_source_manifest);
assert.deepEqual(normalized.notes,inventory.notes);
const alpha=normalized.projects.find(p=>p.label==="Alpha"),badRef=alpha.source_refs.find(r=>r.source.baseline_ref.ref.length===38);
assert.equal(badRef.source.baseline_ref.ref,"a".repeat(38));
assert.equal(badRef.source.baseline_object_observation.state,"unknown");
assert.equal(new Set(alpha.source_refs.map(r=>r.source_id)).size,2,"same path, distinct historical provenance");
const reordered=clone(inventory);reordered.projects.reverse();reordered.repository_observations.reverse();reordered.projects.find(p=>p.label==="Alpha").historical_refs.reverse();
assert.deepEqual(normalizeSourceInventoryCandidate(reordered,inventory),normalized,"stable IDs/order and saved original refs");
const negative=[
 ["duplicate project",d=>d.projects.push(clone(d.projects[0]))],
 ["duplicate ref",d=>d.projects[0].historical_refs.push(clone(d.projects[0].historical_refs[0]))],
 ["candidate duplicates historical",d=>d.projects[0].new_roadmap_candidates.push(cand("alpha","ROADMAP.md",o()))],
 ["invalid business status",d=>d.projects[0].business_stage="verified"],
 ["invalid source status",d=>d.projects[0].historical_refs[0].current_path_observation.state="ready"],
 ["unknown fake hash",d=>d.projects[0].historical_refs[1].baseline_object_observation.sha256=D],
 ["unknown missing reason",d=>delete d.projects[0].historical_refs[1].baseline_object_observation.reason],
 ["false local main",d=>d.projects[0].historical_refs[0].current_path_observation.commit=B],
 ["malformed observed prior",d=>d.projects[0].historical_refs[1].baseline_object_observation=o()],
 ["invalid scope",d=>d.projects[0].historical_refs[0].baseline_ref.scope="verified"],
 ["false remote fact",d=>d.repository_observations[0].remote_current_verified=true],
 ["false authority",d=>d.execution_authorized=true],
 ["false completeness",d=>d.complete_company_coverage=true],
 ["false candidate authority",d=>d.projects[2].new_roadmap_candidates[0].current_path_authority="admitted"],
 ["observed injected status",d=>d.projects[0].historical_refs[0].current_path_observation.verified=true],
 ["source injected authority",d=>d.projects[0].historical_refs[0].accepted=true],
 ["missing explicit unknown coverage",d=>d.unobserved=[]],
 ["ambiguous whitespace label",d=>d.projects[0].label+=" "],
 ["injected repository status",d=>d.repository_observations[0].execution_authorized=true],
 ["injected baseline acceptance",d=>d.baseline.actual_acceptance_verified=true],
 ["pinned fingerprint mismatch",d=>d.projects[0].historical_refs[0].baseline_object_observation.sha256="f".repeat(64)],
 ["invented owner",d=>d.projects[0].owner="invented"],
 ["injected project status",d=>d.projects[0].execution_authorized=true],
 ["injected root field",d=>d.verified=true],
 ["missing legacy manifest",d=>delete d.legacy_source_manifest],
 ["injected legacy field",d=>d.legacy_source_manifest.verified=true],
 ["missing provenance notes",d=>delete d.notes],
 ["missing snapshot date",d=>delete d.as_of],
 ["bad count",d=>d.counts.projects_total=999]
];
for(const [name,mut] of negative){const d=clone(inventory);mut(d);if(name!=="bad count")countRefs(d);assert.ok(validateSourceInventoryCandidate(d).length,name);assert.throws(()=>normalizeSourceInventoryCandidate(d),TypeError,name);}
const removed=clone(inventory);removed.projects.pop();countRefs(removed);assert.ok(validateSourceInventoryCandidate(removed,inventory).includes("prior project lost"));
const dropped=clone(inventory);dropped.projects[0].historical_refs.pop();countRefs(dropped);assert.ok(validateSourceInventoryCandidate(dropped,inventory).includes("prior historical reference lost or changed"));
const changed=clone(inventory);changed.projects[0].historical_refs[0].baseline_ref.sha256="f".repeat(64);countRefs(changed);assert.ok(validateSourceInventoryCandidate(changed,inventory).includes("prior historical reference lost or changed"));
const droppedCandidate=clone(inventory);droppedCandidate.projects[2].new_roadmap_candidates.pop();countRefs(droppedCandidate);assert.ok(validateSourceInventoryCandidate(droppedCandidate,inventory).includes("prior candidate reference lost"));
const changedBasis=clone(inventory);changedBasis.projects[0].source_as_of="2026-12-25";assert.ok(validateSourceInventoryCandidate(changedBasis,inventory).includes("prior project provenance changed"));
const changedBaseline=clone(inventory);changedBaseline.baseline.sha256="f".repeat(64);assert.ok(validateSourceInventoryCandidate(changedBaseline,inventory).includes("prior baseline changed"));
const changedUnknown=clone(inventory);changedUnknown.unobserved=["arbitrary"];assert.ok(validateSourceInventoryCandidate(changedUnknown,inventory).includes("prior unknown coverage changed"));
const changedManifest=clone(inventory);changedManifest.legacy_source_manifest.sha256="f".repeat(64);assert.ok(validateSourceInventoryCandidate(changedManifest,inventory).includes("prior legacy manifest changed"));
const droppedManifest=clone(inventory);delete droppedManifest.legacy_source_manifest;assert.ok(validateSourceInventoryCandidate(droppedManifest,inventory).includes("prior legacy manifest changed"));
const changedNotes=clone(inventory);changedNotes.notes=["arbitrary"];assert.ok(validateSourceInventoryCandidate(changedNotes,inventory).includes("prior inventory provenance changed"));
const changedDate=clone(inventory);changedDate.as_of="2026-12-26";assert.ok(validateSourceInventoryCandidate(changedDate,inventory).includes("prior inventory provenance changed"));
console.log("Source inventory: synthetic 23-project normalization, 29 negatives, 11 continuity controls PASS; no authority or task closure.");

// The CLI consumes only explicitly supplied files, emits stdout and preserves inputs.
const cliDir=fs.mkdtempSync(path.join(os.tmpdir(),"mc-source-index-test-"));
try{
 const file=(name,value)=>{const p=path.join(cliDir,name);fs.writeFileSync(p,JSON.stringify(value),{mode:0o600});return p;};
 const good=file("current.json",inventory),prior=file("prior.json",inventory),badPrior=file("bad-prior.json",changedUnknown);
 const invalid=clone(inventory);invalid.repository_observations[0].execution_authorized=true;
 const invalidPath=file("invalid.json",invalid),nullPrior=file("null.json",null),malformed=path.join(cliDir,"malformed.json");
 fs.writeFileSync(malformed,"{PRIVATE-PARSE-MARKER",{mode:0o600});
 const deeplyNested="[".repeat(12000)+'"PRIVATE-SCHEMA-MARKER"'+"]".repeat(12000);
 const deepCount=path.join(cliDir,"deep-count.json"),deepNotes=path.join(cliDir,"deep-notes.json");
 fs.writeFileSync(deepCount,JSON.stringify({...inventory,counts:{...inventory.counts,projects_total:"DEEP_MARKER"}}).replace('"DEEP_MARKER"',deeplyNested),{mode:0o600});
 fs.writeFileSync(deepNotes,JSON.stringify({...inventory,notes:["DEEP_MARKER"]}).replace('"DEEP_MARKER"',deeplyNested),{mode:0o600});
 const before=fs.readFileSync(good),priorBefore=fs.readFileSync(prior),names=fs.readdirSync(cliDir).sort();
 const run=(...args)=>spawnSync(process.execPath,["tools/roadmap_traceability.mjs",...args],{encoding:"utf8"});
 for(const args of [[good],[good,prior]]){
  const r=run("--source-index",...args);assert.equal(r.status,0,r.stderr);assert.equal(r.stderr,"");assert.deepEqual(JSON.parse(r.stdout),normalized);
 }
 const negatives=[
  [2,[]],[2,[good,prior,"extra"]],[1,[malformed]],[1,[invalidPath]],
  [1,[good,nullPrior]],[1,[good,badPrior]],[1,[path.join(cliDir,"absent.json")]],
  [1,[cliDir]],[1,[good,malformed]],[1,[deepCount]],[1,[deepNotes,prior]]
 ];
 for(const [status,args] of negatives){
  const r=run("--source-index",...args);assert.equal(r.status,status,r.stderr);assert.equal(r.stdout,"");assert.ok(r.stderr.length);assert.ok(!r.stderr.includes("PRIVATE-PARSE-MARKER"));assert.ok(!r.stderr.includes("PRIVATE-SCHEMA-MARKER"));assert.ok(!r.stderr.includes(cliDir));assert.doesNotMatch(r.stderr,/RangeError|TypeError|at file:|roadmap_traceability\.mjs:\d/);
 }
 const legacy=run(dir+"/traceability.json",dir+"/traceability.json",dir+"/spec.md",dir+"/tasks.md");
 assert.equal(legacy.status,0,legacy.stderr);assert.match(legacy.stdout,/Structural PASS only/);
 assert.deepEqual(fs.readFileSync(good),before);assert.deepEqual(fs.readFileSync(prior),priorBefore);assert.deepEqual(fs.readdirSync(cliDir).sort(),names);
 console.log("CLI: 2 positive, 11 negative, 1 legacy compatibility, inputs unmodified PASS");
}finally{fs.rmSync(cliDir,{recursive:true,force:true});}
