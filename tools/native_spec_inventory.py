"""Read-only native Spec Kit inventory; no claim of actual acceptance.

Reads committed artifacts, never working trees or private originals.
The report contains identifiers/counts only, not contractual/customer text.
"""
import argparse
import csv
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

PROFILES = {
    "musbread": {
        "packages": ["001-contract-tz-traceability", "002-signed-contract"],
        "pin": "e1504385d6227c44611027dc0547bcd8f0e6105e",
    },
    "compliance": {
        "packages": ["001-foundation-and-static-scan",
                     "002-browser-consent-observation",
                     "003-verified-egress-gateway"],
        "pin": "e3091d8569db1aa9bafd02238a46495030783491",
    },
}
TASK = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+([A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*)\b", re.M)
TASK_LINE = re.compile(r"^\s*[-*]\s+\[[ xX]\]", re.M)
REQ = re.compile(r"^\s*[-*]\s+((?:FR|AT)-\d+(?:-\d+)*):", re.M)
TZ_ROW = re.compile(r"^\|\s*(TZ-\d{3})\s*\|", re.M)


def unique(values, label):
    if len(values) != len(set(values)):
        raise ValueError(f"{label}: duplicate IDs")
    return sorted(values)


def task_inventory(text):
    rows = TASK.findall(text)
    if len(rows) != len(TASK_LINE.findall(text)):
        raise ValueError("unparsed checklist task: explicit ID required")
    if not rows:
        raise ValueError("empty tasks board")
    unique([i for _, i in rows], "tasks")
    return {i: "checked_unverified" if mark.lower() == "x" else "open"
            for mark, i in rows}


def _task_marker_rows(text):
    row = re.compile(r"^\s*[-*]\s+\[([ xX!~])\]")
    for line_no, line in enumerate(text.splitlines(), 1):
        mark = row.match(line)
        if not mark:
            continue
        marker = mark.group(1)
        # Preserve nonstandard marks as unknown; extract only the existing ID grammar.
        candidate = line[:mark.start(1)] + " " + line[mark.end(1):]
        task = TASK.match(candidate)
        yield (line_no, marker, task.group(2) if task else None,
               candidate[task.end():] if task else "")


def task_marker_observations(text):
    """Partial diagnostic index of literal checklist marks, not task acceptance.

    Unparsed rows and repeated IDs remain visible, never counted as checked/open.
    The strict task_inventory contract remains unchanged.
    """
    by_id = {}
    unparsed = []
    for line_no, marker, identity, _ in _task_marker_rows(text):
        obs = {"line": line_no, "marker": marker}
        if identity is None:
            unparsed.append(obs)
        else:
            by_id.setdefault(identity, []).append(obs)
    tasks, duplicates = {}, {}
    for identity, occurrences in sorted(by_id.items()):
        if len(occurrences) > 1:
            duplicates[identity] = occurrences
            tasks[identity] = "unknown_duplicate_id"
        else:
            marker = occurrences[0]["marker"]
            tasks[identity] = ("checked_unverified" if marker.lower() == "x"
                               else "open" if marker == " " else "unknown_marker")
    return {"tasks": tasks, "task_counts": dict(Counter(tasks.values())),
            "duplicate_ids": duplicates, "unparsed_markers": unparsed,
            "marker_occurrences": len(unparsed) + sum(map(len, by_id.values())),
            "actual_acceptance_verified": False}


# Bounded to the recognized spec.md definition families. No range expansion
# or interpretation of free text, and no matching across specs.
LITERAL_REQUIREMENT = re.compile(r"(?<![\w-])(?:FR-\d+(?:-\d+)*|AT-\d+(?:-\d+)*|MC-R\d+)(?![\w-])")


def task_requirement_link_observations(text, requirement_ids, duplicate_requirement_ids=()):
    """Return literal same-line/same-spec references, not semantic coverage."""
    definitions = set(unique(list(requirement_ids), "requirement definitions"))
    ambiguous = set(unique(list(duplicate_requirement_ids), "ambiguous definitions"))
    if not ambiguous <= definitions or not all(
            isinstance(i, str) and LITERAL_REQUIREMENT.fullmatch(i) for i in definitions):
        raise ValueError("invalid literal definition inventory")
    markers = task_marker_observations(text)
    mentions = {i: set() for i in markers["tasks"]}
    for _, _, identity, suffix in _task_marker_rows(text):
        if identity is not None:
            mentions[identity].update(LITERAL_REQUIREMENT.findall(suffix))
    links = {}
    for identity, state in markers["tasks"].items():
        cited = mentions[identity]
        unresolved = cited - definitions | (cited & ambiguous)
        if state == "unknown_duplicate_id":
            matched = set()
            unresolved = cited
            link_state = "unknown_duplicate_task_identity"
        else:
            matched = cited & (definitions - ambiguous)
            if not cited:
                link_state = "unknown_unspecified_literal_reference"
            elif not matched:
                link_state = "unknown_unmatched_literal_reference"
            elif unresolved:
                link_state = "partial_literal_reference"
            else:
                link_state = "literal_reference_matched"
        links[identity] = {"task_marker_state": state, "link_state": link_state,
                           "literal_mentions": sorted(cited),
                           "matched_requirement_ids": sorted(matched),
                           "unresolved_requirement_ids": sorted(unresolved)}
    covered = {i for link in links.values() for i in link["matched_requirement_ids"]}
    return {"task_links": links,
            "link_counts": dict(Counter(link["link_state"] for link in links.values())),
            "recognized_requirement_ids": sorted(definitions),
            "ambiguous_requirement_ids": sorted(ambiguous),
            "requirements_without_literal_task_reference": sorted(definitions - covered),
            "unparsed_markers": markers["unparsed_markers"],
            "actual_acceptance_verified": False}


# Only explicitly labelled, same-board dependency declarations are observed.
# A missing or unrecognized declaration is not a declaration of zero dependencies.
_DEP_LABEL = re.compile(r"(?<![\w-])(?:Dependencies|Зависимости):")
_DEP_ID = r"[A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*"
_DEP_LIST = re.compile(rf"{_DEP_ID}(?:[ \t]*,[ \t]*{_DEP_ID})*")


def task_dependency_observations(text):
    """Observe literal dependencies only; do not infer readiness or acceptance.

    Supported grammar is a trailing labelled, comma-separated ID list or
    explicit 'none'/'нет', with an optional final period. Ambiguous/malformed
    declarations and duplicate identities never yield trusted edges.
    """
    if not isinstance(text, str):
        raise ValueError("task board must be text")
    markers = task_marker_observations(text)
    tasks = markers["tasks"]
    declarations = {}
    for line_no, _, identity, suffix in _task_marker_rows(text):
        if identity is None:
            continue
        labels = list(_DEP_LABEL.finditer(suffix))
        mentions = []
        if not labels:
            declaration = "unspecified"
        elif len(labels) != 1:
            declaration = "malformed"
        else:
            value = suffix[labels[0].end():].strip()
            if value.endswith("."):
                value = value[:-1].rstrip()
            if value in {"none", "нет"}:
                declaration = "none"
            elif _DEP_LIST.fullmatch(value):
                mentions = [v.strip() for v in value.split(",")]
                declaration = ("list" if len(set(mentions)) == len(mentions)
                               else "duplicate_reference")
            else:
                declaration = "malformed"
        declarations.setdefault(identity, []).append(
            dict(line=line_no, declaration=declaration, literal_mentions=mentions))

    links = {}
    edges = []
    for identity, marker in tasks.items():
        rows = declarations[identity]
        matched, unresolved = [], {}
        if marker == "unknown_duplicate_id":
            state = "unknown_duplicate_task_identity"
        else:
            row = rows[0]
            declaration = row["declaration"]
            if declaration == "none":
                state = "explicit_none"
            elif declaration != "list":
                state = "unknown_" + declaration
            else:
                for target in sorted(row["literal_mentions"]):
                    if target == identity:
                        unresolved[target] = "self_reference"
                    elif target not in tasks:
                        unresolved[target] = "unknown_target"
                    elif tasks[target] == "unknown_duplicate_id":
                        unresolved[target] = "duplicate_target_identity"
                    else:
                        matched.append(target)
                        edges.append([identity, target])
                state = ("partial_literal_dependencies" if matched
                         else "unknown_unresolved_dependencies") if unresolved else "literal_dependencies_matched"
        links[identity] = dict(task_marker_state=marker, dependency_state=state,
                               declarations=rows, matched_dependency_ids=matched,
                               unresolved_dependency_ids=unresolved)
    return dict(task_links=links,
                link_counts=dict(Counter(v["dependency_state"] for v in links.values())),
                observed_literal_edges=sorted(edges),
                unparsed_markers=markers["unparsed_markers"],
                actual_acceptance_verified=False)

def parse_museum(registry, spec, acceptance):
    rows = list(csv.DictReader(io.StringIO(registry), delimiter="^"))
    ids = unique([r["ID"] for r in rows], "museum registry")
    if ids != [f"TZ-{i:03d}" for i in range(1, 326)]:
        raise ValueError("museum 325-ID baseline mismatch")
    # Spec is a human-readable source map; multiple text references are allowed.
    spec_ids = set(re.findall(r"\bTZ-\d{3}\b", spec))
    acc_ids = set(unique(TZ_ROW.findall(acceptance), "acceptance table"))
    if set(ids) != spec_ids or set(ids) != acc_ids:
        raise ValueError("museum requirement coverage mismatch")
    acc = {}
    for line in acceptance.splitlines():
        m = TZ_ROW.match(line)
        if m:
            parts = [v.strip() for v in line.strip("|").split("|")]
            acc[m.group(1)] = parts[2]
    statuses = {"Да": "reported_done_unverified",
                "Частично": "partial", "Нет": "open"}
    result = {}
    for r in rows:
        i, state = r["ID"], r["Фактически готово"]
        if state not in statuses or acc.get(i) != state:
            raise ValueError(f"museum status discrepancy: {i}")
        result[i] = statuses[state]
    return result


def parse_signed_clauses(checklist, crosswalk):
    ids = unique(re.findall(r"^\|\s*(\d+(?:\.\d+)+)\s*\|", checklist, re.M),
                 "signed checklist")
    rows = list(csv.DictReader(io.StringIO(crosswalk.lstrip("\ufeff")), delimiter=";"))
    cross_ids = unique([r["Пункт договора"] for r in rows], "contract crosswalk")
    if len(ids) != 124:
        raise ValueError("signed checklist 124-ID baseline mismatch")
    return {i: "source_indexed_acceptance_unverified" for i in ids}, {
        "crosswalk_only": sorted(set(cross_ids) - set(ids)),
        "checklist_only": sorted(set(ids) - set(cross_ids)),
        "crosswalk_count": len(cross_ids),
        "reconciliation_required": set(cross_ids) != set(ids),
    }


def parse_compliance(spec):
    ids = unique(REQ.findall(spec), "compliance requirements")
    if not any(i.startswith("FR-") for i in ids) or not any(i.startswith("AT-") for i in ids):
        raise ValueError("missing FR or AT definitions")
    return ids


def read_git(repo, commit, path, *, raw=False, env=None):
    """Read the supplied commit/path; raw mode preserves exact Git blob bytes."""
    if raw:
        return subprocess.check_output(
            ["git", "-C", str(repo), "show", f"{commit}:{path}"],
            env=env, stderr=subprocess.DEVNULL)
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{commit}:{path}"],
        encoding="utf-8", errors="strict")


