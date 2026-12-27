import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {buildCurrentRefresh, runCli} from "../tools/company_mc_refresh_input.mjs";
import {renderOfflineReport} from "../tools/company_mc_offline_report.mjs";

const oid="a".repeat(40), hash="b".repeat(64), time="2026-01-01T12:00:00.000Z";
const bytes=x=>Buffer.from(JSON.stringify(x));
const sha=b=>createHash("sha256").update(b).digest("hex");

function fixture() {
  const inventory={schema:"arvectum.company.mc-task-source-inventory-candidate/1",
    complete_company_coverage:false,actual_acceptance_verified:false,summary:{projects:3},
    projects:[
      {project_id:"A",label:"Alpha",repository:"alpha",commit:oid,boards:[
        {path:"specs/001/tasks.md",sha256:hash,blob_oid:oid,bytes:5,
          task_counts:{open:1,checked_unverified:2},unparsed_markers:[{line:1}]}]},
      {project_id:"B",label:"Beta",repository:"beta",boards:[]},
      {project_id:"C",label:"Gamma",repository:null,boards:[]}
    ]};
  const primary={schema:"arvectum.company.mc-current-pinned-board-refresh/1",
    inventory_sha256:sha(bytes(inventory)),coverage_complete:false,actual_acceptance_verified:false,
    execution_authorized:false,changed_board_hashes:0,queried_repositories:1,
    totals:{prior_scoped_boards:1,current_scoped_boards:1,ids:3,unparsed:1,
      marker_counts:{open:1,checked_unverified:2}},
    cards:[{label:"Alpha",repo:"alpha",base:oid,current:oid,observed_utc:time,
      current_project_coverage_complete:false,actual_acceptance_verified:false,
      verification_method:"same_exact_commit_and_prior_verified_content",known_board_count:1,
      verified_current_boards:1,scoped_board_hashes:[{path:"specs/001/tasks.md",old_sha256:hash,
        current_sha256:hash,blob_oid:oid,bytes:5}],current_marker_counts:{open:1,checked_unverified:2},
      prior_marker_counts:{open:1,checked_unverified:2},unparsed_marker_count:1}],
    not_examined:[{label:"Beta",repo:"beta",prior_boards:0,coverage:"not_examined_current_turn"},
      {label:"Gamma",repo:null,prior_boards:0,coverage:"not_examined_current_turn"}]};
  const extra={schema:"arvectum.company.mc-supplemental-current-refresh/1",
    source_addendum_sha256:hash,complete_portfolio_coverage:false,actual_acceptance_verified:false,
    changed_board_markers:0,board_reads:0,boards:1,open_markers:5,main_reads:1,
    rows:[{repo:"beta",base:oid,current:oid,prior_open:5,current_open_markers:5,observed_utc:time,
      current_board_state:"unchanged_immutable_commit_identity",live_acceptance_inferred:false}]};
  return [inventory,primary,extra];
}
const seals=rows=>Object.fromEntries(["inventory","primary","supplemental"].map((k,i)=>[k,sha(bytes(rows[i]))]));
function run(args, values) {
  const out=[],err=[],reads=[],names=["prior.json","primary.json","extra.json","base.json","age.json"];
  const code=runCli(args,{read:p=>{
    assert.ok(names.includes(p));reads.push(p);return values[names.indexOf(p)];
  },write:s=>out.push(s),error:s=>err.push(s)});
  return {code,out,err,reads};
}
test("pure transform keeps primary, supplements and unknown scopes apart",()=>{
  const rows=fixture(), hashes=seals(rows);
  const r=buildCurrentRefresh(...rows,hashes);
  assert.equal(r.primary.observed_projects,1);
  assert.equal(r.primary.counts.open,1);
  assert.equal(r.primary.counts.checked_unverified,2);
  assert.equal(r.primary.unrefreshed_projects,2);
  assert.ok(r.primary.unrefreshed_rows.every(x=>x.current_counts===null));
  assert.equal(r.supplemental.counts.open_markers,5);
  assert.equal(r.supplemental.counts.checked_unverified,null);
  assert.equal(r.isolated.current_observations,null);
  assert.equal(r.actual_acceptance_verified,false);
  assert.equal(r.base_projection_modified,false);
  assert.equal(r.as_of,time);
  assert.deepEqual(r,buildCurrentRefresh(...rows,hashes));
});
test("CLI hashes all exact bytes and emits only complete valid JSON",()=>{
  const rows=fixture(), out=run(["prior.json","primary.json","extra.json"],rows.map(bytes));
  assert.equal(out.code,0);
  assert.equal(out.err.length,0);
  assert.equal(out.out.length,1);
  assert.deepEqual(out.reads,["prior.json","primary.json","extra.json"]);
  assert.deepEqual(JSON.parse(out.out[0]),buildCurrentRefresh(...rows,seals(rows)));
});
test("invalid CLI arguments and malformed/changed inputs emit no JSON",()=>{
  const names=["prior.json","primary.json","extra.json"];
  assert.deepEqual(run([],[]).out,[]);
  assert.equal(run([],[]).code,2);
  for(const mutate of [
    rows=>{rows[1].cards[0].scoped_board_hashes[0].current_sha256="f".repeat(64)},
    rows=>{rows[1].cards[0].current_marker_counts.open=9},
    rows=>{rows[1].cards[0].current_marker_counts.open=null},
    rows=>{rows[1].not_examined.pop()},
    rows=>{rows[2].rows[0].current_open_markers=0},
    rows=>{rows[1].inventory_sha256="0".repeat(64)}
  ]) {
    const rows=fixture();mutate(rows);
    const got=run(names,rows.map(bytes));assert.equal(got.code,1);assert.deepEqual(got.out,[]);
  }
  let files=fixture().map(bytes);files[0]=Buffer.from([0xff]);
  let got=run(names,files);assert.equal(got.code,1);assert.deepEqual(got.out,[]);
});


