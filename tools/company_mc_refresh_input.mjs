import {readFileSync, statSync} from "node:fs";
import {createHash} from "node:crypto";
import {pathToFileURL} from "node:url";
import {renderOfflineReport} from "./company_mc_offline_report.mjs";

const markerKeys = ["checked_unverified", "open", "unknown_duplicate_id"];
const digest = x => typeof x === "string" && /^[0-9a-f]{64}$/.test(x);
const oid = x => typeof x === "string" && /^[0-9a-f]{40}$/.test(x);
const count = x => Number.isSafeInteger(x) && x >= 0;
const require = (ok, message) => { if (!ok) throw new Error(message); };
const at = x => typeof x === "string" && !Number.isNaN(Date.parse(x)) &&
  new Date(x).toISOString() === x;
const byId = (a, b) => a.project_id.localeCompare(b.project_id, "en-US");

function markerCounts(value) {
  require(value && typeof value === "object" && !Array.isArray(value) &&
    Object.entries(value).every(([k,v]) => markerKeys.includes(k) && count(v)),
    "invalid scoped marker counts");
  return Object.fromEntries(markerKeys.map(k => [k, Object.hasOwn(value,k) ? value[k] : 0]));
}

/** Reuse exact source counts only when every previously scoped board is byte-identical. */
export function buildCurrentRefresh(inventory, refresh, extra, hashes) {
  require(hashes && [hashes.inventory, hashes.primary, hashes.supplemental].every(digest),
    "invalid input digests");
  require(inventory?.schema === "arvectum.company.mc-task-source-inventory-candidate/1" &&
    inventory.complete_company_coverage === false && inventory.actual_acceptance_verified === false &&
    Array.isArray(inventory.projects) && inventory.projects.length > 0,
    "invalid prior inventory");
  require(refresh?.schema === "arvectum.company.mc-current-pinned-board-refresh/1" &&
    refresh.inventory_sha256 === hashes.inventory && refresh.coverage_complete === false &&
    refresh.actual_acceptance_verified === false && refresh.execution_authorized === false &&
    refresh.changed_board_hashes === 0 && Array.isArray(refresh.cards) &&
    refresh.cards.length > 0 && Array.isArray(refresh.not_examined),
    "current primary report does not prove unchanged scoped sources");
  require(extra?.schema === "arvectum.company.mc-supplemental-current-refresh/1" &&
    digest(extra.source_addendum_sha256) && extra.complete_portfolio_coverage === false &&
    extra.actual_acceptance_verified === false && extra.changed_board_markers === 0 &&
    extra.board_reads === 0 && Array.isArray(extra.rows) && extra.rows.length > 0,
    "supplemental report does not prove unchanged scoped sources");

  const registry = new Map(), repoMap = new Map(), identities = new Set();
  for (const p of inventory.projects) {
    require(typeof p?.project_id === "string" && p.project_id.length &&
      typeof p.label === "string" && p.label.length && !registry.has(p.label) &&
      !identities.has(p.project_id) && Array.isArray(p.boards),
      "invalid prior identity");
    registry.set(p.label,p); identities.add(p.project_id);
    if (p.repository != null) {
      require(typeof p.repository === "string" && p.repository.length &&
        !repoMap.has(p.repository), "ambiguous prior repository");
      repoMap.set(p.repository,p);
    }
  }
  require(inventory.summary?.projects === identities.size, "prior project count mismatch");

  const seen = new Set();
  const primary = refresh.cards.map(c => {
    const p = registry.get(c.label);
    require(p && p.repository === c.repo && p.commit === c.base &&
      oid(c.base) && oid(c.current) && !seen.has(p.project_id) &&
      at(c.observed_utc) && c.current_project_coverage_complete === false &&
      c.actual_acceptance_verified === false, "primary identity or pin mismatch");
    const method = c.base === c.current ? "same_exact_commit_and_prior_verified_content" :
      "all_scoped_files_read_exact_current_commit_oid_sha_bytes_equal";
    require(c.verification_method === method && p.boards.length > 0 &&
      c.known_board_count === p.boards.length && c.verified_current_boards === p.boards.length &&
      Array.isArray(c.scoped_board_hashes) && c.scoped_board_hashes.length === p.boards.length,
      "incomplete scoped board binding");
    seen.add(p.project_id);
    const refs = new Map(c.scoped_board_hashes.map(b => [b.path,b]));
    require(refs.size === p.boards.length, "duplicate current board path");
    const paths = new Set();
    const counts = {native_boards:p.boards.length, checked_unverified:0, open:0,
                    unknown_duplicate_id:0, unparsed_marker_rows:0};
    for (const b of p.boards) {
      const o = refs.get(b.path);
      require(typeof b.path === "string" && !paths.has(b.path) && o &&
        digest(b.sha256) && oid(b.blob_oid) && count(b.bytes) &&
        o.old_sha256 === b.sha256 && o.current_sha256 === b.sha256 &&
        o.blob_oid === b.blob_oid && o.bytes === b.bytes &&
        Array.isArray(b.unparsed_markers), "prior/current board pin mismatch");
      paths.add(b.path);
      const subtotal = markerCounts(b.task_counts);
      for (const k of markerKeys) counts[k] += subtotal[k];
      counts.unparsed_marker_rows += b.unparsed_markers.length;
    }
    const supplied = markerCounts(c.current_marker_counts);
    const prior = markerCounts(c.prior_marker_counts);
    require(markerKeys.every(k => count(counts[k]) && counts[k] === supplied[k] &&
      counts[k] === prior[k]) && count(counts.unparsed_marker_rows) &&
      counts.unparsed_marker_rows === c.unparsed_marker_count,
      "aggregate marker conservation failure");
    return {project_id:p.project_id,label:p.label,repository:p.repository,
      source_scope:"prior_pinned_native_boards_at_observed_public_remote_main",
      base_commit:c.base,current_commit:c.current,observed_utc:c.observed_utc,
      verification_method:c.verification_method,counts,complete_project_coverage:false,
      actual_acceptance_verified:false};
  }).sort(byId);

  const omitted = new Map(refresh.not_examined.map(x => [x.label,x]));
  require(omitted.size === refresh.not_examined.length &&
    omitted.size + seen.size === identities.size, "unrefreshed identity count mismatch");
  const unrefreshed = inventory.projects.filter(p => !seen.has(p.project_id)).map(p => {
    const x=omitted.get(p.label);
    require(x && x.repo === p.repository && x.prior_boards === p.boards.length &&
      x.coverage === "not_examined_current_turn","unrefreshed identity mismatch");
    return {project_id:p.project_id,label:p.label,current_observation:null,current_counts:null,
      reason:p.repository==="arvectum-skills"?"prior_exact_pins_unavailable_remote":
        "outside_verified_primary_refresh_scope"};
  }).sort(byId);

  const extraSeen = new Set();
  const supplemental = extra.rows.map(r => {
    const p=repoMap.get(r.repo);
    require(p && !seen.has(p.project_id) && !extraSeen.has(p.project_id) &&
      oid(r.base) && r.base === r.current && count(r.prior_open) &&
      r.current_open_markers === r.prior_open && at(r.observed_utc) &&
      r.current_board_state === "unchanged_immutable_commit_identity" &&
      r.live_acceptance_inferred === false, "supplemental identity or pin mismatch");
    extraSeen.add(p.project_id);
    return {project_id:p.project_id,label:p.label,repository:r.repo,
      source_scope:"public_remote_main_observed",base_commit:r.base,current_commit:r.current,
      observed_utc:r.observed_utc,verification_method:"same_exact_commit_as_prior_accepted_supplement",
      counts:{native_boards:1,open_markers:r.prior_open,checked_unverified:null,
        unknown_duplicate_id:null,unparsed_marker_rows:null},
      complete_project_coverage:false,actual_acceptance_verified:false};
  }).sort(byId);
  const totals = primary.reduce((sum,r)=>{
    for(const k in r.counts) sum[k]=(sum[k]??0)+r.counts[k];
    return sum;
  },{});
  const raw=refresh.totals, rawMarkers=markerCounts(raw?.marker_counts);
  require(Object.values(totals).every(count) &&
    refresh.queried_repositories === primary.length &&
    raw.current_scoped_boards === totals.native_boards &&
    raw.prior_scoped_boards === totals.native_boards &&
    raw.ids === markerKeys.reduce((s,k)=>s+totals[k],0) &&
    raw.unparsed === totals.unparsed_marker_rows &&
    markerKeys.every(k=>totals[k]===rawMarkers[k]),"primary summary mismatch");
  const extraOpen=supplemental.reduce((n,r)=>n+r.counts.open_markers,0);
  require(count(extraOpen) && extra.boards===supplemental.length &&
    extra.open_markers===extraOpen && extra.main_reads===supplemental.length,
    "supplemental summary mismatch");
  const time=[...primary,...supplemental].map(r=>r.observed_utc).sort().at(-1);
  return {schema:"company.mc.current-refresh/1",date:time.slice(0,10),as_of:time,
    base_inventory_sha256:hashes.inventory,primary_refresh_report_sha256:hashes.primary,
    supplemental_refresh_report_sha256:hashes.supplemental,
    scope:"confirmed_current_remote_revision_for_prior_exact_board_paths_only; no new path discovery; historical local and supplemental reports unchanged",
    primary:{observed_projects:primary.length,unrefreshed_projects:unrefreshed.length,counts:totals,
      rows:primary,unrefreshed_rows:unrefreshed},
    supplemental:{observed_projects:supplemental.length,counts:{native_boards:supplemental.length,
      open_markers:extraOpen,checked_unverified:null,unknown_duplicate_id:null,unparsed_marker_rows:null},
      rows:supplemental},
    isolated:{refresh_performed:false,current_observations:null,
      reason:"isolated_noncanonical_source_not_reexamined"},
    complete_company_coverage:false,actual_acceptance_verified:false,live_monitoring:false,
    base_projection_modified:false};
}

