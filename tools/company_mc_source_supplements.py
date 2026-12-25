"""Pure supplemental source-count projection for explicitly supplied project IDs."""
import re

PUBLIC_REMOTE = "public_remote_main_observed"
ISOLATED = "isolated_local_commit_not_canonical"
SCOPES = (PUBLIC_REMOTE, ISOLATED)
METRICS = ("native_boards", "open_markers", "literal_definition_ids",
           "unparsed_marker_rows")
_FIELDS = frozenset(("project_id", "source_id", "source_scope", "source_commit",
                     "source_report_sha256", "counts"))


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def _digest(x, length):
    return type(x) is str and re.fullmatch(r"[0-9a-f]{" + str(length) + r"}", x) is not None


def _public_source_id(value):
    """Canonical GitHub owner/repo identity; ASCII, case insensitive."""
    _require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]+", value)
             is not None, "public source requires GitHub owner/repo")
    repo = value.split("/")[1]
    _require(repo not in (".", "..") and not repo.lower().endswith(".git"),
             "public source requires canonical repository name")
    return value.lower()


def _count(x):
    return type(x) is int and x >= 0


def _same_count_tree(value, expected):
    if type(expected) is dict:
        return (type(value) is dict and set(value) == set(expected)
                and all(_same_count_tree(value[k], expected[k]) for k in expected))
    if expected is None:
        return value is None
    return _count(value) and value == expected


def project_source_supplements(*, registry, observations, expected_totals):
    """Keep supplemental observations separate from the local brief counts.

    Use the same caller-provided identity registry as project_brief_counts.
    This supplements, never replaces, the local brief projection. No source
    authentication, freshness, canonical admission, completion or authority
    is established. At most one observation per project and scope is accepted. Public GitHub
    source IDs are normalized to lower-case owner/repo; isolated IDs stay opaque.
    """
    _require(type(registry) is dict and bool(registry)
             and all(_text(k) and _text(v) for k, v in registry.items())
             and len(set(registry.values())) == len(registry), "invalid registry")
    _require(type(observations) is list, "invalid observations")
    by_project = {p: [] for p in registry}
    scope_rows = {s: [] for s in SCOPES}
    seen, pin_seen, source_projects = set(), set(), {}
    for row in observations:
        _require(type(row) is dict and set(row) == _FIELDS, "invalid observation")
        pid, sid, scope = row["project_id"], row["source_id"], row["source_scope"]
        rev, report = row["source_commit"], row["source_report_sha256"]
        _require(_text(pid) and pid in registry and _text(sid)
                 and _text(scope) and scope in SCOPES, "invalid identity or scope")
        if scope == PUBLIC_REMOTE:
            sid = _public_source_id(sid)
        _require(_digest(rev, 40) and _digest(report, 64), "source pins required")
        _require((pid, scope) not in seen and (sid, rev) not in pin_seen,
                 "duplicate observation or source pin")
        _require(source_projects.get(sid, pid) == pid, "source attributed twice")
        scope_counts = row["counts"]
        _require(type(scope_counts) is dict and set(scope_counts) == set(METRICS)
                 and all(v is None or _count(v) for v in scope_counts.values()),
                 "invalid counts")
        seen.add((pid, scope))
        pin_seen.add((sid, rev))
        source_projects[sid] = pid
        copy = dict(project_id=pid, source_id=sid, source_scope=scope,
                    source_commit=rev, source_report_sha256=report,
                    counts=dict(scope_counts))
        by_project[pid].append(copy)
        scope_rows[scope].append(copy)
    totals = {}
    for scope, rows in scope_rows.items():
        known = {m: [r["counts"][m] for r in rows if r["counts"][m] is not None]
                 for m in METRICS}
        totals[scope] = dict(observed_projects=len(rows),
                             counts={m: sum(v) if v else None for m, v in known.items()},
                             known_observations={m: len(v) for m, v in known.items()})
    _require(_same_count_tree(expected_totals, totals), "supplement aggregate mismatch")
    cards = [dict(project_id=p, label=registry[p],
                  supplements=sorted(by_project[p],
                                     key=lambda r: (r["source_scope"], r["source_id"])))
             for p in sorted(registry)]
    return dict(coverage="supplemental_partial", cards=cards, summary=totals,
                local_counts_modified=False, actual_acceptance_verified=False,
                complete_company_coverage=False, remote_current_verified=False)
