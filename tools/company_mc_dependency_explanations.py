"""Pure explanations of supplied literal dependency observations; not a work queue."""
from collections import Counter
import re

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*")
_MARKERS = {"open", "checked_unverified", "unknown_marker", "unknown_duplicate_id"}
_STATES = {"explicit_none", "literal_dependencies_matched", "partial_literal_dependencies",
           "unknown_unresolved_dependencies", "unknown_duplicate_task_identity",
           "unknown_unspecified", "unknown_malformed", "unknown_duplicate_reference"}
_LIST_STATES = {"literal_dependencies_matched", "partial_literal_dependencies",
                "unknown_unresolved_dependencies"}
_TARGET_REASON = {"open": "source_marker_open",
                  "checked_unverified": "source_marker_checked_unverified",
                  "unknown_marker": "source_marker_unknown"}


def _valid_id(value):
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def _id_list(values):
    return (isinstance(values, list) and all(_valid_id(v) for v in values)
            and len(values) == len(set(values)))


def _check_declarations(declarations, duplicate, state, matched, unresolved):
    """Bind emitted row facts to the parser's retained literal declarations."""
    if (not isinstance(declarations, list)
            or (len(declarations) < 2 if duplicate else len(declarations) != 1)):
        raise ValueError("declaration count disagrees with task identity")
    lines = set()
    for row in declarations:
        if (not isinstance(row, dict)
                or set(row) != {"line", "declaration", "literal_mentions"}
                or type(row["line"]) is not int or row["line"] <= 0 or row["line"] in lines
                or not isinstance(row["declaration"], str)
                or not isinstance(row["literal_mentions"], list)
                or not all(_valid_id(v) for v in row["literal_mentions"])):
            raise ValueError("invalid literal declaration record")
        lines.add(row["line"])
        kind, mentions = row["declaration"], row["literal_mentions"]
        if kind == "list":
            valid = bool(mentions) and len(mentions) == len(set(mentions))
        elif kind == "duplicate_reference":
            valid = len(mentions) > len(set(mentions))
        else:
            valid = kind in {"none", "unspecified", "malformed"} and not mentions
        if not valid:
            raise ValueError("invalid literal declaration shape")
    # Ambiguous source rows retain their declarations but never resolve edges.
    if duplicate:
        return
    if kind == "list":
        if state not in _LIST_STATES or set(mentions) != set(matched) | set(unresolved):
            raise ValueError("literal targets disagree with dependency observation")
    else:
        expected = "explicit_none" if kind == "none" else "unknown_" + kind
        if state != expected:
            raise ValueError("literal declaration disagrees with dependency observation")


def explain_dependency_observations(task_markers, graph=None):
    """Use explicit same-board marker states and optional PR78 observation result.

    Never equate a checked marker with accepted prerequisite work. Missing
    source facts stay unknown. This describes direct dependencies only.
    """
    if (not isinstance(task_markers, dict)
            or any(not _valid_id(k) or not isinstance(v, str) or v not in _MARKERS
                   for k, v in task_markers.items())):
        raise ValueError("invalid task-marker map")
    links, edges, unparsed = {}, [], None
    if graph is not None:
        if (not isinstance(graph, dict) or graph.get("actual_acceptance_verified") is not False
                or not isinstance(graph.get("task_links"), dict)
                or not isinstance(graph.get("observed_literal_edges"), list)
                or not isinstance(graph.get("unparsed_markers"), list)):
            raise ValueError("invalid dependency observation")
        links = graph["task_links"]
        if not set(links) <= set(task_markers):
            raise ValueError("dependency source missing from marker map")
        unparsed = len(graph["unparsed_markers"])
        for identity, row in links.items():
            if not isinstance(row, dict) or row.get("task_marker_state") != task_markers[identity]:
                raise ValueError("dependency observation/marker mismatch")
            state = row.get("dependency_state")
            matched, unresolved = row.get("matched_dependency_ids"), row.get("unresolved_dependency_ids")
            if (not isinstance(state, str) or state not in _STATES or not _id_list(matched)
                    or not isinstance(unresolved, dict)
                    or not all(_valid_id(v) for v in unresolved)
                    or set(matched) & set(unresolved)):
                raise ValueError("invalid dependency observation row")
            if ((state == "unknown_duplicate_task_identity")
                    != (task_markers[identity] == "unknown_duplicate_id")):
                raise ValueError("ambiguous source identity")
            expected_presence = {"literal_dependencies_matched": (True, False),
                                 "partial_literal_dependencies": (True, True),
                                 "unknown_unresolved_dependencies": (False, True)}
            if (bool(matched), bool(unresolved)) != expected_presence.get(state, (False, False)):
                raise ValueError("dependency observation state mismatch")
            _check_declarations(row.get("declarations"),
                                task_markers[identity] == "unknown_duplicate_id",
                                state, matched, unresolved)
            for target in matched:
                if (target == identity or target not in task_markers
                        or task_markers[target] == "unknown_duplicate_id"):
                    raise ValueError("invalid matched dependency")
                edges.append([identity, target])
            for target, reason in unresolved.items():
                expected = ("self_reference" if target == identity else
                            "unknown_target" if target not in task_markers else
                            "duplicate_target_identity" if task_markers[target] == "unknown_duplicate_id"
                            else None)
                if expected is None or reason != expected:
                    raise ValueError("invalid unresolved dependency reason")
        supplied = graph["observed_literal_edges"]
        if (not all(isinstance(e, list) and len(e) == 2 and all(_valid_id(x) for x in e)
                    for e in supplied) or sorted(supplied) != sorted(edges)):
            raise ValueError("dependency edge mismatch")

    rows = []
    for identity, marker in sorted(task_markers.items()):
        link = links.get(identity)
        matched = unresolved = None
        if link is None:
            observation = "graph_observation_missing"
            explanation = "dependency_observation_unknown"
        else:
            observation = link["dependency_state"]
            if observation in _LIST_STATES or observation == "explicit_none":
                matched = [{"task_id": target, "task_marker_state": task_markers[target],
                            "reason": _TARGET_REASON[task_markers[target]]}
                           for target in sorted(link["matched_dependency_ids"])]
                unresolved = [{"task_id": target, "reason": reason}
                              for target, reason in sorted(link["unresolved_dependency_ids"].items())]
            if observation == "explicit_none":
                explanation = "no_prerequisites_declared"
            elif observation == "literal_dependencies_matched":
                explanation = "prerequisite_acceptance_unverified"
            else:
                explanation = "dependency_observation_unknown"
        rows.append({"task_id": identity, "task_marker_state": marker,
                     "dependency_observation": observation, "explanation": explanation,
                     "matched_prerequisites": matched, "unresolved_references": unresolved})
    return {"schema": "company.mc.dependency-explanations/1",
            "task_count": len(rows),
            "observed_literal_edge_count": None if graph is None else len(edges),
            "unparsed_marker_rows": unparsed,
            "explanation_counts": dict(sorted(Counter(r["explanation"] for r in rows).items())),
            "rows": rows,
            "actual_acceptance_verified": False,
            "complete_project_coverage": False,
            "operational_readiness_assessed": False}
