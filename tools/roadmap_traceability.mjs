// Candidate structural gate; not evidence authentication.
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
export function validate(cur,prior,spec,board){
 const e=[],bad=s=>e.push(s),filled=x=>typeof x==="string"&&x.trim().length>0,arr=x=>Array.isArray(x)?x:[];
 const terminal=new Set(["verified","cancelled","superseded"]),states=new Set(["open","in_progress","implemented","blocked","waiting_external","deferred",...terminal]);
 const index=(xs,kind)=>{const m=new Map();for(const x of arr(xs)){if(!x||!filled(x.id)||m.has(x.id)){bad(kind+" missing/duplicate ID");continue;}m.set(x.id,x);}if(!m.size)bad(kind+" empty");return m;};
 if(cur?.schema!=="arvectum.company.roadmap-traceability-candidate/1"||prior?.schema!==cur?.schema)bad("schema/baseline");
 const r=index(cur?.requirements,"requirements"),t=index(cur?.tasks,"tasks"),milestones=new Set(arr(cur?.milestones)),coverage=new Set();
 const admissible=x=>!["cancelled","superseded"].includes(x.state);
 const proof=x=>Array.isArray(x.evidence)&&x.evidence.length>0&&x.evidence.every(z=>filled(z?.ref)&&filled(z?.criterion)&&filled(z?.version)&&z?.outcome==="pass");
 for(const [id,x] of r){if(!filled(x.source)||!filled(x.description)||!states.has(x.state))bad(id+" metadata");}
 for(const [id,x] of t){
  if(!filled(x.description)||!milestones.has(x.milestone)||!states.has(x.state))bad(id+" metadata");
  if(!Array.isArray(x.requirements)||!x.requirements.length)bad(id+" orphan");
  for(const q of arr(x.requirements)){if(!r.has(q))bad(id+" unknown requirement "+q);else if(admissible(x))coverage.add(q);}
  if(!Array.isArray(x.depends_on)||new Set(arr(x.depends_on)).size!==arr(x.depends_on).length)bad(id+" invalid dependencies");
  for(const d of arr(x.depends_on)){if(!t.has(d)||d===id)bad(id+" invalid dependency "+d);if(x.state==="verified"&&t.get(d)?.state!=="verified")bad(id+" dependency unverified");}
  if(x.parent_task!=null&&(!filled(x.parent_task)||x.parent_task===id||!t.has(x.parent_task)))bad(id+" invalid parent task");
  if(x.parent_task!=null&&t.has(x.parent_task)&&t.get(x.parent_task).milestone!==x.milestone)bad(id+" parent milestone mismatch");
  if(x.state==="verified"&&[...t.values()].some(child=>child.parent_task===id&&admissible(child)&&child.state!=="verified"))bad(id+" open child task");
  if(x.state==="verified"&&!proof(x))bad(id+" no pinned PASS evidence");
 }
 for(const [id,x] of r){if(admissible(x)&&!coverage.has(id))bad(id+" uncovered");if(x.state==="verified"&&(!proof(x)||[...t.values()].some(z=>admissible(z)&&arr(z.requirements).includes(id)&&z.state!=="verified")))bad(id+" unverified requirement");}
 for(const [m,old] of [[r,prior?.requirements],[t,prior?.tasks]]){
  for(const [id,x] of m){
   if(!admissible(x)&&(!filled(x.disposition_reason)||!filled(x.decision_ref)))bad(id+" disposition lacks decision");
   if(x.state==="superseded"){let z=x,seen=new Set([id]);while(z?.state==="superseded"){if(!filled(z.successor)||!m.has(z.successor)||seen.has(z.successor)){bad(id+" invalid successor");break;}seen.add(z.successor);z=m.get(z.successor);}}
  }
  for(const [id,x] of index(old,"baseline")){const n=m.get(id);if(!n){bad(id+" lost");continue;}const norm=v=>Array.isArray(v)?[...v].sort().join("\u0000"):String(v??"");if((x.description!==n.description||["source","milestone","parent_task","requirements","depends_on"].some(k=>norm(x[k])!==norm(n[k])))&&(!filled(n.change_ref)||!filled(n.change_reason)))bad(id+" untracked scope/link change");if(terminal.has(x.state)&&!terminal.has(n.state)&&(!filled(n.reopen_ref)||!filled(n.reopen_reason)))bad(id+" untracked reopen");}
 }
 for(const [id,x] of t){const seen=new Set([id]);let p=x.parent_task;while(p!=null&&t.has(p)){if(seen.has(p)){bad(id+" parent cycle");break;}seen.add(p);p=t.get(p).parent_task;}}
 const done=new Set(),active=new Set();function visit(id){if(active.has(id)){bad(id+" dependency cycle");return;}if(done.has(id)||!t.has(id))return;active.add(id);for(const d of arr(t.get(id).depends_on))visit(d);active.delete(id);done.add(id);}for(const id of t.keys())visit(id);
 const ids=[...spec.matchAll(/^- (MC-R\d+)\b/gm)].map(m=>m[1]);if(ids.length!==r.size||new Set(ids).size!==ids.length||ids.some(i=>!r.has(i)))bad("spec/ledger mismatch");
 const rows=[...board.matchAll(/^- \[([ xX])\][ \t]+(MC-T\S*)([^\r\n]*)\r?$/gim)];
 if(rows.length!==t.size||new Set(rows.map(m=>m[2])).size!==rows.length||rows.some(m=>!t.has(m[2])||(m[1].toLowerCase()==="x")!==(t.get(m[2]).state==="verified")))bad("task board mismatch");
 // The MC board has explicit link declarations; missing/malformed is not none.
 const sameLinks=(seen,expected)=>Array.isArray(expected)&&
  new Set(seen).size===seen.length&&new Set(expected).size===expected.length&&
  seen.length===expected.length&&seen.every(x=>expected.includes(x));
 for(const [, ,id,body] of rows){
  const task=t.get(id);if(!task)continue;
  const fields=body.match(/(?:^|[^\S\r\n])Requirements:\s+(MC-R\d+(?:,\s*MC-R\d+)*)\.\s+Dependencies:\s+(none|MC-T\d+(?:,\s*MC-T\d+)*)\.\s*$/);
  if(!fields||[...body.matchAll(/(?:^|[^\S\r\n])(?:Requirements|Dependencies)[^\S\r\n]*:/gi)].length!==2){
   bad(id+" malformed or missing task board link declarations");continue;
  }
  const requirements=fields[1].split(/,\s*/),dependencies=fields[2]==="none"?[]:fields[2].split(/,\s*/);
  if(!sameLinks(requirements,task.requirements))bad(id+" task board requirements mismatch");
  if(!sameLinks(dependencies,task.depends_on))bad(id+" task board dependencies mismatch");
 }
 return e;
}

