import assert from "node:assert/strict";
import {test} from "node:test";
import {compareSourceObservationSnapshots as compare} from "../tools/company_mc_source_observation_delta.mjs";

const H = "a".repeat(40), J = "b".repeat(40), B = "c".repeat(40), D = "d".repeat(64);
const unknown = () => ({state: "unknown", reason: "synthetic missing"});
const observed = (commit=H, sha256=D, blob_oid=B, bytes=123) => ({
  state: "local_blob_observed", commit, blob_oid, sha256, bytes,
  last_path_commit_at: "2020-01-01T00:00:00Z",
});
function fixture(day, observation=observed()) {
  const commit = observation.commit || H;
  return {
    schema: "arvectum.company.mc-roadmap-source-inventory-candidate/1",
    status: "review_only_partial", as_of: day, company_main_commit: commit,
    baseline: {path:"baseline.json", sha256:D, as_of:"2026-11-20"},
    legacy_source_manifest: {path:"legacy.json", projects:1, sha256:D},
    notes:["synthetic fixture"], unobserved:["synthetic archives not observed"],
    complete_company_coverage:false, execution_authorized:false, actual_acceptance_verified:false,
    repository_observations:[{repository:"alpha", local_main:commit,
      cached_origin_main:null, remote_current_verified:false}],
    projects:[{
      label:"Synthetic Alpha", source_basis:"existing_2026-11-20_baseline",
      source_as_of:"2026-11-20", owner:null, business_stage:"unknown_not_reassessed",
      acceptance_verified:false, historical_refs:[{
        baseline_ref:{repo:"alpha", path:"ROADMAP.md", scope:"canonical_commit", ref:H},
        baseline_object_observation:unknown(), current_path_observation:observation,
        current_path_authority:"local_path_evidence_only_not_admitted",
      }], new_roadmap_candidates:[],
    }],
  };
}
function countRefs(d) {
  const h=d.projects.flatMap(p=>p.historical_refs), n=d.projects.flatMap(p=>p.new_roadmap_candidates);
  const known = x => x.state==="local_blob_observed";
  d.counts={baseline_projects:d.projects.length, projects_total:d.projects.length,
    historical_refs:h.length, baseline_objects_observed:h.filter(r=>known(r.baseline_object_observation)).length,
    historical_main_paths_observed:h.filter(r=>known(r.current_path_observation)).length,
    historical_main_paths_unknown:h.filter(r=>!known(r.current_path_observation)).length,
    new_roadmap_candidates:n.length, candidate_main_paths_observed:n.filter(r=>known(r.current_path_observation)).length};
  return d;
}
function run(before=fixture("2026-12-24"), after=fixture("2026-12-25"), options={}) {
  return compare({before:countRefs(before), after:countRefs(after),
    beforeObservedAtUtc:"2026-12-24T08:00:00Z", afterObservedAtUtc:"2026-12-25T08:00:00Z",
    evaluatedAtUtc:"2026-12-25T09:00:00Z", maxAgeSeconds:3600, ...options});
}
const status = (a,b) => run(fixture("2026-12-24",a), fixture("2026-12-25",b)).source_results[0].status;

