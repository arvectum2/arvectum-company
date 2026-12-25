"""Compare allowlisted, caller-supplied version declarations; not resolved versions."""
import re

from tools.aec001_stack_overlap import TECH

_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]+")
_NUM = r"[0-9]{1,6}"
_COMPONENT = rf"(?:{_NUM}|[xX*])"
_VERSION = rf"v?{_NUM}(?:\.{_COMPONENT}){{0,3}}(?:[-.]?(?:alpha|beta|preview|a|b|rc|dev|post)\.?{_NUM})?"
_CLAUSE = rf"(?:>=|<=|==|!=|~=|>|<|\^|~|=)?\s*{_VERSION}"
_CONSTRAINT = re.compile(rf"{_CLAUSE}(?:(?:\s*,\s*|\s+){_CLAUSE})*")


def _repository(value):
    if type(value) is not str or not _REPOSITORY.fullmatch(value):
        raise ValueError("invalid repository identity")
    name = value.split("/")[1]
    if name in (".", "..") or name.lower().endswith(".git"):
        raise ValueError("noncanonical repository identity")
    return value.lower()


def _safe_constraint(value):
    if type(value) is not str:
        raise ValueError("invalid version declaration")
    value = value.strip()
    # Restrict output to simple numeric comparator clauses; no arbitrary refs,
    # URLs, local paths, redacted values, build metadata or raw opaque strings.
    if len(value) > 80 or not _CONSTRAINT.fullmatch(value):
        return None
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"([<>=~^!]+) ", r"\1", value)
    return re.sub(r"\s*,\s*", ", ", value)


def compare_declared_versions(records):
    """Summarize exact textual declaration sets for packages shared by >=2 repos.

    Missing, empty and unsupported version declarations are never treated as a
    matching constraint. Partial evidence stays marked even if other complete
    declarations differ. No compatibility, lockfile or runtime conclusion.
    """
    if type(records) not in (list, tuple):
        raise ValueError("invalid records")
    observed = {}
    seen = set()
    for record in records:
        if type(record) is not dict:
            raise ValueError("invalid declaration record")
        repo = _repository(record.get("repository"))
        deps = record.get("dependency_names")
        tech = record.get("technologies", [])
        if repo in seen:
            raise ValueError("duplicate repository identity")
        if (type(deps) not in (list, tuple) or any(type(d) is not str for d in deps)
                or type(tech) not in (list, tuple)):
            raise ValueError("invalid declaration record")
        seen.add(repo)
        known_deps = set(deps) & TECH.keys()
        parsed = {}
        for row in tech:
            if type(row) is not dict or type(row.get("package")) is not str:
                raise ValueError("invalid technology row")
            package = row["package"]
            if package not in TECH:
                continue
            if package not in known_deps or package in parsed:
                raise ValueError("inconsistent technology row")
            versions = row.get("declared_versions")
            if versions is None:
                versions = []
            if type(versions) not in (list, tuple):
                raise ValueError("invalid declared versions")
            recognized = [_safe_constraint(value) for value in versions]
            values = sorted(set(v for v in recognized if v is not None))
            complete = bool(values) and all(v is not None for v in recognized)
            parsed[package] = (values, complete)
        for package in known_deps:
            values, complete = parsed.get(package, ([], False))
            observed.setdefault(package, []).append({
                "repository": repo,
                "recognized_constraints": values,
                "evidence": "complete" if complete else "partial" if values else "unknown",
            })

    packages = []
    for package, consumers in sorted(observed.items()):
        if len(consumers) < 2:
            continue
        consumers = sorted(consumers, key=lambda row: row["repository"])
        complete_sets = {tuple(row["recognized_constraints"]) for row in consumers
                         if row["evidence"] == "complete"}
        complete_count = sum(row["evidence"] == "complete" for row in consumers)
        if len(complete_sets) > 1:
            classification = "different_textual_declarations"
        elif complete_count == len(consumers):
            classification = "matching_textual_declarations"
        else:
            classification = "insufficient_comparable_declarations"
        packages.append({
            "package": package, "display": TECH[package],
            "declaring_repositories": len(consumers),
            "complete_comparable_repositories": complete_count,
            "unknown_or_partial_repositories": len(consumers) - complete_count,
            "classification": classification, "consumers": consumers,
        })
    return {"schema": "aec001-declared-versions-v1",
            "scope": "declared_input_only", "repo_count": len(seen),
            "shared_packages": packages,
            "actual_runtime_versions_verified": False,
            "compatibility_verified": False,
            "complete_coverage_verified": False}