function baseReport(rows) {
  const unknown="source_unknown_or_shared_attribution", observed="examined_native_boards_partial";
  const known={native_boards_observed:1,open:1,checked_unverified:2,unknown_duplicate_id:0,
    unparsed_marker_rows:1,strict_parser_pass:1,strict_parser_hold:0,roadmap_sources_observed:0};
  const nulls=Object.fromEntries(Object.keys(known).map(k=>[k,null]));
  const cards=rows[0].projects.map(p=>({project_id:p.project_id,label:p.label,
    coverage:p.project_id==="A"?observed:unknown,source_commit:p.project_id==="A"?oid:null,
    counts:p.project_id==="A"?{...known}:{...nulls},actual_acceptance_verified:false,remote_current_verified:false}));
  const summary={projects:3,native_boards:1,marker_id_counts:{checked_unverified:2,open:1,unknown_duplicate_id:0},
    strict_pass:1,strict_hold:0,unparsed_marker_rows:1,roadmap_sources_observed:0,
    coverage_counts:{[observed]:1,no_native_board_observed_in_examined_path:0,[unknown]:2}};
  const remote="public_remote_main_observed",isolated="isolated_local_commit_not_canonical";
  const remoteCounts={native_boards:1,open_markers:5,literal_definition_ids:2,unparsed_marker_rows:0};
  return {as_of:"2026-01-01",supplement_as_of:"2026-01-01",base_brief_sha256:hash,
    base_inventory_sha256:sha(bytes(rows[0])),owner_priority_project:"Alpha",
    projection:{coverage:"partial",actual_acceptance_verified:false,complete_company_coverage:false,
      summary,cards},
    supplement:{schema:"company.mc.source-supplements/1",base_brief_sha256:hash,
      remote_report_sha256:hash,local_summary:structuredClone(summary),
      projection:{coverage:"supplemental_partial",local_counts_modified:false,
        actual_acceptance_verified:false,complete_company_coverage:false,remote_current_verified:false,
        cards:cards.map(c=>({project_id:c.project_id,label:c.label,supplements:c.project_id==="B"?
          [{project_id:"B",source_id:"owner/beta",source_scope:remote,source_commit:oid,
            source_report_sha256:hash,counts:remoteCounts}]:[]})),
        summary:{[remote]:{observed_projects:1,counts:remoteCounts,known_observations:{
            native_boards:1,open_markers:1,literal_definition_ids:1,unparsed_marker_rows:1}},
          [isolated]:{observed_projects:0,counts:{native_boards:null,open_markers:null,
            literal_definition_ids:null,unparsed_marker_rows:null},known_observations:{
            native_boards:0,open_markers:0,literal_definition_ids:0,unparsed_marker_rows:0}}}}}};
}