test("old commit time does not make a new observation old", () => {
  const result=run();
  assert.deepEqual(result.counts_by_reference_status,{same_observation:1});
  assert.equal(result.elapsed_between_observations_ms,86400000);
  assert.equal(result.after_age_ms,3600000);
  assert.equal(result.after_age_exceeds_supplied_limit,false);
  assert.equal(result.observation_timestamps_authenticated,false);
  assert.equal(result.complete_company_coverage,false);
  assert.equal(result.actual_acceptance_verified,false);
  assert.equal(result.execution_authorized,false);
});
test("age limit is explicit and age strictly greater is flagged", () => {
  assert.equal(run(undefined,undefined,{maxAgeSeconds:3599}).after_age_exceeds_supplied_limit,true);
  assert.equal(run(undefined,undefined,{maxAgeSeconds:3600}).after_age_exceeds_supplied_limit,false);
  for (const bad of [undefined,null,true,-1,1.2,Infinity,Number.MAX_SAFE_INTEGER]) {
    assert.throws(()=>run(undefined,undefined,{maxAgeSeconds:bad}),TypeError);
  }
});
test("same content different revision and changed content are distinct",()=>{
  assert.equal(status(observed(),observed(J)),"same_bytes_different_revision");
  assert.equal(status(observed(),observed(J,"e".repeat(64),"f".repeat(40),124)),"content_changed");
});
test("unknown is not unchanged or zero",()=>{
  assert.equal(status(unknown(),unknown()),"unknown_both");
  assert.equal(status(unknown(),observed()),"unknown_to_observed");
  assert.equal(status(observed(),unknown()),"observed_to_unknown");
});
test("inconsistent hashes, byte sizes and same revision are detected",()=>{
  for (const b of [observed(J,"e".repeat(64),B), observed(J,D,"f".repeat(40)),
    observed(J,D,B,124), observed(H,"e".repeat(64),"f".repeat(40))]) {
    assert.equal(status(observed(),b),"inconsistent_fingerprint");
  }
  assert.equal(status(observed(),{...observed(),last_path_commit_at:"2020-01-02T00:00:00Z"}),
    "inconsistent_commit_metadata");
});
test("historical pin change is separate",()=>{
  const a=fixture("2026-12-24"), b=fixture("2026-12-25");
  b.projects[0].historical_refs[0].baseline_ref.sha256="e".repeat(64);
  assert.equal(run(a,b).source_results[0].status,"historical_pin_mismatch");
});
test("added and absent references do not imply changed file bytes",()=>{
  const a=fixture("2026-12-24"), b=fixture("2026-12-25");
  b.projects[0].historical_refs=[];
  b.projects[0].new_roadmap_candidates.push({repo:"alpha",path:"NEW.md",reason:"synthetic",
    current_path_observation:observed(),current_path_authority:"candidate_not_canonical_admission"});
  assert.deepEqual(run(a,b).counts_by_reference_status,{source_added:1,source_absent_after:1});
});
test("reject invalid, future, equal and reversed observation timestamps",()=>{
  for (const options of [{afterObservedAtUtc:"2026-02-30T08:00:00Z"},
    {afterObservedAtUtc:"2026-12-25T08:00:00+00:00"},
    {beforeObservedAtUtc:"2026-12-25T08:00:00Z"},
    {beforeObservedAtUtc:"2026-12-26T08:00:00Z"},
    {evaluatedAtUtc:"2026-12-25T07:00:00Z"},
    {afterObservedAtUtc:"2026-12-24T09:00:00Z"}]) {
    assert.throws(()=>run(undefined,undefined,options),TypeError);
  }
});
test("reject incompatible baselines and invalid source records",()=>{
  const b=fixture("2026-12-25");
  b.baseline.sha256="e".repeat(64);
  assert.throws(()=>run(undefined,b),/incompatible/);
  const c=fixture("2026-12-25"); c.legacy_source_manifest.sha256="e".repeat(64);
  assert.throws(()=>run(undefined,c),/incompatible/);
  const d=fixture("2026-12-25"); d.actual_acceptance_verified=true;
  assert.throws(()=>run(undefined,d),TypeError);
});
test("deterministic row ordering and no input mutation",()=>{
  const a=countRefs(fixture("2026-12-24")), b=countRefs(fixture("2026-12-25"));
  const makeExtra=()=>({repo:"alpha",path:"NEW.md",reason:"synthetic",
    current_path_observation:observed(),current_path_authority:"candidate_not_canonical_admission"});
  for (const x of [a,b]) {
    x.projects[0].new_roadmap_candidates.push(makeExtra(),{...makeExtra(),path:"NEW2.md"});
    countRefs(x);
  }
  const original=JSON.stringify([a,b]);
  const options={before:a,after:b,beforeObservedAtUtc:"2026-12-24T08:00:00Z",
    afterObservedAtUtc:"2026-12-25T08:00:00Z",evaluatedAtUtc:"2026-12-25T09:00:00Z",maxAgeSeconds:3600};
  const p=compare(options);
  assert.equal(JSON.stringify([a,b]),original);
  b.projects[0].new_roadmap_candidates.reverse();
  assert.deepEqual(compare(options),p);
});
