#!/usr/bin/env python3
"""Compose one owner-private offline pilot report from explicit supplied inputs."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from tools.company_mc_local_board_read import _git, _unique_pairs
from tools.company_mc_pilot_report import build_pilot_report, pilot_board_manifest
from tools.company_mc_source_watch_summary import sanitize_source_watch_summary, _utc
from tools.company_mc_watcher_report_select import (
    select_latest_watcher_report, _directory, _private, _read_report)

_CONFIG = "company.mc.pilot-runner-config/1"
_CORE_CONFIG = "company.mc.pilot-local-read-config/1"
_TRACKING_REF = "refs/remotes/origin/main"
_NODE = Path("/opt/homebrew/bin/node")
_MAX_HTML = 32 * 1024 * 1024
_AGE = timedelta(hours=30)
_INPUTS = ("inventory", "base_report", "config")


class PilotError(ValueError):
    """Only fixed diagnostic names are exposed at the CLI boundary."""


def _require(ok, code):
    if not ok:
        raise PilotError(code)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _oid(value, size):
    return type(value) is str and re.fullmatch(rf"[0-9a-f]{{{size}}}", value) is not None


def _json(raw):
    def bad_constant(_):
        raise ValueError("non-finite JSON")
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_unique_pairs,
                      parse_constant=bad_constant)


def _bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _clock():
    return datetime.now(timezone.utc)


def _stamp(value):
    _require(isinstance(value, datetime) and value.utcoffset() == timedelta(0), "invalid_clock")
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _read_input(path):
    path = os.fspath(path)
    parent, name = os.path.split(path)
    _require(parent and name not in ("", ".", "..") and "/" not in name
             and not any(c in name for c in ("\x00", "\r", "\n")), "invalid_input_path")
    fd = _directory(parent)
    try:
        _private(os.fstat(fd), directory=True)
        return _read_report(fd, name)
    finally:
        os.close(fd)


def _resolve_tracking_ref(path):
    """Observe a fixed *local* tracking ref; no remote freshness or fallback."""
    marker = Path(path) / ".git"
    if marker.is_symlink() or not (marker.is_dir() or marker.is_file()):
        return None
    try:
        top = os.fsdecode(_git(path, "rev-parse", "--show-toplevel").rstrip(b"\n"))
        if os.path.realpath(top) != path:
            return None
        oid = _git(path, "rev-parse", "--verify", "--end-of-options",
                   _TRACKING_REF + "^{commit}").decode("ascii").strip()
        return oid if _oid(oid, 40) else None
    except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
        return None


def _core_config(inventory, base, config, digest, *, manifest_builder, resolve, clock):
    _require(type(config) is dict and set(config) == {"schema", "pilot_projects", "local_repositories"}
             and config["schema"] == _CONFIG and type(config["local_repositories"]) is dict,
             "invalid_runner_config")
    core = {"schema": _CORE_CONFIG, "pilot_projects": config["pilot_projects"],
            "local_repositories": {}}
    # Reuse the no-I/O core validation to bind pilot labels and prior board scope.
    manifest = manifest_builder(inventory, base, core, inventory_sha256=digest)
    permitted = {r["repository"].lower() for r in manifest}
    planned, paths = {}, set()
    # Validate *all* mappings before resolving even one local ref.
    for key, row in config["local_repositories"].items():
        _require(type(key) is str and key.lower() in permitted and key.lower() not in planned
                 and type(row) is dict and set(row) == {"local_path", "revision"},
                 "invalid_pilot_repository")
        path, revision = row["local_path"], row["revision"]
        _require(type(path) is str and path.startswith("/") and len(path) > 1
                 and not any(c in path for c in ("\x00", "\r", "\n"))
                 and all(p not in ("", ".", "..") for p in path[1:].split("/"))
                 and not {"git-source-cache", "company-source-watch-service"} & set(path.lower().split("/"))
                 and os.path.realpath(path) == path and path not in paths
                 and (revision == _TRACKING_REF or _oid(revision, 40)),
                 "invalid_pilot_local_mapping")
        planned[key.lower()] = (path, revision)
        paths.add(path)
    revisions = []
    for repo, (path, revision) in sorted(planned.items()):
        tracking = revision == _TRACKING_REF
        oid = resolve(path) if tracking else revision
        if oid is not None:
            _require(_oid(oid, 40), "invalid_local_ref_result")
            core["local_repositories"][repo] = {"local_path": path, "commit": oid}
        revisions.append({"repository": repo,
                          "revision_kind": "local_tracking_ref" if tracking else "supplied_local_commit",
                          "local_commit": oid, "selection_at": _stamp(clock()),
                          "revision_state": ("local_tracking_ref_observed" if oid is not None
                                             else "local_tracking_ref_unknown") if tracking
                                            else "explicit_commit_supplied_not_authenticated",
                          "remote_current_verified": False})
    return core, revisions


def _render(payload):
    # Fixed local Node executable and co-located existing renderer, no shell.
    node = _NODE.resolve(strict=True)
    st = node.stat()
    _require(stat.S_ISREG(st.st_mode) and not st.st_mode & 0o022 and os.access(node, os.X_OK),
             "invalid_node_executable")
    module = Path(__file__).resolve().with_name("company_mc_offline_report.mjs").as_uri()
    code = ('import {readFileSync} from "node:fs";'
            'const {renderOfflineReport}=await import(process.argv[1]);'
            'process.stdout.write(renderOfflineReport(JSON.parse(readFileSync(0,"utf8"))));')
    result = subprocess.run([str(node), "--input-type=module", "-e", code, "--", module],
                            input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=60, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, check=False)
    _require(result.returncode == 0, "offline_renderer_rejected_input")
    return result.stdout


def prepare_run(raws, pins, approved_watch_dir, *,
                select=select_latest_watcher_report, sanitize=sanitize_source_watch_summary,
                manifest_builder=pilot_board_manifest, resolve=_resolve_tracking_ref,
                postprocess=build_pilot_report, render=_render, clock=_clock):
    """Validate and render in memory before any publication directory is created."""
    _require(type(raws) is dict and set(raws) == set(_INPUTS)
             and type(pins) is dict and set(pins) == set(_INPUTS)
             and all(type(raws[k]) is bytes and _oid(pins[k], 64)
                     and _sha(raws[k]) == pins[k] for k in _INPUTS), "input_hash_mismatch")
    try:
        inventory, base, config = (_json(raws[k]) for k in _INPUTS)
    except (ValueError, UnicodeError, RecursionError):
        raise PilotError("invalid_explicit_json") from None
    # Select only the one latest report; do not fall back to an older file.
    try:
        selected = select(approved_watch_dir)
        _require(_sha(selected.raw_bytes) == selected.sha256
                 and len(selected.raw_bytes) == selected.size_bytes, "watch_receipt_mismatch")
        assessed_at = _stamp(clock())
        watch = sanitize(_json(selected.raw_bytes), selected.sha256, assessed_at=assessed_at)
        scan = _utc(watch["scanned_at"])
        _require(scan == _utc(selected.filename_time_utc), "watch_filename_timestamp_mismatch")
        _require(timedelta(0) <= _utc(assessed_at) - scan <= _AGE, "watch_report_stale_or_future")
    except PilotError:
        raise
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        raise PilotError("latest_watch_report_unavailable_or_invalid") from None
    try:
        core, revisions = _core_config(inventory, base, config, pins["inventory"],
                                      manifest_builder=manifest_builder, resolve=resolve, clock=clock)
        report = postprocess(inventory, base, watch, core, inventory_sha256=pins["inventory"])
        payload = _bytes(report)
    except PilotError:
        raise
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        raise PilotError("pilot_postprocess_rejected_input") from None
    try:
        html = render(payload)
    except PilotError:
        raise
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        raise PilotError("offline_renderer_failed") from None
    _require(type(html) is bytes and html.startswith(b"<!doctype html>") and
             len(html) <= _MAX_HTML, "invalid_renderer_output")
    prepared = _stamp(clock())
    _require(_utc(prepared) >= _utc(assessed_at) and _utc(prepared) - scan <= _AGE,
             "watch_report_expired_during_preparation")
    name = "amc-pilot-" + _utc(prepared).strftime("%Y%m%dT%H%M%S%fZ")
    files = {"report-input.json": payload, "report.html": html}
    receipt = {"schema": "company.mc.pilot-run-receipt/1", "status": "complete",
               "run_name": name, "assessed_at": assessed_at, "prepared_at": prepared,
               "watch_report_sha256": selected.sha256, "watch_scanned_at": watch["scanned_at"],
               "input_sha256": dict(pins), "local_revision_observations": revisions,
               "outputs": {k: {"sha256": _sha(v), "bytes": len(v)} for k, v in files.items()},
               "remote_current_verified": False, "actual_acceptance_verified": False,
               "execution_authorized": False}
    files["receipt.json"] = _bytes(receipt)
    return name, files


def _write_exclusive(fd, name, raw):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    out = os.open(name, flags, 0o600, dir_fd=fd)
    with os.fdopen(out, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def publish_run(output_parent, name, files):
    """Reserve an exclusive run directory; publish the complete receipt last."""
    _require(re.fullmatch(r"amc-pilot-\d{8}T\d{12}Z", name) is not None
             and set(files) == {"report-input.json", "report.html", "receipt.json"}
             and all(type(raw) is bytes for raw in files.values()), "invalid_publication")
    receipt = _json(files["receipt.json"])
    expected = {k: {"sha256": _sha(files[k]), "bytes": len(files[k])}
                for k in ("report-input.json", "report.html")}
    _require(type(receipt) is dict and receipt.get("schema") == "company.mc.pilot-run-receipt/1"
             and receipt.get("status") == "complete" and receipt.get("run_name") == name
             and receipt.get("outputs") == expected
             and all(receipt.get(k) is False for k in ("remote_current_verified",
                        "actual_acceptance_verified", "execution_authorized")), "invalid_publication_receipt")
    parent_fd = _directory(output_parent)
    run_fd = None
    created = False
    try:
        _private(os.fstat(parent_fd), directory=True)
        os.mkdir(name, 0o700, dir_fd=parent_fd)  # never replace previous run
        created = True
        run_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                         dir_fd=parent_fd)
        _private(os.fstat(run_fd), directory=True)
        for leaf in ("report-input.json", "report.html"):
            _write_exclusive(run_fd, leaf, files[leaf])
        os.fsync(run_fd)
        _write_exclusive(run_fd, ".receipt.pending", files["receipt.json"])
        # Hard-link publication is atomic and refuses an existing target.
        os.link(".receipt.pending", "receipt.json", src_dir_fd=run_fd, dst_dir_fd=run_fd,
                follow_symlinks=False)
        os.unlink(".receipt.pending", dir_fd=run_fd)
        os.fsync(run_fd)
        os.fsync(parent_fd)
    except (OSError, ValueError):
        if run_fd is not None:
            # Only remove our known files in the exclusively reserved directory.
            # A crash or unexpected entry may leave an incomplete directory.
            for leaf in ("receipt.json", ".receipt.pending", "report.html", "report-input.json"):
                try:
                    os.unlink(leaf, dir_fd=run_fd)
                except OSError:
                    pass
        if created:
            try:
                os.rmdir(name, dir_fd=parent_fd)
            except OSError:
                pass
        raise PilotError("publication_failed") from None
    finally:
        if run_fd is not None:
            os.close(run_fd)
        os.close(parent_fd)
    return {"status": "complete", "run_name": name, "receipt_sha256": _sha(files["receipt.json"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in _INPUTS:
        option = key.replace("_", "-")
        parser.add_argument("--" + option, required=True)
        parser.add_argument("--" + option + "-sha256", required=True)
    parser.add_argument("--watch-reports", required=True)
    parser.add_argument("--output-parent", required=True)
    args = parser.parse_args(argv)
    try:
        raws = {k: _read_input(getattr(args, k)) for k in _INPUTS}
        pins = {k: getattr(args, k + "_sha256") for k in _INPUTS}
        name, files = prepare_run(raws, pins, args.watch_reports)
        result = publish_run(args.output_parent, name, files)
    except PilotError as e:
        print(json.dumps({"status": "failed", "reason": str(e)}), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps({"status": "failed", "reason": "private_input_or_output_unavailable"}), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
