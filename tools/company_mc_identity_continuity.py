"""Pure partial source-identity continuity diagnostics; no actual acceptance.

Explicit scope keys preserve the native, legacy and historical source identities.
This comparison never discovers sources or authorizes a migration.
"""

KINDS = {"native", "legacy", "historical"}
FIELDS = {"project_id", "source_id", "source_kind", "task_ids",
          "requirement_ids", "unresolved_markers"}
ID_FIELDS = ("task_ids", "requirement_ids")


def _identifier(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _index(rows):
    if not isinstance(rows, list):
        raise ValueError("source inventory must be an explicit list")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError("invalid source row fields")
        project, source, kind = (row[k] for k in (
            "project_id", "source_id", "source_kind"))
        if not (_identifier(project) and _identifier(source)
                and _identifier(kind) and kind in KINDS):
            raise ValueError("invalid source identity")
        key = (project, source, kind)
        if key in result:
            raise ValueError("duplicate source identity")
        ids = {}
        for field in ID_FIELDS:
            value = row[field]
            if value is None:
                ids[field] = None
                continue
            if not isinstance(value, list) or not all(map(_identifier, value)):
                raise ValueError("invalid identity list")
            if len(value) != len(set(value)):
                raise ValueError("duplicate identity within source")
            ids[field] = set(value)
        unresolved = row["unresolved_markers"]
        if unresolved is not None and (
            type(unresolved) is not int or unresolved < 0
        ):
            raise ValueError("invalid unresolved marker count")
        result[key] = (ids, unresolved)
    return result


def compare_source_identity_continuity(before, after):
    """Compare explicitly supplied observations, not independently proven coverage.

    A missing source is a structural discrepancy in the supplied inventories;
    a present source with null fields is unknown, not an empty observation.
    Nonzero or unknown unresolved markers keep coverage incomplete. Changing
    from legacy/historical to native does not erase the original source key.
    """
    old, new = _index(before), _index(after)
    rows = []
    mismatch = False
    incomplete = False
    for key in sorted(old.keys() | new.keys()):
        prior, current = old.get(key), new.get(key)
        relation = ("added" if prior is None else
                    "absent_after" if current is None else "retained")
        unknown = []
        if relation == "absent_after":
            mismatch = True
        details = {}
        for field in ID_FIELDS:
            p = None if prior is None else prior[0][field]
            c = None if current is None else current[0][field]
            if prior is not None and p is None:
                unknown.append("before_" + field)
            if current is not None and c is None:
                unknown.append("after_" + field)
            missing = sorted(p - c) if p is not None and c is not None else None
            if missing:
                mismatch = True
            details[field] = {
                "before_count": None if p is None else len(p),
                "after_count": None if c is None else len(c),
                "missing_ids": missing,
            }
        for label, observation in (("before", prior), ("after", current)):
            if observation is not None and observation[1] != 0:
                unknown.append(label + "_unresolved_markers")
        if unknown:
            incomplete = True
        rows.append({
            "project_id": key[0], "source_id": key[1], "source_kind": key[2],
            "relation": relation, **details,
            "before_unresolved_markers": None if prior is None else prior[1],
            "after_unresolved_markers": None if current is None else current[1],
            "unknown_reasons": unknown,
        })
    # Empty baseline alone cannot establish coverage of any source universe.
    if not old:
        incomplete = True
    status = ("structural_mismatch" if mismatch else "incomplete" if incomplete
              else "no_identity_loss_detected")
    return {
        "schema": "arvectum.company.mc-source-identity-continuity/1",
        "status": status,
        "baseline_empty": not old,
        "source_results": rows,
        "complete_company_coverage": False,
        "actual_acceptance_verified": False,
    }
