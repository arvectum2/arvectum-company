"""Structural transitive explanations of already supplied native board markers."""
from collections import Counter
from tools.company_mc_dependency_explanations import explain_dependency_observations
from tools.native_spec_inventory import task_marker_observations, task_dependency_observations

_KNOWN = {"explicit_none", "literal_dependencies_matched"}


def review_native_dependency_chain(task_markers, graph=None):
    """Use the existing validator; no live readiness or acceptance assessment."""
    direct = explain_dependency_observations(task_markers, graph)
    rows = {r["task_id"]: r for r in direct["rows"]}
    ids = sorted(rows)
    adj = {i: set(x["task_id"] for x in rows[i]["matched_prerequisites"] or ())
           for i in ids}
    # Explicit self references are retained separately by the existing parser;
    # they are observed cycle evidence, not a new matched edge.
    self_refs = {i for i in ids if any(x["reason"] == "self_reference"
                 and x["task_id"] == i for x in rows[i]["unresolved_references"] or ())}
    for i in self_refs:
        adj[i].add(i)
    # Iterative reachability prevents recursion overflow on long native chains.
    # One result per observed identity; no repeated path enumeration.
    reachable = {}
    for i in ids:
        seen, todo = set(), list(adj[i])
        while todo:
            j = todo.pop()
            if j in seen:
                continue
            seen.add(j)
            todo.extend(adj[j] - seen)
        reachable[i] = seen
    cyclic = {i for i in ids if i in reachable[i]}
    groups, remaining = [], set(cyclic)
    while remaining:
        i = min(remaining)
        component = sorted(j for j in reachable[i] if i in reachable[j])
        groups.append(component)
        remaining.difference_update(component)
    items = []
    unknown_ids = {i for i, row in rows.items() if row["dependency_observation"] not in _KNOWN}
    for i in ids:
        reached = reachable[i]
        chain_unknown = sorted(({i}|reached) & unknown_ids)
        observed_cycles = sorted(reached & cyclic)
        if i in cyclic:
            status = "OBSERVED_LITERAL_CYCLE"
        elif observed_cycles:
            status = "REACHES_OBSERVED_LITERAL_CYCLE"
        elif chain_unknown:
            status = "INCOMPLETE_LITERAL_CHAIN"
        else:
            status = "NO_CYCLE_IN_DECLARED_REACHABLE_CHAIN"
        dependencies = sorted(reached - {i})
        reasons = None if graph is None else {
            "open_marker_ids": [j for j in dependencies if rows[j]["task_marker_state"] == "open"],
            "checked_unverified_marker_ids": [j for j in dependencies
                       if rows[j]["task_marker_state"] == "checked_unverified"],
            "unknown_marker_ids": [j for j in dependencies if rows[j]["task_marker_state"]
                       not in {"open", "checked_unverified"}],
        }
        items.append({"task_id": i, "task_marker_state": rows[i]["task_marker_state"],
                      "structural_observation": status,
                      "observed_reachable_prerequisite_ids": None if graph is None else dependencies,
                      "observed_cycle_ids": None if graph is None else observed_cycles,
                      "incomplete_chain_declaration_ids": chain_unknown,
                      "source_marker_prerequisites": reasons,
                      "actual_readiness": "NOT_ASSESSED"})
    return {"schema":"company.mc.native-dependency-chain/1",
            "observed_task_ids": len(ids),
            "observed_literal_edge_count": direct["observed_literal_edge_count"],
            "explicit_self_reference_ids": None if graph is None else sorted(self_refs),
            "observed_cycle_components": None if graph is None else groups,
            "unparsed_marker_rows": direct["unparsed_marker_rows"],
            "structural_observation_counts": dict(sorted(Counter(
                r["structural_observation"] for r in items).items())),
            "rows": items,
            "complete_project_coverage": False, "actual_acceptance_verified": False,
            "authority_access_freshness_assessed": False, "execution_authorized": False,
            "operational_readiness_assessed": False}


def review_supplied_board(text):
    """Parse explicitly held same-board text only through the existing helpers."""
    return review_native_dependency_chain(task_marker_observations(text)["tasks"],
                                          task_dependency_observations(text))
