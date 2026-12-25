"""Synthetic composition tests; no live watcher or repository access."""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from tools.company_mc_pilot_runner import prepare_run, publish_run, main, PilotError
from tools.company_mc_pilot_report import build_pilot_report
from tools.company_mc_watcher_report_select import SelectedReport
from test_company_mc_pilot_report import fixture as pilot_fixture, fake_observe
from test_company_mc_source_watch_summary import fixture as watcher_fixture

SCAN = datetime.fromisoformat("2026-12-25T06:15:00.123456+00:00")
NOW = SCAN + timedelta(hours=1)


def compact(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture():
    inventory, base, _, old = pilot_fixture()
    config = {"schema": "company.mc.pilot-runner-config/1",
              "pilot_projects": old["pilot_projects"],
              "local_repositories": {
                  "repo-a": {"local_path": "/synthetic/a", "revision": "refs/remotes/origin/main"},
                  "repo-b": {"local_path": "/synthetic/b", "revision": "refs/remotes/origin/main"},
              }}
    raws = {"inventory": compact(inventory), "base_report": compact(base), "config": compact(config)}
    return raws, {k: digest(v) for k, v in raws.items()}


def selected():
    raw = json.dumps(watcher_fixture(), ensure_ascii=False, indent=2,
                     sort_keys=True).encode("utf-8") + b"\n"
    return SelectedReport("company-source-watch-20261225T061500123456Z.json",
                          SCAN.isoformat(timespec="microseconds").replace("+00:00", "Z"),
                          digest(raw), len(raw), raw)


def postprocess(*args, **kwargs):
    return build_pilot_report(*args, **kwargs, observe=fake_observe)


def build(raws=None, pins=None, **overrides):
    if raws is None:
        raws, pins = fixture()
    parameters = dict(select=lambda _: selected(), clock=lambda: NOW,
                      resolve=lambda path: "a"*40 if path == "/synthetic/a" else None,
                      postprocess=postprocess, render=lambda _: b"<!doctype html>synthetic")
    parameters.update(overrides)
    return prepare_run(raws, pins, "/synthetic/watch", **parameters)


class PilotPreparationTests(unittest.TestCase):
    def test_real_adapter_and_core_unknown_local_scope_are_preserved(self):
        raws, pins = fixture()
        old = json.loads(raws["base_report"])
        seen = []
        def render(payload):
            seen.append(json.loads(payload))
            return b"<!doctype html>synthetic"
        name, files = build(raws, pins, render=render)
        report = json.loads(files["report-input.json"])
        receipt = json.loads(files["receipt.json"])
        self.assertEqual(seen, [report])
        for k in old:
            if k not in ("local_board_review", "source_watch_summary"):
                self.assertEqual(report[k], old[k])
        self.assertEqual(report["source_watch_summary"]["coverage"]["projects"], 22)
        self.assertEqual(report["projection"]["summary"]["projects"], 4)
        self.assertEqual(report["source_watch_summary"]["report_sha256"], selected().sha256)
        groups = report["local_board_review"]["report"]["receipt_review"]["project_scope_summaries"]
        self.assertEqual({x["project_id"] for x in groups}, {"a", "b", "c"})
        self.assertTrue(all(x["counts"] is None for x in groups))  # partial/missing local evidence
        self.assertEqual([x["local_commit"] for x in receipt["local_revision_observations"]],
                         ["a"*40, None])
        self.assertEqual([x["revision_state"] for x in receipt["local_revision_observations"]],
                         ["local_tracking_ref_observed", "local_tracking_ref_unknown"])
        self.assertEqual(receipt["run_name"], name)
        self.assertEqual(receipt["outputs"]["report.html"]["sha256"], digest(files["report.html"]))
        self.assertEqual(receipt["outputs"]["report-input.json"]["sha256"], digest(files["report-input.json"]))
        for marker in (b"Synthetic example", b"/synthetic/a", b"/synthetic/watch", b"repo_heads"):
            self.assertNotIn(marker, b"".join(files.values()))
        self.assertFalse(receipt["remote_current_verified"])
        self.assertFalse(receipt["execution_authorized"])
        self.assertFalse(receipt["actual_acceptance_verified"])

    def test_explicit_local_hash_not_tracking_ref(self):
        raws, pins = fixture()
        cfg = json.loads(raws["config"])
        cfg["local_repositories"] = {"repo-a": {"local_path": "/synthetic/a", "revision": "b"*40}}
        raws["config"] = compact(cfg)
        pins["config"] = digest(raws["config"])
        _, files = build(raws, pins, resolve=lambda _: self.fail("must not resolve"))
        obs = json.loads(files["receipt.json"])["local_revision_observations"][0]
        self.assertEqual(obs["revision_state"], "explicit_commit_supplied_not_authenticated")
        self.assertEqual(obs["local_commit"], "b"*40)

    def test_all_mappings_validated_before_any_ref_resolution(self):
        raws, pins = fixture()
        for path, repo, revision in (("/synthetic/d", "repo-d", "refs/remotes/origin/main"),
                                    ("/synthetic/./b", "repo-c", "refs/remotes/origin/main"),
                                    ("/x/git-source-cache/r", "repo-c", "refs/remotes/origin/main"),
                                    ("/synthetic/a", "repo-c", "refs/remotes/origin/main"),
                                    ("/synthetic/c", "repo-c", "refs/heads/main")):
            cfg = json.loads(raws["config"])
            cfg["local_repositories"][repo] = {"local_path": path, "revision": revision}
            changed = dict(raws, config=compact(cfg))
            changed_pins = dict(pins, config=digest(changed["config"]))
            with self.subTest(path=path, repo=repo), self.assertRaises(PilotError):
                build(changed, changed_pins, resolve=lambda _: self.fail("must not resolve"))

    def test_input_pins_and_duplicate_json_prevent_watch_read(self):
        raws, pins = fixture()
        bad = dict(pins, config="0"*64)
        with self.assertRaisesRegex(PilotError, "input_hash_mismatch"):
            build(raws, bad, select=lambda _: self.fail("must not select"))
        changed = dict(raws, config=b'{"schema":"a","schema":"b"}')
        with self.assertRaisesRegex(PilotError, "invalid_explicit_json"):
            build(changed, dict(pins, config=digest(changed["config"])),
                  select=lambda _: self.fail("must not select"))

    def test_missing_invalid_future_and_stale_latest_stop_before_local_reads(self):
        def fail_select(_):
            raise ValueError("synthetic inaccessible")
        raw = selected()
        mismatched = SelectedReport(raw.filename, NOW.isoformat(), raw.sha256, raw.size_bytes, raw.raw_bytes)
        bad_digest = SelectedReport(raw.filename, raw.filename_time_utc, "0"*64, raw.size_bytes, raw.raw_bytes)
        for settings in ({"select": fail_select}, {"select": lambda _: mismatched},
                         {"select": lambda _: bad_digest},
                         {"clock": lambda: SCAN - timedelta(microseconds=1)},
                         {"clock": lambda: SCAN + timedelta(hours=30, microseconds=1)}):
            with self.subTest(settings=settings), self.assertRaises(PilotError):
                build(resolve=lambda _: self.fail("must not resolve"), **settings)

    def test_exact_age_boundary_and_expiration_during_prepare(self):
        name, files = build(clock=lambda: SCAN + timedelta(hours=30))
        self.assertTrue(name.startswith("amc-pilot-"))
        self.assertEqual(json.loads(files["receipt.json"])["status"], "complete")
        times = iter([NOW, NOW, NOW, SCAN + timedelta(hours=30, microseconds=1)])
        with self.assertRaisesRegex(PilotError, "watch_report_expired_during_preparation"):
            build(clock=lambda: next(times))

    def test_bad_renderer_cannot_prepare_publishable_artifacts(self):
        with self.assertRaisesRegex(PilotError, "invalid_renderer_output"):
            build(render=lambda _: b"not HTML")

    def test_publication_call_order_and_collision_no_mutation(self):
        import tools.company_mc_pilot_runner as runner
        name, files = build()
        calls = []
        with patch.object(runner, "_directory", return_value=20), \
             patch.object(runner, "_private"), patch.object(runner.os, "fstat"), \
             patch.object(runner.os, "mkdir", side_effect=lambda *a, **k:calls.append("reserve")), \
             patch.object(runner.os, "open", return_value=21), \
             patch.object(runner, "_write_exclusive", side_effect=lambda fd,n,raw:calls.append(n)), \
             patch.object(runner.os, "fsync", side_effect=lambda fd:calls.append("sync"+str(fd))), \
             patch.object(runner.os, "link", side_effect=lambda *a, **k:calls.append("publish-receipt")), \
             patch.object(runner.os, "unlink", side_effect=lambda n,**kw:calls.append("unlink:"+n)), \
             patch.object(runner.os, "close"):
            runner.publish_run("/synthetic/output", name, files)
        self.assertEqual(calls, ["reserve","report-input.json","report.html","sync21",
                                 ".receipt.pending","publish-receipt","unlink:.receipt.pending",
                                 "sync21","sync20"])
        with patch.object(runner, "_directory", return_value=20), \
             patch.object(runner, "_private"), patch.object(runner.os, "fstat"), \
             patch.object(runner.os, "mkdir", side_effect=FileExistsError()), \
             patch.object(runner, "_write_exclusive") as write, \
             patch.object(runner.os, "unlink") as unlink, patch.object(runner.os, "rmdir") as rmdir, \
             patch.object(runner.os, "close"):
            with self.assertRaisesRegex(PilotError, "publication_failed"):
                runner.publish_run("/synthetic/output", name, files)
        write.assert_not_called()
        unlink.assert_not_called()
        rmdir.assert_not_called()

    def test_cli_returns_failure_without_publication_or_private_path(self):
        raws, pins = fixture()
        argv = []
        for k in raws:
            flag=k.replace("_","-")
            argv += ["--"+flag, "/synthetic/"+k, "--"+flag+"-sha256", pins[k]]
        argv += ["--watch-reports", "/synthetic/watch", "--output-parent", "/synthetic/out"]
        out, err = io.StringIO(), io.StringIO()
        with patch("tools.company_mc_pilot_runner._read_input", side_effect=list(raws.values())), \
             patch("tools.company_mc_pilot_runner.prepare_run", side_effect=PilotError("watch_report_stale_or_future")), \
             patch("tools.company_mc_pilot_runner.publish_run") as publish, \
             patch("sys.stdout", out), patch("sys.stderr", err):
            self.assertEqual(main(argv), 1)
        publish.assert_not_called()
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(json.loads(err.getvalue()), {"status":"failed","reason":"watch_report_stale_or_future"})


class PublicationFilesystemTests(unittest.TestCase):
    def test_new_run_permissions_receipt_and_no_overwrite(self):
        name, files = build()
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            parent.chmod(0o700)
            result = publish_run(parent, name, files)
            run = parent/name
            self.assertEqual(stat.S_IMODE(run.stat().st_mode), 0o700)
            self.assertEqual(sorted(p.name for p in run.iterdir()), sorted(files))
            for leaf, raw in files.items():
                self.assertEqual(stat.S_IMODE((run/leaf).stat().st_mode), 0o600)
                self.assertEqual((run/leaf).read_bytes(), raw)
            self.assertEqual(result["receipt_sha256"], digest(files["receipt.json"]))
            with self.assertRaisesRegex(PilotError, "publication_failed"):
                publish_run(parent, name, files)
            self.assertEqual((run/"receipt.json").read_bytes(), files["receipt.json"])

    def test_failed_write_no_complete_receipt_and_invalid_receipt_no_run(self):
        from tools.company_mc_pilot_runner import _write_exclusive
        name, files = build()
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            parent.chmod(0o700)
            bad = dict(files, **{"receipt.json": compact({"status":"complete"})})
            with self.assertRaisesRegex(PilotError, "invalid_publication_receipt"):
                publish_run(parent, name, bad)
            self.assertFalse((parent/name).exists())
            def fail(fd, leaf, raw):
                if leaf == "report.html":
                    raise OSError("synthetic")
                return _write_exclusive(fd, leaf, raw)
            with patch("tools.company_mc_pilot_runner._write_exclusive", side_effect=fail):
                with self.assertRaisesRegex(PilotError, "publication_failed"):
                    publish_run(parent, name, files)
            self.assertFalse((parent/name/"receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
