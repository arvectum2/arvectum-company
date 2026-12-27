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

function refreshFixture(){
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
 return {...v,current_refresh:refresh};
}
test("optional current refresh binds exact prior rows and keeps source scopes separate",()=>{
 const v=refreshFixture(),known="known-id",{current_refresh,...legacy}=v;
 const baseline=renderOfflineReport(legacy);assert.doesNotMatch(baseline,/data-current-primary=/);
 const before=structuredClone(v),html=renderOfflineReport(v);
 assert.doesNotMatch(html,/data-refresh-age=/);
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

test("local changed receipt remains separate; incomplete scope is null and uncovered project unknown",()=>{
 const v=fixture(),label="Observed project",pid="known-project",base="c".repeat(40),cur="d".repeat(40);
 const priorCounts={native_boards_observed:2,open:2,checked_unverified:0,unknown_duplicate_id:0,unparsed_marker_rows:0,strict_parser_pass:2,strict_parser_hold:0,roadmap_sources_observed:0};
 v.projection.cards.push({project_id:pid,label,coverage:"examined_native_boards_partial",source_commit:base,counts:priorCounts,actual_acceptance_verified:false,remote_current_verified:false});
 v.projection.summary={projects:2,native_boards:2,marker_id_counts:{checked_unverified:0,open:2,unknown_duplicate_id:0},strict_pass:2,strict_hold:0,unparsed_marker_rows:0,roadmap_sources_observed:0,coverage_counts:{examined_native_boards_partial:1,no_native_board_observed_in_examined_path:0,[UNKNOWN]:1}};
 v.supplement.local_summary=structuredClone(v.projection.summary);
 v.supplement.projection.cards.push({project_id:pid,label,supplements:[]});
 const PRIMARY="prior_pinned_native_boards_at_observed_public_remote_main";
 const one={project_id:pid,source_scope:PRIMARY,repository:"example",path:"specs/one/tasks.md"};
 const two={...one,path:"specs/two/tasks.md"};
 const before={blob_oid:"a".repeat(40),sha256:"1".repeat(64),bytes:10};
 const changed={blob_oid:"b".repeat(40),sha256:"2".repeat(64),bytes:14};
 const counted={checked_unverified:1,open:3,unknown_duplicate_id:0,unknown_marker:0,unparsed_marker_rows:0,marker_occurrences:4};
 const falseFlags={complete_company_coverage:false,actual_acceptance_verified:false,execution_authorized:false,historic_base_modified:false};
 const source_results=[
  {...one,base_commit:base,prior_fingerprint:before,current_commit:cur,supplied_current_fingerprint:changed,supplied_observed_utc:"2026-01-02T10:00:00Z",status:"changed_text_counted",counts:counted},
  {...two,base_commit:base,prior_fingerprint:before,current_commit:null,supplied_current_fingerprint:null,supplied_observed_utc:null,status:"unknown_missing_receipt",counts:null}
 ];
 v.base_inventory_sha256="e".repeat(64);
 v.local_board_review={schema:"company.mc.local-board-review-input/1",base_brief_sha256:v.base_brief_sha256,base_inventory_sha256:v.base_inventory_sha256,receipt_report_sha256:"f".repeat(64),prior_boards:[{...one,base_commit:base,...before},{...two,base_commit:base,...before}],
  report:{schema:"company.mc.local-board-read-review/1",scope:"explicit_local_git_objects_only",remote_current_verified:false,...falseFlags,missing:[{...two,reason:"unknown_exact_local_board_unreadable"}],
   receipt_review:{schema:"company.mc.supplied-board-receipt-review/1",scope:"supplied_prior_board_paths_only",receipt_authentication_verified:false,...falseFlags,source_results,
    project_scope_summaries:[{project_id:pid,source_scope:PRIMARY,expected_prior_paths:2,counted_paths:1,paths_without_recomputed_counts:1,counts:null}]}}};
 const pre=structuredClone(v),html=renderOfflineReport(v);
 assert.deepEqual(v,pre);
 assert.match(html,/data-local-board="partial"/);
 assert.match(html,/data-local-board="unknown"/);
 assert.match(html,/Предоставлено 2 из 2 ранее наблюдавшихся досок; пересчитано 1/);
 assert.match(html,/исходный текст изменён/);
 assert.match(html,/открытых маркеров 3/);
 assert.match(html,/Открытые \(только данные пути\)<\/dt><dd class="muted">неизвестно/);
 assert.doesNotMatch(html,/data-current-primary=/);
 assert.match(html,/data-label="observed project"[^>]*data-local-open="has_open" data-primary-observation="not_supplied"/);
 assert.match(html,/data-label="example &lt;lab&gt;"[^>]*data-local-open="unknown" data-primary-observation="not_supplied"/);
 for(const mutate of [
  x=>x.local_board_review.base_inventory_sha256="0".repeat(64),
  x=>x.local_board_review.prior_boards[0].path="../tasks.md",
  x=>x.local_board_review.prior_boards[0].base_commit="0".repeat(40),
  x=>x.local_board_review.report.receipt_review.source_results[0].path="specs/invented/tasks.md",
  x=>x.local_board_review.report.receipt_review.source_results[0].counts.marker_occurrences=0,
  x=>x.local_board_review.report.receipt_review.source_results[0].supplied_observed_utc="2026-02-30T00:00:00Z",
  x=>x.local_board_review.report.receipt_review.source_results[1].counts=counted,
  x=>x.local_board_review.report.receipt_review.project_scope_summaries[0].counts=counted,
  x=>x.local_board_review.report.missing=[],
  x=>x.local_board_review.report.remote_current_verified=true
 ]){
  const bad=structuredClone(v);mutate(bad);assert.throws(()=>renderOfflineReport(bad));
 }
 // If no missing board remains, supplied subset totals can be shown, but never
 // labeled as current remote main, and never promoted into historic counts.
 const all=structuredClone(v),r=all.local_board_review.report;
 r.missing=[];Object.assign(r.receipt_review.source_results[1],{current_commit:cur,supplied_current_fingerprint:before,supplied_observed_utc:"2026-01-02T10:00:00.000Z",status:"unchanged_text_counted",counts:{checked_unverified:0,open:1,unknown_duplicate_id:0,unknown_marker:0,unparsed_marker_rows:0,marker_occurrences:1}});
 Object.assign(r.receipt_review.project_scope_summaries[0],{counted_paths:2,paths_without_recomputed_counts:0,counts:{...counted,open:4,marker_occurrences:5}});
 assert.match(renderOfflineReport(all),/data-local-board="counted"/);
 const subset=structuredClone(all),ls=subset.local_board_review;
 ls.prior_boards.pop();ls.report.receipt_review.source_results.pop();
 Object.assign(ls.report.receipt_review.project_scope_summaries[0],{expected_prior_paths:1,counted_paths:1,paths_without_recomputed_counts:0,counts:counted});
 const subsetHtml=renderOfflineReport(subset);
 assert.match(subsetHtml,/Предоставлено 1 из 2 ранее наблюдавшихся досок; пересчитано 1/);
 assert.match(subsetHtml,/data-local-board="partial"/);
 assert.match(subsetHtml,/Открытые \(только данные пути\)<\/dt><dd class="muted">неизвестно/);
});


test("supplement metric coverage counts known values including zero and rejects false totals",()=>{
 const v=fixture(),remotePin="c".repeat(40);
 for(const [id,label] of [["known","Known metrics"],["zero","Explicit zero"]]){
  const c=structuredClone(v.projection.cards[0]);c.project_id=id;c.label=label;
  v.projection.cards.push(c);v.supplement.projection.cards.push({project_id:id,label,supplements:[]});
 }
 v.projection.summary.projects=3;v.projection.summary.coverage_counts[UNKNOWN]=3;
 v.supplement.local_summary=structuredClone(v.projection.summary);
 for(const c of v.supplement.projection.cards){
  const counts=c.project_id==="fake-id"?{native_boards:1,open_markers:5,literal_definition_ids:null,unparsed_marker_rows:null}:
   c.project_id==="known"?{native_boards:2,open_markers:32,literal_definition_ids:9,unparsed_marker_rows:1}:
   {native_boards:1,open_markers:0,literal_definition_ids:0,unparsed_marker_rows:0};
  c.supplements.push({project_id:c.project_id,source_id:"owner/"+c.project_id,source_scope:REMOTE,
   source_commit:remotePin,source_report_sha256:v.supplement.remote_report_sha256,counts});
 }
 v.supplement.projection.summary[REMOTE]={observed_projects:3,
  counts:{native_boards:4,open_markers:37,literal_definition_ids:9,unparsed_marker_rows:1},
  known_observations:{native_boards:3,open_markers:3,literal_definition_ids:2,unparsed_marker_rows:2}};
 const base=v.supplement.projection.cards[0];
 base.supplements.push({project_id:base.project_id,source_id:"isolated-source",source_scope:ISOLATED,
  source_commit:remotePin,source_report_sha256:v.supplement.remote_report_sha256,
  counts:{native_boards:null,open_markers:0,literal_definition_ids:null,unparsed_marker_rows:null}});
 v.supplement.projection.summary[ISOLATED]={observed_projects:1,
  counts:{native_boards:null,open_markers:0,literal_definition_ids:null,unparsed_marker_rows:null},
  known_observations:{native_boards:0,open_markers:1,literal_definition_ids:0,unparsed_marker_rows:0}};
 const html=renderOfflineReport(v);
 assert.match(html,/9 явных ID определений <small>\(данные по 2 из 3 проектов\)<\/small>/);
 assert.match(html,/<b>37<\/b> открытых маркеров <small>\(данные по 3 из 3 проектов\)<\/small>/);
 assert.match(html,/неизвестно досок <small>\(данные по 0 из 1 проектов\)<\/small>/);
 assert.match(html,/<b>0<\/b> открытых маркеров <small>\(данные по 1 из 1 проектов\)<\/small>/);
 for(const edit of [
  x=>x.supplement.projection.summary[REMOTE].known_observations.literal_definition_ids=3,
  x=>x.supplement.projection.summary[REMOTE].known_observations.literal_definition_ids=4,
  x=>x.supplement.projection.summary[REMOTE].known_observations.literal_definition_ids=-1,
  x=>delete x.supplement.projection.summary[REMOTE].known_observations,
  x=>x.supplement.projection.summary[REMOTE].counts.literal_definition_ids=10,
  x=>x.supplement.projection.cards[0].supplements[0].counts.literal_definition_ids=0,
  x=>x.supplement.projection.summary[ISOLATED].counts.native_boards=0,
  x=>x.supplement.projection.summary[REMOTE].observed_projects=2,
  x=>x.supplement.projection.cards[0].supplements.push(structuredClone(x.supplement.projection.cards[0].supplements[0]))
 ]){
  const bad=structuredClone(v);edit(bad);assert.throws(()=>renderOfflineReport(bad));
 }
});

test("supplied existing source-watch summary is separate and null signals remain unknown",()=>{
 const v=fixture(),base=renderOfflineReport(v),watch={
  schema:"company.mc.existing-source-watch-summary/1",source_schema:"arvectum.company.project-source-watch-report/1",
  source_as_of:"2026-11-20",source_sha256:"1911e34f4056d7201bae5524c366be698079da581219ff30aa244b87f1e1b126",
  source_blob:"c4addaacf3381f789f2798d0b74cd2413a45d60e",report_sha256:"c".repeat(64),
  scanned_at:"2026-01-01T01:00:00.123456+00:00",assessed_at:"2026-01-01T03:00:00Z",
  coverage:{projects:22,source_refs:35,os_exact_paths_delegated:5,review_signals:{
   changed_source_review_required:0,observed_source_unchanged:10,unscoped_repo_activity_review:6,
   incomplete_source_evidence:4,existing_os_collector_review_required:2}},
  automatic_approval:false,automatic_source_repin:false,canonical_status_modified:false,
  organizational_authority_provided:false,execution_authorized:false,business_stage_updated:false,actual_acceptance_verified:false
 };
 assert.doesNotMatch(base,/data-source-watch=/);
 v.source_watch_summary=watch;const before=structuredClone(v),html=renderOfflineReport(v);
 assert.deepEqual(v,before);
 assert.match(html,/data-watch-freshness="within_threshold"/);
 assert.match(html,/22 проекта, 35 ссылок на источники/);
 assert.match(html,/Это не охват 1 проектных карточек/);
 assert.match(html,/<b>0<\/b><span>Изменения отслеживаемых файлов/);
 assert.equal((html.match(/<article class="card"/g)||[]).length,1);
 assert.match(html,/Все 22 проекта распределены/);
 const partial=structuredClone(v);partial.source_watch_summary.coverage.review_signals.changed_source_review_required=null;
 partial.source_watch_summary.assessed_at=null;
 const h=renderOfflineReport(partial);
 assert.match(h,/data-watch-freshness="unknown"/);
 assert.match(h,/<b>неизвестно<\/b><span>Изменения отслеживаемых файлов/);
 assert.match(h,/Числа известны для 4 из 5 категорий/);
 const stale=structuredClone(v);stale.source_watch_summary.assessed_at="2026-01-03T00:00:00Z";
 assert.match(renderOfflineReport(stale),/data-watch-freshness="stale"/);
 // Preserve exact microseconds when comparing seconds or the 30h threshold.
 const earlier=structuredClone(v);earlier.source_watch_summary.assessed_at="2026-01-01T01:00:00.123455Z";
 assert.throws(()=>renderOfflineReport(earlier));
 const boundary=structuredClone(v);boundary.source_watch_summary.assessed_at="2026-01-02T07:00:00.123456Z";
 assert.match(renderOfflineReport(boundary),/data-watch-freshness="within_threshold"/);
 boundary.source_watch_summary.assessed_at="2026-01-02T07:00:00.123457Z";
 assert.match(renderOfflineReport(boundary),/data-watch-freshness="stale"/);
 boundary.source_watch_summary.assessed_at="2026-01-01T01:00:00.123456Z";
 assert.match(renderOfflineReport(boundary),/data-watch-freshness="within_threshold"/);
 for(const mutate of [
  w=>w.coverage.projects=23,
  w=>w.coverage.source_refs=36,
  w=>w.coverage.os_exact_paths_delegated=4,
  w=>w.coverage.review_signals.changed_source_review_required=1,
  w=>w.coverage.review_signals.changed_source_review_required=true,
  w=>delete w.coverage.review_signals.changed_source_review_required,
  w=>w.coverage.review_signals.invented_signal=0,
  w=>w.scanned_at="2026-02-30T01:00:00Z",
  w=>w.scanned_at="2026-01-01T01:00:00+03:00",
  w=>w.assessed_at="2025-12-31T23:59:00Z",
  w=>w.source_sha256="d".repeat(64),
  w=>w.source_blob="d".repeat(40),
  w=>w.automatic_approval=true,
  w=>w.report_sha256="invalid",
  w=>w.projects=[{project:"raw data not allowed"}]
 ]){
  const bad=structuredClone(v);mutate(bad.source_watch_summary);assert.throws(()=>renderOfflineReport(bad));
 }
});


test("refresh age uses each receipt independently and keeps unknown distinct",()=>{
 const v=refreshFixture(), assessment={assessed_at:"2026-01-02T11:00:00.000Z",max_age_seconds:3600};
 v.current_refresh_age=assessment;
 v.current_refresh.primary.rows[0].observed_utc="2026-01-02T09:59:59.999Z";
 const before=structuredClone(v),html=renderOfflineReport(v);
 assert.deepEqual(v,before);
 assert.equal(renderOfflineReport(v),html);
 assert.match(html,/Основные источники: в пределах порога 0, устарело 1, неизвестно 1/);
 assert.match(html,/Дополнительные \(по прежним публичным источникам\): в пределах порога 1, устарело 0, неизвестно 0/);
 assert.match(html,/data-current-primary="known"(?:(?!<\/section>).)*data-refresh-age="stale"/);
 assert.match(html,/data-current-primary="unknown"(?:(?!<\/section>).)*data-refresh-age="unknown"/);
 assert.match(html,/data-current-supplement="known"(?:(?!<\/div>).)*data-refresh-age="within_threshold"/);
 assert.match(html,/Открытые маркеры<\/dt><dd class="">2<\/dd>/);
 assert.match(html,/Отметки без приёмки<\/dt><dd class="">3<\/dd>/);
 assert.match(html,/Открытые маркеры<\/dt><dd class="">4<\/dd>/);
});

test("missing supplemental receipt stays unknown, not stale or zero",()=>{
 const v=refreshFixture();
 const extra=v.current_refresh.supplemental;
 extra.rows=[];
 extra.observed_projects=0;
 extra.counts=Object.fromEntries(Object.keys(extra.counts).map(k=>[k,null]));
 v.current_refresh_age={assessed_at:"2026-01-03T01:00:00.000Z",max_age_seconds:0};
 const html=renderOfflineReport(v);
 assert.match(html,/Дополнительные \(по прежним публичным источникам\): в пределах порога 0, устарело 0, неизвестно 1/);
 assert.match(html,/data-current-supplement="unknown"[^<]*>[^<]*<\/p><p data-refresh-age="unknown"/);
});

test("malformed or pre-observation refresh age input fails closed at CLI",()=>{
 const good={assessed_at:"2026-01-02T11:00:00.000Z",max_age_seconds:3600};
 for(const assessment of [null,[],{}, {...good,assessed_at:"2026-01-02T10:59:59.999Z"},
  {...good,assessed_at:"2026-02-30T11:00:00.000Z"}, {...good,assessed_at:"2026-01-02T11:00:00+00:00"},
  {...good,max_age_seconds:-1}, {...good,max_age_seconds:1.5}, {...good,max_age_seconds:"3600"},
  {...good,max_age_seconds:Number.MAX_SAFE_INTEGER}, {...good,automatic_approval:true}]){
  const v={...refreshFixture(),current_refresh_age:assessment};
  const cap=capture(JSON.stringify(v));
  assert.equal(runCli(["input.json"],cap.io),1);
  assert.deepEqual(cap.out,[]);
 }
 assert.throws(()=>renderOfflineReport({...fixture(),current_refresh_age:good}),/refresh age requires a refresh/);
});
