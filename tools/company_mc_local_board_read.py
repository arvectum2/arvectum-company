#!/usr/bin/env python3
"""Read exact supplied local Git task-board objects; no discovery or remote fetch."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from tools.company_mc_supplied_board_receipts import _receipt_index, _oid, _text
from tools.company_mc_supplied_board_receipts import observe_supplied_board_receipts
from tools.native_spec_inventory import read_git
from tools.owner_status_watch import git_blob_sha256


def _env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0",
               GIT_LITERAL_PATHSPECS="1", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    return env


def _git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args],
                                   env=_env(), stderr=subprocess.DEVNULL)


def read_local_board(repo, commit, path):
    """Read one regular blob in the explicitly mapped checkout/commit, byte exact."""
    if not os.path.isabs(repo) or not _oid(commit) or not _text(path) or any(c in path for c in ("\\", "\x00", "\r", "\n")) or any(p in ("", ".", "..") for p in path.split("/")) or path.split("/")[-1] != "tasks.md":
        raise ValueError("explicit local commit and regular tasks.md path required")
    marker = Path(repo) / ".git"
    if marker.is_symlink() or not (marker.is_dir() or marker.is_file()):
        raise ValueError("explicit worktree root required")
    top = os.fsdecode(_git(repo, "rev-parse", "--show-toplevel").rstrip(b"\n"))
    if os.path.realpath(top) != os.path.realpath(repo):
        raise ValueError("mapping is not worktree root")
    if _git(repo, "cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("revision is not a commit")
    entry = _git(repo, "ls-tree", "-z", commit, "--", path)
    parts = entry.split(b"\0")
    if len(parts) != 2 or parts[-1] != b"":
        raise ValueError("missing or ambiguous tree entry")
    head, name = parts[0].split(b"\t", 1)
    mode, typ, oid = head.decode("ascii", "strict").split()
    if mode not in ("100644", "100755") or typ != "blob" or not _oid(oid) or name != path.encode("utf-8", "strict"):
        raise ValueError("not an exact regular board blob")
    return oid, read_git(repo, commit, path, raw=True, env=_env())


def _mapping(supplied, prior):
    if not isinstance(supplied, dict):
        raise ValueError("explicit repository mapping required")
    permitted = {r["repository"].lower() for r in prior}
    result, seen_paths = {}, set()
    for key, row in supplied.items():
        if not _text(key) or key.lower() not in permitted or key.lower() in result or not isinstance(row, dict) or set(row) != {"local_path", "commit"}:
            raise ValueError("invalid or overlapping repository mapping")
        path = row["local_path"]
        if not _text(path) or not os.path.isabs(path) or any(c in path for c in ("\x00", "\r", "\n")) or not _oid(row["commit"]):
            raise ValueError("explicit absolute local path and commit required")
        canonical = os.path.realpath(path)
        if canonical in seen_paths:
            raise ValueError("one checkout mapped twice")
        seen_paths.add(canonical)
        result[key.lower()] = (path, row["commit"])
    return result


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def observe_local_boards(source, *, reader=read_local_board, clock=_utc_now):
    """Return receipt-derived counts, never raw text or local filesystem paths."""
    if not isinstance(source, dict) or set(source) != {"schema", "prior_boards", "local_repositories"} or source["schema"] != "company.mc.local-board-read-input/1":
        raise ValueError("invalid local board input")
    prior = source["prior_boards"]
    index = _receipt_index(prior, True)  # exact identity and allowed tasks.md paths before I/O
    if not index:
        raise ValueError("nonempty prior scope required")
    mappings = _mapping(source["local_repositories"], prior)
    receipts, missing = [], []
    for identity, base in sorted(index.items()):
        key = {k: base[k] for k in ("project_id", "source_scope", "repository", "path")}
        mapped = mappings.get(base["repository"].lower())
        if mapped is None:
            missing.append(dict(key, reason="unknown_local_repository_not_supplied"))
            continue
        repo, revision = mapped
        try:
            oid, raw = reader(repo, revision, base["path"])
            blob, sha = git_blob_sha256(raw)
            if oid != blob:
                raise ValueError("tree/blob fingerprint mismatch")
            text = raw.decode("utf-8", "strict")
        except (OSError, subprocess.SubprocessError, UnicodeError, ValueError, TypeError):
            missing.append(dict(key, reason="unknown_exact_local_board_unreadable"))
            continue
        receipts.append(dict(key, current_commit=revision, observed_utc=clock(),
                             blob_oid=blob, sha256=sha, bytes=len(raw), board_text=text))
    review = observe_supplied_board_receipts(prior, receipts)
    return dict(schema="company.mc.local-board-read-review/1",
                scope="explicit_local_git_objects_only", remote_current_verified=False,
                complete_company_coverage=False, actual_acceptance_verified=False,
                execution_authorized=False, historic_base_modified=False,
                missing=missing, receipt_review=review)


def _unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate JSON field")
        out[k] = v
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        source = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
        result = observe_local_boards(source)
    except (OSError, UnicodeError, ValueError):
        print("Invalid input; no receipt report emitted.", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
