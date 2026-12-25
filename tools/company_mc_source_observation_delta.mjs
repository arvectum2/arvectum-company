// Pure temporal diagnostics for two supplied review-only source inventories.
// The watcher is not called; no source discovery, admission or readiness.
import {normalizeSourceInventoryCandidate} from "./roadmap_traceability.mjs";

const stamp = value => {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value))
    throw new TypeError("explicit UTC timestamp required");
  const n = Date.parse(value);
  if (!Number.isFinite(n) || new Date(n).toISOString() !==
      (value.includes(".") ? value : value.replace("Z", ".000Z")))
    throw new TypeError("invalid UTC timestamp");
  return n;
};
const stable = x => x && typeof x === "object"
  ? (Array.isArray(x) ? "[" + x.map(stable).join(",") + "]" :
    "{" + Object.keys(x).sort().map(k => JSON.stringify(k) + ":" + stable(x[k])).join(",") + "}")
  : JSON.stringify(x);
const refs = index => new Map(index.projects.flatMap(p => p.source_refs.map(r =>
  [r.source_id, r.source])));
const same = (a, b) => stable(a) === stable(b);

function compareRef(old, next) {
  if (!old) return "source_added";
  if (!next) return "source_absent_after";
  if (!same(old.baseline_ref, next.baseline_ref)) return "historical_pin_mismatch";
  const a = old.current_path_observation, b = next.current_path_observation;
  if (a.state !== "local_blob_observed") {
    return b.state === "local_blob_observed" ? "unknown_to_observed" : "unknown_both";
  }
  if (b.state !== "local_blob_observed") return "observed_to_unknown";
  const equalSHA = a.sha256 === b.sha256;
  const equalBlob = a.blob_oid === b.blob_oid;
  const equalBytes = a.bytes === b.bytes;
  if (equalSHA !== equalBlob || (equalSHA && !equalBytes) ||
      (a.commit === b.commit && !equalSHA))
    return "inconsistent_fingerprint";
  if (a.commit === b.commit && a.last_path_commit_at !== null &&
      b.last_path_commit_at !== null && a.last_path_commit_at !== b.last_path_commit_at)
    return "inconsistent_commit_metadata";
  return equalSHA ? (a.commit === b.commit ? "same_observation" :
    "same_bytes_different_revision") : "content_changed";
}

export function compareSourceObservationSnapshots({
  before, after, beforeObservedAtUtc, afterObservedAtUtc, evaluatedAtUtc, maxAgeSeconds
}) {
  // Validate each independently; prior-mode source-index normalization intentionally
  // preserves the existing snapshot as_of, not chronological observation dates.
  const prev = normalizeSourceInventoryCandidate(before);
  const curr = normalizeSourceInventoryCandidate(after);
  if (!same(prev.baseline, curr.baseline) ||
      !same(prev.legacy_source_manifest, curr.legacy_source_manifest))
    throw new TypeError("incompatible source inventory baselines");
  const a = stamp(beforeObservedAtUtc);
  const b = stamp(afterObservedAtUtc);
  const now = stamp(evaluatedAtUtc);
  if (a >= b || b > now || prev.as_of !== beforeObservedAtUtc.slice(0, 10) ||
      curr.as_of !== afterObservedAtUtc.slice(0, 10))
    throw new TypeError("unordered or mismatched observation timestamps");
  if (!Number.isSafeInteger(maxAgeSeconds) || maxAgeSeconds < 0 ||
      maxAgeSeconds > Number.MAX_SAFE_INTEGER / 1000)
    throw new TypeError("explicit nonnegative age limit required");
  const priorRefs = refs(prev), currentRefs = refs(curr);
  const statuses = {};
  const sourceResults = [...new Set([...priorRefs.keys(), ...currentRefs.keys()])].sort().map(source_id => {
    const status = compareRef(priorRefs.get(source_id), currentRefs.get(source_id));
    statuses[status] = (statuses[status] || 0) + 1;
    return {source_id, status};
  });
  const ageMs = now - b;
  return {
    schema: "arvectum.company.mc-source-observation-delta/1",
    scope: "supplied_review_only_observations",
    before_as_of: prev.as_of,
    after_as_of: curr.as_of,
    before_observed_at_utc: beforeObservedAtUtc,
    after_observed_at_utc: afterObservedAtUtc,
    evaluated_at_utc: evaluatedAtUtc,
    elapsed_between_observations_ms: b - a,
    after_age_ms: ageMs,
    max_age_seconds: maxAgeSeconds,
    after_age_exceeds_supplied_limit: ageMs > maxAgeSeconds * 1000,
    counts_by_reference_status: statuses,
    source_results: sourceResults,
    observation_timestamps_authenticated: false,
    complete_company_coverage: false,
    actual_acceptance_verified: false,
    execution_authorized: false,
  };
}