// Review-only source-inventory adapter. It intentionally does not turn refs,
// repository observations, or unknowns into verified business/task states.
// IDs are stable inventory anchors, not canonical Company/OS assignment IDs.
const inventorySchema="arvectum.company.mc-roadmap-source-inventory-candidate/1";
const textValue=v=>typeof v==="string"&&v.trim().length>0;
const oid=v=>typeof v==="string"&&/^[a-f0-9]{40}$/.test(v);
const digest=v=>typeof v==="string"&&/^[a-f0-9]{64}$/.test(v);
const validRepo=v=>typeof v==="string"&&/^[A-Za-z0-9_.-]{1,96}$/.test(v)&&![".",".."].includes(v);
const validPath=v=>textValue(v)&&!v.includes("\\")&&!v.startsWith("/")&&v.split("/").every(x=>x!==""&&x!=="."&&x!=="..");
const scopeValues=new Set(["canonical_commit","isolated_local_commit","local_uncommitted_hash_qualified","local_commit","qa_branch","design_branch"]);
const projectKey=label=>"review-project:"+JSON.stringify(label);
const refKey=(label,kind,ref)=>"review-source:"+JSON.stringify([label,kind,ref.repo,ref.path,...(kind==="historical"?[ref.scope,ref.ref]:[])]);
const stableJSON=v=>v&&typeof v==="object"
 ?(Array.isArray(v)?"["+v.map(stableJSON).join(",")+"]":"{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+stableJSON(v[k])).join(",")+"}")
 :JSON.stringify(v);
