"""Synthetic explicit local object receipts, no network or actual board text."""
import copy
import json
import os
import subprocess
import unittest
from unittest.mock import patch

from tools import company_mc_local_board_read as local
from tools.owner_status_watch import git_blob_sha256
from tools.native_spec_inventory import read_git

H,J="a"*40,"b"*40
P="prior_pinned_native_boards_at_observed_public_remote_main"
S="public_remote_main_observed"
OLD=b"- [ ] EX-001 example\n"
NEW="- [x] EX-001 пример\r\n- [ ] EX-002 example\r\n".encode()
TIME="2026-01-01T10:00:00.000Z"


def row(path="specs/one/tasks.md",repo="example",scope=P,project="fake"):
    oid,sha=git_blob_sha256(OLD)
    return dict(project_id=project,source_scope=scope,repository=repo,path=path,
                base_commit=H,blob_oid=oid,sha256=sha,bytes=len(OLD))


def fixture():
    return dict(schema="company.mc.local-board-read-input/1",prior_boards=[row()],
                local_repositories={"example":{"local_path":"/example/checkout","commit":J}})


def observed(source,reader):
    return local.observe_local_boards(source,reader=reader,clock=lambda:TIME)


class LocalBoardTests(unittest.TestCase):
    def test_exact_bytes_and_adapter_counts(self):
        src=fixture();before=copy.deepcopy(src);seen=[]
        def reader(path,revision,board):
            seen.append((path,revision,board))
            return git_blob_sha256(NEW)[0],NEW
        r=observed(src,reader);v=r["receipt_review"]["source_results"][0]
        self.assertEqual(seen,[("/example/checkout",J,"specs/one/tasks.md")])
        self.assertEqual(v["supplied_current_fingerprint"],dict(blob_oid=git_blob_sha256(NEW)[0],
                         sha256=git_blob_sha256(NEW)[1],bytes=len(NEW)))
        self.assertEqual(v["supplied_observed_utc"],TIME)
        self.assertEqual(v["counts"]["open"],1)
        self.assertEqual(v["counts"]["checked_unverified"],1)
        self.assertEqual(r["missing"],[])
        self.assertIs(r["remote_current_verified"],False)
        self.assertNotIn("board_text",json.dumps(r))
        self.assertNotIn("/example/checkout",json.dumps(r))
        self.assertEqual(src,before)

    def test_missing_and_read_failures_remain_null(self):
        for kind in ("no_mapping","read_error","wrong_blob","invalid_encoding"):
            src=fixture()
            if kind=="no_mapping":src["local_repositories"]={}
            def reader(*_):
                if kind in ("no_mapping","read_error"):raise OSError()
                if kind=="wrong_blob":return H,NEW
                raw=b"\xff";return git_blob_sha256(raw)[0],raw
            r=observed(src,reader)
            self.assertEqual(len(r["missing"]),1)
            self.assertIsNone(r["receipt_review"]["source_results"][0]["counts"])
            self.assertIsNone(r["receipt_review"]["project_scope_summaries"][0]["counts"])

    def test_prevalidate_scope_and_mapping_before_read(self):
        for mutate in (
            lambda x:x["prior_boards"][0].update(path="../tasks.md"),
            lambda x:x["prior_boards"][0].update(path="specs/a/spec.md"),
            lambda x:x["prior_boards"].append(copy.deepcopy(x["prior_boards"][0])),
            lambda x:x["local_repositories"]["example"].update(commit="main"),
            lambda x:x["local_repositories"]["example"].update(local_path="relative"),
            lambda x:x["local_repositories"].update(unknown={"local_path":"/x","commit":J}),
            lambda x:x["local_repositories"].update(EXAMPLE={"local_path":"/x","commit":J}),
        ):
            x=fixture();mutate(x);seen=[]
            with self.assertRaises(ValueError):observed(x,lambda *a:seen.append(a))
            self.assertEqual(seen,[])
        src=fixture();src["prior_boards"].append(row("specs/two/tasks.md","other",S))
        src["local_repositories"]["other"]={"local_path":"/example/checkout","commit":J}
        with self.assertRaises(ValueError):observed(src,lambda *_:None)

    def test_partial_separate_scopes(self):
        x=fixture();x["prior_boards"].append(row("specs/two/tasks.md"))
        x["prior_boards"].append(row("specs/extra/tasks.md","other",S))
        x["local_repositories"]["other"]={"local_path":"/other/checkout","commit":H}
        def read(repo,commit,path):
            if path=="specs/two/tasks.md":raise OSError()
            text=OLD if repo=="/other/checkout" else NEW
            return git_blob_sha256(text)[0],text
        r=observed(x,read)
        groups={v["source_scope"]:v for v in r["receipt_review"]["project_scope_summaries"]}
        self.assertEqual(groups[P]["counted_paths"],1)
        self.assertIsNone(groups[P]["counts"])
        self.assertEqual(groups[S]["counts"]["open"],1)

    def test_exact_tree_regular_blob_and_read_environment(self):
        oid=git_blob_sha256(NEW)[0];path="specs/one/tasks.md";repo="/example/checkout"
        replies=[repo.encode()+b"\n",b"commit\n",f"100644 blob {oid}\t{path}".encode()+b"\0"]
        with patch.object(local.Path,"is_symlink",return_value=False),patch.object(local.Path,"is_dir",return_value=True),patch.object(local,"_git",side_effect=replies) as git,patch.object(local,"read_git",return_value=NEW) as raw:
            self.assertEqual(local.read_local_board(repo,J,path),(oid,NEW))
            self.assertEqual(git.call_args_list[-1].args,(repo,"ls-tree","-z",J,"--",path))
            self.assertIs(raw.call_args.kwargs["raw"],True)
            env=raw.call_args.kwargs["env"];self.assertEqual(env["GIT_NO_LAZY_FETCH"],"1")
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"],"")
            self.assertEqual(env["GIT_NO_REPLACE_OBJECTS"],"1")
        for mode in ("120000","160000","040000"):
            bad=replies[:2]+[f"{mode} blob {oid}\t{path}".encode()+b"\0"]
            with patch.object(local.Path,"is_symlink",return_value=False),patch.object(local.Path,"is_dir",return_value=True),patch.object(local,"_git",side_effect=bad),patch.object(local,"read_git") as raw:
                with self.assertRaises(ValueError):local.read_local_board(repo,J,path)
                raw.assert_not_called()
        with patch.object(local,"_git") as git:
            with self.assertRaises(ValueError):local.read_local_board(repo,J,"specs/a/spec.md")
            git.assert_not_called()

    def test_raw_read_git_preserves_bytes_and_old_text_default(self):
        with patch("subprocess.check_output",return_value=NEW) as call:
            self.assertEqual(read_git("/example",J,"specs/a/tasks.md",raw=True,env={}),NEW)
            self.assertNotIn("encoding",call.call_args.kwargs)
        with patch("subprocess.check_output",return_value="text") as call:
            self.assertEqual(read_git("/example",J,"specs/a/tasks.md"),"text")
            self.assertEqual(call.call_args.kwargs,dict(encoding="utf-8",errors="strict"))

    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):json.loads('{"a":1,"a":2}',object_pairs_hook=local._unique_pairs)


if __name__=="__main__":
    unittest.main()
