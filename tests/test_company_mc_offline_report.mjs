import {test} from "node:test";
import assert from "node:assert/strict";
import {runInNewContext} from "node:vm";
import {renderOfflineReport,runCli} from "../tools/company_mc_offline_report.mjs";

const REMOTE="public_remote_main_observed",ISOLATED="isolated_local_commit_not_canonical";
const UNKNOWN="source_unknown_or_shared_attribution";
function fixture(){
 const counts=Object.fromEntries(["native_boards_observed","open","checked_unverified",
  "unknown_duplicate_id","unparsed_marker_rows","strict_parser_pass",
  "strict_parser_hold","roadmap_sources_observed"].map(k=>[k,null]));
 const summary={projects:1,native_boards:null,marker_id_counts:{
  checked_unverified:null,open:null,unknown_duplicate_id:null},strict_pass:null,
  strict_hold:null,unparsed_marker_rows:null,roadmap_sources_observed:null,
  coverage_counts:{examined_native_boards_partial:0,no_native_board_observed_in_examined_path:0,[UNKNOWN]:1}};
 const empty=()=>({observed_projects:0,counts:{native_boards:null,open_markers:null,
  literal_definition_ids:null,unparsed_marker_rows:null},known_observations:{
  native_boards:0,open_markers:0,literal_definition_ids:0,unparsed_marker_rows:0}});
 const label="Example <Lab>";
 return {as_of:"2026-01-01",supplement_as_of:"2026-01-02",base_brief_sha256:"a".repeat(64),
  owner_priority_project:label,
  projection:{coverage:"partial",actual_acceptance_verified:false,complete_company_coverage:false,
   summary,cards:[{project_id:"fake-id",label,coverage:UNKNOWN,source_commit:null,counts,
    actual_acceptance_verified:false,remote_current_verified:false}]},
  supplement:{schema:"company.mc.source-supplements/1",base_brief_sha256:"a".repeat(64),
   remote_report_sha256:"b".repeat(64),local_summary:structuredClone(summary),
   projection:{coverage:"supplemental_partial",local_counts_modified:false,
    actual_acceptance_verified:false,complete_company_coverage:false,remote_current_verified:false,
    cards:[{project_id:"fake-id",label,supplements:[]}],summary:{[REMOTE]:empty(),[ISOLATED]:empty()}}}};
}
function capture(raw){
 const reads=[],out=[],err=[];
 return {reads,out,err,io:{read:path=>{reads.push(path);if(raw instanceof Error)throw raw;return raw;},
  write:body=>out.push(body),error:body=>err.push(body)}};
}