test("four explicit files create actual renderer HTML, preserving prior data/priority",()=>{
  const rows=fixture(),base=baseReport(rows);
  const before=structuredClone(base),refresh=buildCurrentRefresh(...rows,seals(rows));
  const got=run(["prior.json","primary.json","extra.json","base.json"],[...rows,base].map(bytes));
  assert.equal(got.code,0);
  assert.equal(got.err.length,0);
  assert.equal(got.out.length,1);
  assert.deepEqual(got.reads,["prior.json","primary.json","extra.json","base.json"]);
  assert.equal(got.out[0],renderOfflineReport({...base,current_refresh:refresh}));
  assert.match(got.out[0],/data-priority="yes"/);
  assert.match(got.out[0],/data-current-primary="known"/);
  assert.match(got.out[0],/data-current-supplement="known"/);
  assert.deepEqual(base,before);
});

test("bad fourth-file binding/render and extra args never emit partial HTML",()=>{
  const rows=fixture(),names=["prior.json","primary.json","extra.json","base.json"];
  for(const mutate of [
    base=>{base.base_inventory_sha256="0".repeat(64)},
    base=>{base.owner_priority_project="not-in-projection"},
    base=>{base.supplement.local_summary.projects=999}
  ]) {
    const base=baseReport(rows);mutate(base);
    const got=run(names,[...rows,base].map(bytes));
    assert.equal(got.code,1);assert.deepEqual(got.out,[]);
  }
  const bad=run(names,[...rows.map(bytes),Buffer.from("{")]);
  assert.equal(bad.code,1);assert.deepEqual(bad.out,[]);
  const excess=run([...names,"age.json","unexpected"],[]);
  assert.equal(excess.code,2);assert.deepEqual(excess.reads,[]);assert.deepEqual(excess.out,[]);
});


test("fifth explicit age file replaces earlier assessment without modifying base",()=>{
  const rows=fixture(),base=baseReport(rows),names=["prior.json","primary.json","extra.json","base.json"];
  base.current_refresh_age={assessed_at:"2026-01-01T11:59:59.999Z",max_age_seconds:1};
  const before=structuredClone(base),refresh=buildCurrentRefresh(...rows,seals(rows));
  const inherited=run(names,[...rows,base].map(bytes));
  assert.equal(inherited.code,1);
  assert.deepEqual(inherited.out,[]);
  const age={assessed_at:"2026-01-01T12:00:01.000Z",max_age_seconds:1};
  const got=run([...names,"age.json"],[...rows,base,age].map(bytes));
  assert.equal(got.code,0);
  assert.deepEqual(got.err,[]);
  assert.deepEqual(got.reads,[...names,"age.json"]);
  assert.equal(got.out[0],renderOfflineReport({...base,current_refresh:refresh,current_refresh_age:age}));
  assert.match(got.out[0],/data-refresh-age="within_threshold"/);
  assert.doesNotMatch(got.out[0],/2026-01-01T11:59:59.999Z/);
  assert.deepEqual(base,before);
});

test("age supplied in base is validated when no override is requested",()=>{
  const rows=fixture(),base=baseReport(rows);
  base.current_refresh_age={assessed_at:"2026-01-01T12:00:00.001Z",max_age_seconds:0};
  const got=run(["prior.json","primary.json","extra.json","base.json"],[...rows,base].map(bytes));
  assert.equal(got.code,0);
  assert.match(got.out[0],/data-refresh-age="stale"/);
});

test("invalid or unreadable fifth file emits no partial HTML and never falls back",()=>{
  const rows=fixture(),base=baseReport(rows),
    names=["prior.json","primary.json","extra.json","base.json","age.json"];
  base.current_refresh_age={assessed_at:"2026-01-01T12:00:00.000Z",max_age_seconds:1};
  const ages=[null,[],{}, {assessed_at:"2026-01-01T11:59:59.999Z",max_age_seconds:1},
    {assessed_at:"2026-01-01T12:00:00.000Z",max_age_seconds:-1},
    {assessed_at:"2026-01-01T12:00:00.000Z",max_age_seconds:1,extra:true}];
  for(const bad of [...ages.map(bytes),Buffer.from("{"),Buffer.from([0xff]),undefined]){
    const got=run(names,[...rows.map(bytes),bytes(base),bad]);
    assert.equal(got.code,1);
    assert.deepEqual(got.out,[]);
    assert.equal(got.err.length,1);
    assert.deepEqual(got.reads,names);
  }
});
