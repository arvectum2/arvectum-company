import {test} from "node:test";
import assert from "node:assert/strict";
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
