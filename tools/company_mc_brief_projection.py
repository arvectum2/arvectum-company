"""Pure projection of explicitly supplied partial project-source observations."""
import json
import re

EXAMINED = "examined_native_boards_partial"
NO_BOARD = "no_native_board_observed_in_examined_path"
UNKNOWN = "source_unknown_or_shared_attribution"
_COVERAGE = (EXAMINED, NO_BOARD, UNKNOWN)
_MARKERS = ("checked_unverified", "open", "unknown_duplicate_id")
_BOARD = ("native_boards_observed", "strict_parser_pass", "strict_parser_hold")
_REMAINDER = ("unparsed_marker_rows", "roadmap_sources_observed")
_COUNTS = frozenset(_MARKERS + _BOARD + _REMAINDER)
_PROJECT_FIELDS = frozenset(("project_id", "label", "coverage", "source_commit", "counts"))


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def _count(x):
    return type(x) is int and x >= 0


def exact_count_tree(value, expected):
    """Compare projection count trees; unknown is not zero, bool is not int."""
    if type(expected) is dict:
        return (type(value) is dict and set(value) == set(expected)
                and all(exact_count_tree(value[k], expected[k]) for k in expected))
    if expected is None:
        return value is None
    return _count(value) and value == expected


def projection_json_bytes(x):
    """Exact established compact UTF-8 bytes for offline AMC projections."""
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def project_brief_counts(*, registry, observations, expected_totals):
    """Compare provided identities and counts; never discover or verify sources.

    Registry maps the caller-provided current project IDs to their labels.
    The separate historical-card source is deliberately outside this interface.
    Unknown observations have null counts, never an assumed zero.
    Marker totals describe observed source rows, not completion or acceptance.
    """
    _require(type(registry) is dict and bool(registry)
             and all(_text(k) and _text(v) for k, v in registry.items())
             and len(set(registry.values())) == len(registry), "invalid registry")
    _require(type(observations) is list and len(observations) == len(registry),
             "incomplete observation identity set")
    cards = []
    seen = set()
    for row in observations:
        _require(type(row) is dict and set(row) == _PROJECT_FIELDS, "invalid observation")
        pid = row["project_id"]
        _require(_text(pid) and pid in registry and pid not in seen
                 and row["label"] == registry[pid], "unknown or duplicate identity")
        seen.add(pid)
        coverage = row["coverage"]
        _require(coverage in _COVERAGE, "invalid coverage")
        commit, counts = row["source_commit"], row["counts"]
        _require(type(counts) is dict and set(counts) == _COUNTS, "invalid count fields")
        if coverage == UNKNOWN:
            _require(commit is None and all(v is None for v in counts.values()),
                     "unknown source must not imply counts")
        else:
            _require(type(commit) is str and re.fullmatch(r"[0-9a-f]{40}", commit)
                     is not None, "explicit local source revision required")
            if coverage == EXAMINED:
                _require(all(_count(v) for v in counts.values())
                         and counts["native_boards_observed"] > 0,
                         "examined boards require nonnegative observed counts")
                _require(counts["strict_parser_pass"] + counts["strict_parser_hold"]
                         == counts["native_boards_observed"], "board count mismatch")
            else:
                _require(type(counts["native_boards_observed"]) is int
                         and counts["native_boards_observed"] == 0
                         and _count(counts["roadmap_sources_observed"])
                         and all(counts[k] is None for k in _COUNTS -
                                 {"native_boards_observed", "roadmap_sources_observed"}),
                         "missing board must not imply task counts")
        cards.append(dict(project_id=pid, label=registry[pid], coverage=coverage,
                          source_commit=commit, counts=dict(counts),
                          actual_acceptance_verified=False,
                          remote_current_verified=False))
    _require(seen == set(registry), "identity conservation failure")
    cards.sort(key=lambda row: row["project_id"])
    def total(key):
        values = [x["counts"][key] for x in cards if x["counts"][key] is not None]
        return sum(values) if values else None
    summary = dict(projects=len(cards), native_boards=total("native_boards_observed"),
                   marker_id_counts={k: total(k) for k in _MARKERS},
                   strict_pass=total("strict_parser_pass"),
                   strict_hold=total("strict_parser_hold"),
                   unparsed_marker_rows=total("unparsed_marker_rows"),
                   roadmap_sources_observed=total("roadmap_sources_observed"),
                   coverage_counts={k: sum(x["coverage"] == k for x in cards)
                                    for k in _COVERAGE})
    _require(exact_count_tree(expected_totals, summary), "aggregate conservation failure")
    return dict(coverage="partial", cards=cards, summary=summary,
                actual_acceptance_verified=False, complete_company_coverage=False)