test("actual-shaped unknowns stay unknown; source data is not embedded",()=>{
 const value=fixture(),before=structuredClone(value),html=renderOfflineReport(value);
 assert.deepEqual(value,before);
 assert.equal((html.match(/<article class="card"/g)||[]).length,1);
 assert.match(html,/Example &lt;Lab&gt;/);
 assert.doesNotMatch(html,/<Lab>/);
 assert.match(html,/неизвестно<\/b><span>ID маркеров/);
 assert.match(html,/data-priority="yes"/);
 assert.match(html,/data-local-open="unknown" data-primary-observation="not_supplied"/);
 assert.doesNotMatch(html,/https?:\/\//);
 assert.doesNotMatch(html,/MAX2TG|1С Lab|AWM|Arvectum Work/);
 assert.throws(()=>renderOfflineReport({...value,owner_priority_project:"Missing"}));
});
test("single explicit path produces HTML only",()=>{
 const cap=capture(JSON.stringify(fixture()));
 assert.equal(runCli(["input.json"],cap.io),0);
 assert.deepEqual(cap.reads,["input.json"]);
 assert.equal(cap.out.length,1);
 assert.equal(cap.out[0],renderOfflineReport(fixture()));
 assert.deepEqual(cap.err,[]);
});
test("invalid args do not read or emit HTML",()=>{
 for(const args of [[],[""],[" "],["-"],["--help"],["a","b"]]){
  const cap=capture(null);
  assert.equal(runCli(args,cap.io),2);
  assert.equal(cap.reads.length,0);
  assert.equal(cap.out.length,0);
  assert.match(cap.err[0],/^Usage:/);
 }
});
test("unreadable, malformed and unbound inputs fail without partial stdout",()=>{
 const bad=fixture();bad.supplement.base_brief_sha256="c".repeat(64);
 for(const raw of [new Error("sensitive local path"),"{",JSON.stringify(bad)]){
  const cap=capture(raw);
  assert.equal(runCli(["input.json"],cap.io),1);
  assert.deepEqual(cap.reads,["input.json"]);
  assert.equal(cap.out.length,0);
  assert.equal(cap.err.length,1);
  assert.doesNotMatch(cap.err[0],/sensitive local path/);
 }
});

test("optional current refresh binds exact prior rows and keeps source scopes separate",()=>{
 const v=fixture(),known="known-id",label="Observed source",pin="c".repeat(40),remotePin="d".repeat(40);
 const counts={native_boards_observed:1,open:2,checked_unverified:3,unknown_duplicate_id:0,
  unparsed_marker_rows:1,strict_parser_pass:1,strict_parser_hold:0,roadmap_sources_observed:0};
 v.projection.cards.push({project_id:known,label,coverage:"examined_native_boards_partial",
  source_commit:pin,counts,actual_acceptance_verified:false,remote_current_verified:false});
 v.projection.summary={projects:2,native_boards:1,marker_id_counts:{checked_unverified:3,open:2,
  unknown_duplicate_id:0},strict_pass:1,strict_hold:0,unparsed_marker_rows:1,roadmap_sources_observed:0,
  coverage_counts:{examined_native_boards_partial:1,no_native_board_observed_in_examined_path:0,[UNKNOWN]:1}};
 v.supplement.local_summary=structuredClone(v.projection.summary);
 v.supplement.projection.cards.push({project_id:known,label,supplements:[]});
 v.supplement.projection.cards[0].supplements.push({project_id:"fake-id",source_id:"owner/example-work",
  source_scope:REMOTE,source_commit:remotePin,source_report_sha256:v.supplement.remote_report_sha256,
  counts:{native_boards:1,open_markers:4,literal_definition_ids:2,unparsed_marker_rows:0}});
 v.supplement.projection.summary[REMOTE]={observed_projects:1,
  counts:{native_boards:1,open_markers:4,literal_definition_ids:2,unparsed_marker_rows:0},
  known_observations:{native_boards:1,open_markers:1,literal_definition_ids:1,unparsed_marker_rows:1}};
 v.base_inventory_sha256="e".repeat(64);
 const pc={native_boards:1,checked_unverified:3,open:2,unknown_duplicate_id:0,unparsed_marker_rows:1};
 const sc={native_boards:1,open_markers:4,checked_unverified:null,unknown_duplicate_id:null,unparsed_marker_rows:null};
 const row={observed_utc:"2026-01-02T10:00:00.000Z",complete_project_coverage:false,actual_acceptance_verified:false};
 const refresh={schema:"company.mc.current-refresh/1",date:"2026-01-02",as_of:"2026-01-02T11:00:00.000Z",
  base_inventory_sha256:v.base_inventory_sha256,primary_refresh_report_sha256:"f".repeat(64),
  supplemental_refresh_report_sha256:"a".repeat(64),scope:"confirmed_current_remote_revision_for_prior_exact_board_paths_only; no new path discovery; historical local and supplemental reports unchanged",
  primary:{observed_projects:1,unrefreshed_projects:1,counts:structuredClone(pc),
   rows:[{...row,project_id:known,label,repository:"example-main",
    source_scope:"prior_pinned_native_boards_at_observed_public_remote_main",
    base_commit:pin,current_commit:pin,verification_method:"same_exact_commit_and_prior_verified_content",counts:pc}],
   unrefreshed_rows:[{project_id:"fake-id",label:v.projection.cards[0].label,current_observation:null,
    current_counts:null,reason:"outside_verified_primary_refresh_scope"}]},
  supplemental:{observed_projects:1,counts:structuredClone(sc),
   rows:[{...row,project_id:"fake-id",label:v.projection.cards[0].label,repository:"example-work",
    source_scope:REMOTE,base_commit:remotePin,current_commit:remotePin,
    verification_method:"same_exact_commit_as_prior_accepted_supplement",counts:sc}]},
  isolated:{refresh_performed:false,current_observations:null,reason:"isolated_noncanonical_source_not_reexamined"},
  complete_company_coverage:false,actual_acceptance_verified:false,live_monitoring:false,base_projection_modified:false};
 const baseline=renderOfflineReport(v);assert.doesNotMatch(baseline,/data-current-primary=/);
 v.current_refresh=refresh;const before=structuredClone(v),html=renderOfflineReport(v);
 assert.deepEqual(v,before);
 assert.equal((html.match(/data-current-primary="known"/g)||[]).length,1);
 assert.equal((html.match(/data-current-primary="unknown"/g)||[]).length,1);
 assert.equal((html.match(/data-current-supplement="known"/g)||[]).length,1);
 assert.match(html,/data-project="known-id"[^>]+data-local-open="has_open" data-primary-observation="observed"/);
 assert.match(html,/data-project="fake-id"[^>]+data-local-open="unknown" data-primary-observation="unknown"/);
 assert.match(html,/Источники не подтверждены или общие/);
 assert.match(html,/Основное remote main: неизвестно/);
 assert.match(html,/1 из 2 проектов/);
 for(const mutate of [
  x=>x.current_refresh.base_inventory_sha256="0".repeat(64),
  x=>x.current_refresh.primary.rows[0].base_commit="0".repeat(40),
  x=>x.current_refresh.primary.rows[0].current_commit="0".repeat(40),
  x=>x.current_refresh.primary.rows[0].counts.open++,
  x=>x.current_refresh.primary.counts.open++,
  x=>x.current_refresh.primary.unrefreshed_rows[0].current_counts=0,
  x=>x.current_refresh.primary.unrefreshed_rows[0].project_id=known,
  x=>x.current_refresh.supplemental.rows[0].counts.checked_unverified=0,
  x=>x.current_refresh.supplemental.rows[0].repository="EXAMPLE-MAIN",
  x=>x.current_refresh.supplemental.rows[0].observed_utc="2026-01-02T12:00:00.000Z",
  x=>x.current_refresh.live_monitoring=true
 ]){
  const bad=structuredClone(v);mutate(bad);assert.throws(()=>renderOfflineReport(bad));
 }
});

test("report filters distinguish known local zero from unknown and keep remote scopes separate",()=>{
 const v=fixture(),partial="examined_native_boards_partial";
 for(const [project_id,label,n] of [["positive","Open local",4],["zero","Zero local",0]]){
  const counts={native_boards_observed:1,open:n,checked_unverified:0,
   unknown_duplicate_id:0,unparsed_marker_rows:0,strict_parser_pass:1,
   strict_parser_hold:0,roadmap_sources_observed:0};
  v.projection.cards.push({project_id,label,coverage:partial,source_commit:"c".repeat(40),
   counts,actual_acceptance_verified:false,remote_current_verified:false});
  v.supplement.projection.cards.push({project_id,label,supplements:[]});
 }
 v.projection.summary={projects:3,native_boards:2,marker_id_counts:{checked_unverified:0,open:4,
  unknown_duplicate_id:0},strict_pass:2,strict_hold:0,unparsed_marker_rows:0,
  roadmap_sources_observed:0,coverage_counts:{[partial]:2,
  no_native_board_observed_in_examined_path:0,[UNKNOWN]:1}};
 v.supplement.local_summary=structuredClone(v.projection.summary);
 const html=renderOfflineReport(v);
 assert.match(html,/data-project="positive"[^>]+data-local-open="has_open" data-primary-observation="not_supplied"/);
 assert.match(html,/data-project="zero"[^>]+data-local-open="zero" data-primary-observation="not_supplied"/);
 assert.match(html,/0 по прочитанным доскам/);
 assert.match(html,/Они не определяют готовность задач к исполнению/);
 function simulate(markup){
  const control=(value="all")=>({value,events:{},addEventListener(name,fn){this.events[name]=fn;}});
  const elements={search:control(""),coverage:control(),supplement:control(),
   "local-open":control(),"primary-observation":control(),result:{textContent:""}};
  const cards=[...markup.matchAll(/<article class="card"([^>]*)>/g)].map(m=>({
   hidden:false,dataset:Object.fromEntries([...m[1].matchAll(/data-([a-z-]+)="([^"]*)"/g)]
    .map(([,name,value])=>[name.replace(/-([a-z])/g,(_,c)=>c.toUpperCase()),value]))
  }));
  runInNewContext(markup.match(/<script>([\s\S]*?)<\/script>/)[1],
   {document:{querySelectorAll:()=>cards,getElementById:key=>elements[key]}});
  return {set:(id,value,event="change")=>{elements[id].value=value;elements[id].events[event]();},
   visible:()=>cards.filter(c=>!c.hidden).map(c=>c.dataset.project).sort(),
   result:()=>elements.result.textContent};
 }
 const ui=simulate(html);
 assert.deepEqual(ui.visible(),["fake-id","positive","zero"]);
 ui.set("local-open","zero");assert.deepEqual(ui.visible(),["zero"]);
 assert.equal(ui.result(),"Показано 1 из 3");
 ui.set("local-open","unknown");assert.deepEqual(ui.visible(),["fake-id"]);
 ui.set("local-open","has_open");assert.deepEqual(ui.visible(),["positive"]);
 ui.set("primary-observation","unknown");assert.deepEqual(ui.visible(),[]);
 ui.set("primary-observation","not_supplied");assert.deepEqual(ui.visible(),["positive"]);
 ui.set("coverage","unknown");assert.deepEqual(ui.visible(),[]);
 ui.set("coverage","all");ui.set("search","zero","input");assert.deepEqual(ui.visible(),[]);
 ui.set("local-open","all");assert.deepEqual(ui.visible(),["zero"]);
 ui.set("search","","input");assert.deepEqual(ui.visible(),["fake-id","positive","zero"]);
 // Same UI filter logic for all supported current primary observations. Only
 // the existing refresh binding test above assigns the real observed states.
 const mixed=html.replace(/data-primary-observation="not_supplied"/,"data-primary-observation=\"unknown\"")
  .replace(/data-primary-observation="not_supplied"/,"data-primary-observation=\"observed\"");
 const ui2=simulate(mixed);
 ui2.set("primary-observation","unknown");assert.equal(ui2.visible().length,1);
 ui2.set("primary-observation","observed");assert.equal(ui2.visible().length,1);
 ui2.set("primary-observation","not_supplied");assert.equal(ui2.visible().length,1);
});