const shape=(obj,required,optional=[])=>obj!==null&&typeof obj==="object"&&!Array.isArray(obj)&&
 required.every(k=>Object.hasOwn(obj,k))&&Object.keys(obj).every(k=>required.includes(k)||optional.includes(k));
const dateOnly=v=>typeof v==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&!Number.isNaN(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v;
export function validateSourceInventoryCandidate(input, prior=null){
 const errors=[],bad=x=>errors.push(x);
 if(!input||input.schema!==inventorySchema||input.status!=="review_only_partial"){bad("inventory schema/status");return errors;}
 if(!shape(input,["schema","status","as_of","baseline","company_main_commit","complete_company_coverage","counts","execution_authorized","actual_acceptance_verified","legacy_source_manifest","notes","projects","repository_observations","unobserved"]))bad("inventory fields");
 if(input.complete_company_coverage!==false||input.execution_authorized!==false||input.actual_acceptance_verified!==false)bad("inventory is review only");
 if(!oid(input.company_main_commit)||!dateOnly(input.as_of)||!shape(input.baseline,["path","sha256","as_of"])||
    !digest(input.baseline?.sha256)||!validPath(input.baseline?.path)||!dateOnly(input.baseline?.as_of))bad("inventory provenance");
 if(!shape(input.legacy_source_manifest,["path","projects","sha256"])||!validPath(input.legacy_source_manifest?.path)||
    !digest(input.legacy_source_manifest?.sha256)||!Number.isSafeInteger(input.legacy_source_manifest?.projects)||input.legacy_source_manifest.projects<0)bad("legacy source manifest");
 if(!Array.isArray(input.notes)||!input.notes.length||!input.notes.every(textValue))bad("inventory provenance notes");
 if(!Array.isArray(input.unobserved)||!input.unobserved.length||!input.unobserved.every(textValue))bad("missing explicit unknown coverage");
 if(!Array.isArray(input.projects)||!input.projects.length||!Array.isArray(input.repository_observations)){bad("inventory arrays");return errors;}
 const repos=new Map(),projects=new Map(),sources=new Map();
 for(const r of input.repository_observations){
  if(!r||!validRepo(r.repository)||repos.has(r.repository)){bad("repository identity");continue;}
  if(!shape(r,["repository","local_main","cached_origin_main","remote_current_verified"])||r.remote_current_verified!==false||![r.local_main,r.cached_origin_main].every(x=>x===null||oid(x)))bad("repository observation");
  repos.set(r.repository,r);
 }
 function observed(x){
  if(!x||typeof x!=="object") {bad("source observation missing");return false;}
  if(x.state==="unknown"){
   if(!textValue(x.reason)||!shape(x,["state","reason"]))bad("unknown observation has no valid reason or has claimed evidence");
   return false;
  }
  if(x.state!=="local_blob_observed"){bad("invalid source observation state");return false;}
  if(!shape(x,["state","commit","blob_oid","sha256","bytes","last_path_commit_at"])||!oid(x.commit)||!oid(x.blob_oid)||!digest(x.sha256)||!Number.isSafeInteger(x.bytes)||x.bytes<0||
     !(x.last_path_commit_at===null||(typeof x.last_path_commit_at==="string"&&!Number.isNaN(Date.parse(x.last_path_commit_at)))))bad("invalid observed source evidence");
  return true;
 }
 const counts={baseline_projects:0,projects_total:input.projects.length,historical_refs:0,
  baseline_objects_observed:0,historical_main_paths_observed:0,historical_main_paths_unknown:0,
  new_roadmap_candidates:0,candidate_main_paths_observed:0};
 for(const p of input.projects){
  if(!p||!textValue(p.label)||p.label!==p.label.trim()||projects.has(p.label)){bad("project identity/duplicate");continue;}
  if(!shape(p,["label","source_basis","source_as_of","owner","business_stage","acceptance_verified","historical_refs","new_roadmap_candidates"])||!textValue(p.source_basis)||!dateOnly(p.source_as_of)||p.business_stage!=="unknown_not_reassessed"||p.acceptance_verified!==false||p.owner!==null)bad("project status/provenance");
  if(!Array.isArray(p.historical_refs)||!Array.isArray(p.new_roadmap_candidates)){bad("project source arrays");continue;}
  projects.set(p.label,p);
  if(p.source_basis==="existing_2026-11-20_baseline")counts.baseline_projects++;
  const oldPaths=new Set();
  for(const r of p.historical_refs){
   counts.historical_refs++;
   const b=r?.baseline_ref;
   if(!b||!shape(r,["baseline_ref","baseline_object_observation","current_path_observation","current_path_authority"])||!repos.has(b.repo)||!validPath(b.path)||!scopeValues.has(b.scope)||!textValue(b.ref)||!shape(b,["repo","path","scope","ref"],["sha256"])||!(b.sha256===undefined||b.sha256===null||digest(b.sha256))){bad("historical source identity");continue;}
   const id=refKey(p.label,"historical",b);
   if(sources.has(id))bad("source identity/duplicate");
   sources.set(id,b);
   oldPaths.add(JSON.stringify([b.repo,b.path]));
   if(r.current_path_authority!=="local_path_evidence_only_not_admitted")bad("historical source authority");
   if(observed(r.baseline_object_observation)){
    counts.baseline_objects_observed++;
    if(!oid(b.ref)||r.baseline_object_observation.commit!==b.ref)bad("historical revision not exact");
    if(b.sha256!=null&&r.baseline_object_observation.sha256!==b.sha256)bad("historical pinned fingerprint mismatch");
   }
   if(observed(r.current_path_observation)){
    counts.historical_main_paths_observed++;
    if(r.current_path_observation.commit!==repos.get(b.repo).local_main)bad("source not bound to local main");
   }else counts.historical_main_paths_unknown++;
  }
  for(const r of p.new_roadmap_candidates){
   counts.new_roadmap_candidates++;
   if(!r||!shape(r,["repo","path","reason","current_path_observation","current_path_authority"])||!repos.has(r.repo)||!validPath(r.path)||!textValue(r.reason)){bad("candidate source identity");continue;}
   const id=refKey(p.label,"candidate",r);
   if(sources.has(id)||oldPaths.has(JSON.stringify([r.repo,r.path])))bad("source identity/duplicate");
   sources.set(id,r);
   if(r.current_path_authority!=="candidate_not_canonical_admission")bad("candidate source authority");
   if(observed(r.current_path_observation)){
    counts.candidate_main_paths_observed++;
    if(r.current_path_observation.commit!==repos.get(r.repo).local_main)bad("source not bound to local main");
   }
  }
 }
 if(!shape(input.counts,Object.keys(counts))||Object.keys(counts).some(k=>input.counts[k]!==counts[k]))bad("inventory count mismatch");
 if(prior!==null){
  if(validateSourceInventoryCandidate(prior).length)bad("invalid prior inventory");
  else {
   if(stableJSON(input.baseline)!==stableJSON(prior.baseline))bad("prior baseline changed");
   if(stableJSON(input.legacy_source_manifest)!==stableJSON(prior.legacy_source_manifest))bad("prior legacy manifest changed");
   if(input.as_of!==prior.as_of||stableJSON(input.notes)!==stableJSON(prior.notes))bad("prior inventory provenance changed");
   if(stableJSON(input.unobserved)!==stableJSON(prior.unobserved))bad("prior unknown coverage changed");
   for(const p of prior.projects){
   const curProject=projects.get(p.label);
   if(!curProject)bad("prior project lost");
   else if(curProject.source_basis!==p.source_basis||curProject.source_as_of!==p.source_as_of)bad("prior project provenance changed");
   for(const r of p.historical_refs){
    const old=r.baseline_ref,cur=sources.get(refKey(p.label,"historical",old));
    if(!cur||stableJSON(cur)!==stableJSON(old))bad("prior historical reference lost or changed");
   }
   for(const r of p.new_roadmap_candidates)if(!sources.has(refKey(p.label,"candidate",r)))bad("prior candidate reference lost");
   }
  }
 }
 return errors;
}
export function normalizeSourceInventoryCandidate(input,prior=null){
 const errors=validateSourceInventoryCandidate(input,prior);
 if(errors.length)throw new TypeError(errors.join("; "));
 const clone=x=>JSON.parse(JSON.stringify(x)),byKey=k=>(a,b)=>a[k]===b[k]?0:a[k]<b[k]?-1:1;
 return {schema:"arvectum.company.mc-roadmap-source-index-candidate/1",status:"review_only_partial",
  complete_company_coverage:false,execution_authorized:false,actual_acceptance_verified:false,
  as_of:input.as_of,company_main_commit:input.company_main_commit,baseline:clone(input.baseline),
  legacy_source_manifest:clone(input.legacy_source_manifest),notes:clone(input.notes),counts:{...input.counts},
  unobserved:clone(input.unobserved),repository_observations:clone(input.repository_observations).sort(byKey("repository")),
  projects:input.projects.map(p=>({project_id:projectKey(p.label),label:p.label,source_basis:p.source_basis,source_as_of:p.source_as_of,
   owner:p.owner,business_stage:p.business_stage,acceptance_verified:false,
   source_refs:[...p.historical_refs.map(r=>({source_id:refKey(p.label,"historical",r.baseline_ref),source:clone(r)})),
    ...p.new_roadmap_candidates.map(r=>({source_id:refKey(p.label,"candidate",r),source:clone(r)}))].sort(byKey("source_id"))})).sort(byKey("project_id"))};
}

// Explicit offline CLI adapter; result goes only to stdout, never to storage.
function runSourceIndexCLI(args){
 if(args.length<1||args.length>2||args.some(p=>!textValue(p)||p.startsWith("--"))){
  console.error("Usage: node tools/roadmap_traceability.mjs --source-index CURRENT [PRIOR]");return 2;
 }
 const readJSON=p=>{
  if(!fs.statSync(p).isFile())throw new TypeError("not a regular file");
  return JSON.parse(fs.readFileSync(p,"utf8"));
 };
 let input,prior=null;
 try{input=readJSON(args[0]);if(args.length===2){prior=readJSON(args[1]);if(prior===null)throw new TypeError("null prior");}}
 catch{console.error("Source inventory input must be readable regular JSON files; an explicit prior cannot be null.");return 1;}
 try{
  const errors=validateSourceInventoryCandidate(input,prior);
  if(errors.length){console.error("Source inventory validation failed: "+errors.join("; "));return 1;}
  console.log(JSON.stringify(normalizeSourceInventoryCandidate(input,prior)));
  return 0;
 }catch{console.error("Source inventory validation failed.");return 1;}
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){const args=process.argv.slice(2);if(args[0]==="--source-index"){process.exitCode=runSourceIndexCLI(args.slice(1));}else{const [current,baseline,spec,board]=args;if(!current||!baseline||!spec||!board){console.error('Usage: node tools/roadmap_traceability.mjs CURRENT BASELINE SPEC TASKS');process.exit(2);}const read=p=>fs.readFileSync(p,'utf8');const errors=validate(JSON.parse(read(current)),JSON.parse(read(baseline)),read(spec),read(board));if(errors.length){console.error(errors.join('\n'));process.exit(1);}console.log('Structural PASS only; source completeness and actual acceptance not established.');}}