def observe(project, repo, ref):
    conf = PROFILES[project]
    commit = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--verify", ref + "^{commit}"],
        encoding="utf-8").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("invalid commit")
    tracked = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit, "specs"],
        encoding="utf-8").splitlines()
    discovered = {p.split("/")[1] for p in tracked
                  if p.count("/") == 2 and p.endswith(("/spec.md", "/plan.md", "/tasks.md"))}
    if discovered != set(conf["packages"]):
        raise ValueError("Spec Kit package set changed; adapter reconciliation required: "
                         + repr(sorted(discovered ^ set(conf["packages"]))))
    source_paths = []
    def read(path):
        data = read_git(repo, commit, path)
        source_paths.append(path)
        return data
    packages = {}
    for pkg in conf["packages"]:
        prefix = f"specs/{pkg}"
        spec = read(prefix + "/spec.md")
        read(prefix + "/plan.md")
        board = read(prefix + "/tasks.md")
        task_states = task_inventory(board)
        out = {"tasks": task_states,
               "source_task_counts": dict(Counter(task_states.values()))}
        if project == "musbread" and pkg == conf["packages"][0]:
            out["requirements"] = parse_museum(
                read("docs/tz-audit/requirements.psv"), spec,
                read(prefix + "/acceptance.md"))
            out["mapping"] = "registry_spec_acceptance_id_and_status_checked"
        elif project == "compliance":
            out["requirements"] = {i: "acceptance_unverified"
                                   for i in parse_compliance(spec)}
            # Only literal stable ID references; do not infer mapping by task names.
            explicit = set(re.findall(r"\b(?:FR|AT)-\d+(?:-\d+)*\b", board))
            out["explicit_task_reference_ids"] = sorted(explicit & out["requirements"].keys())
            out["requirements_without_explicit_task_reference"] = sorted(
                out["requirements"].keys() - explicit)
            out["mapping"] = "literal_reference_scan_only"
        else:
            out["requirements"], out["crosswalk_comparison"] = parse_signed_clauses(
                read(prefix + "/contract-clause-checklist.md"),
                read("docs/tz-audit/CONTRACT_CLAUSE_MAP.csv"))
            out["mapping"] = "signed_source_index_comparison_not_acceptance"
        packages[pkg] = out
    return {"schema": "arvectum.company.native-spec-inventory/1", "project": project,
            "commit": commit, "source_paths": sorted(set(source_paths)),
            "coverage": "partial", "authority_provided": False,
            "actual_acceptance_verified": False, "packages": packages}


def continuity(old, new):
    if old["project"] != new["project"]:
        raise ValueError("different project")
    errors = []
    for name, before in old["packages"].items():
        after = new["packages"].get(name)
        if after is None:
            errors.append(f"{name}: package disappeared")
            continue
        for key in ("tasks", "requirements"):
            if before[key] is None:
                continue
            missing = set(before[key]) - set(after[key] or {})
            errors.extend(f"{name}/{key}/{i}: missing" for i in sorted(missing))
    return errors


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project", choices=PROFILES)
    p.add_argument("repo", type=Path)
    p.add_argument("--ref")
    p.add_argument("--baseline", type=Path)
    a = p.parse_args()
    ref = a.ref or PROFILES[a.project]["pin"]
    result = observe(a.project, a.repo, ref)
    prior = observe(a.project, a.repo, PROFILES[a.project]["pin"])
    invalid = continuity(prior, result)
    if a.baseline:
        invalid += continuity(json.loads(a.baseline.read_text()), result)
    if invalid:
        raise SystemExit("\n".join(invalid))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