/** Three inputs produce refresh JSON; a fourth produces HTML; a fifth supplies explicit assessment. */
export function runCli(argv, {
  read=p=>{if(!statSync(p).isFile())throw new Error("not a regular file");return readFileSync(p);},
  write=s=>process.stdout.write(s),
  error=s=>process.stderr.write(s)
}={}) {
  if (!Array.isArray(argv) || (argv.length!==3 && argv.length!==4 && argv.length!==5) || argv.some(p=>typeof p!=="string"||
      !p.trim()||p.startsWith("-"))) {
    error("Usage: node tools/company_mc_refresh_input.mjs PRIOR.json PRIMARY.json SUPPLEMENTAL.json [BASE-REPORT.json [REFRESH-AGE.json]]\n");
    return 2;
  }
  let output;
  try {
    const hashes={}, names=["inventory","primary","supplemental"];
    const parseBytes=bytes=>{
      if(!(bytes instanceof Uint8Array))throw new Error("invalid input bytes");
      return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
    };
    const values=argv.slice(0,3).map((p,i)=>{
      const bytes=read(p);
      const value=parseBytes(bytes);
      hashes[names[i]]=createHash("sha256").update(bytes).digest("hex");
      return value;
    });
    const current_refresh=buildCurrentRefresh(...values,hashes);
    if(argv.length===3)output=JSON.stringify(current_refresh);
    else {
      const base=parseBytes(read(argv[3]));
      require(base && typeof base==="object" && !Array.isArray(base),
        "invalid base report object");
      if(Object.hasOwn(base,"base_inventory_sha256"))
        require(base.base_inventory_sha256===hashes.inventory,"base inventory mismatch");
      // Replace an inherited assessment only when the caller supplies the fifth file.
      // The renderer validates its binding to the new refresh; no clock or defaults are used.
      const report={...base,current_refresh};
      if(argv.length===5)report.current_refresh_age=parseBytes(read(argv[4]));
      output=renderOfflineReport(report);
    }
  } catch {
    error(argv.length===3?"Invalid or unreadable source refresh input; no JSON emitted.\n":
      "Invalid or unreadable report input; no HTML emitted.\n");
    return 1;
  }
  write(output); return 0;
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  process.exitCode=runCli(process.argv.slice(2));
