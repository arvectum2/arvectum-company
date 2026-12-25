"""Synthetic exact board receipts; no real board text or remote access."""
import copy
import json
import unittest

from tools.company_mc_supplied_board_receipts import observe_supplied_board_receipts as observe
from tools.owner_status_watch import git_blob_sha256

PRIMARY = "prior_pinned_native_boards_at_observed_public_remote_main"
SUPPLEMENT = "public_remote_main_observed"
H, J = "a" * 40, "b" * 40
OLD = "- [ ] EX-001 example\n"
NEW = "- [x] EX-001 example\n- [ ] EX-002 example\n"
TIME = "2026-12-25T10:00:00.000Z"


def fingerprint(text):
    data = text.encode("utf-8")
    blob, digest = git_blob_sha256(data)
    return {"blob_oid": blob, "sha256": digest, "bytes": len(data)}


def board(path="specs/one/tasks.md", text=OLD, scope=PRIMARY,
          repo="example", project="fake-1"):
    return {"project_id": project, "source_scope": scope, "repository": repo,
            "path": path, "base_commit": H, **fingerprint(text)}


def receipt(base, text=NEW, commit=J, include_text=True):
    result = {k: base[k] for k in ("project_id", "source_scope", "repository", "path")}
    result.update(current_commit=commit, observed_utc=TIME, **fingerprint(text))
    if include_text:
        result["board_text"] = text
    return result


class SuppliedBoardTests(unittest.TestCase):
    def row(self, base, current):
        return observe([base], [current] if current is not None else [])["source_results"][0]

    def test_changed_text_exact_counts(self):
        b = board()
        result = observe([b], [receipt(b)])
        r = result["source_results"][0]
        self.assertEqual(r["status"], "changed_text_counted")
        self.assertEqual(r["counts"], {"checked_unverified": 1, "open": 1,
            "unknown_duplicate_id": 0, "unknown_marker": 0,
            "unparsed_marker_rows": 0, "marker_occurrences": 2})
        self.assertEqual(result["project_scope_summaries"][0]["counts"], r["counts"])
        for key in ("receipt_authentication_verified", "complete_company_coverage",
                    "actual_acceptance_verified", "execution_authorized", "historic_base_modified"):
            self.assertIs(result[key], False)
        self.assertNotIn(NEW, json.dumps(result))
        self.assertNotIn("board_text", json.dumps(result))

    def test_unchanged_text_and_revision(self):
        b = board()
        for commit in (H, J):
            r = self.row(b, receipt(b, OLD, commit))
            self.assertEqual(r["status"], "unchanged_text_counted")
            self.assertEqual(r["counts"]["open"], 1)

    def test_missing_and_no_text_not_zero(self):
        b = board()
        for cur, expected in [(None, "unknown_missing_receipt"),
                             (receipt(b, OLD, include_text=False), "unchanged_fingerprint_counts_not_recomputed"),
                             (receipt(b, NEW, include_text=False), "unknown_changed_content_without_text")]:
            r = self.row(b, cur)
            self.assertEqual(r["status"], expected)
            self.assertIsNone(r["counts"])

    def test_actual_empty_text_counts_zero_markers(self):
        b = board()
        r = self.row(b, receipt(b, ""))
        self.assertEqual(r["status"], "changed_text_counted")
        self.assertEqual(r["counts"]["marker_occurrences"], 0)

    def test_duplicate_unparsed_and_nonstandard_marks(self):
        b = board()
        text = "- [x] EX-001 a\n- [ ] EX-001 b\n- [!] EX-002 c\n- [ ] no-id\n"
        r = self.row(b, receipt(b, text))
        self.assertEqual(r["counts"], {"checked_unverified": 0, "open": 0,
            "unknown_duplicate_id": 1, "unknown_marker": 1,
            "unparsed_marker_rows": 1, "marker_occurrences": 4})

    def test_tampered_text_and_exact_size(self):
        b = board()
        for mutate in ({"board_text": NEW + " "}, {"bytes": 999},
                       {"sha256": "f" * 64}, {"blob_oid": "e" * 40}):
            r = self.row(b, dict(receipt(b), **mutate))
            self.assertEqual(r["status"], "unknown_receipt_content_mismatch")
            self.assertIsNone(r["counts"])

    def test_same_revision_changed_or_cross_hash_mismatch(self):
        b = board()
        for cur in (receipt(b, NEW, H), dict(receipt(b, OLD), sha256="f" * 64),
                    dict(receipt(b, OLD), bytes=999)):
            self.assertEqual(self.row(b, cur)["status"], "unknown_inconsistent_fingerprint")

    def test_utf8_bytes_not_character_count(self):
        text = "- [ ] EX-009 пример\r\n"
        b = board()
        self.assertEqual(self.row(b, receipt(b, text))["counts"]["open"], 1)
        # A Unicode surrogate is not valid supplied UTF-8.
        self.assertEqual(self.row(b, dict(receipt(b), board_text="\ud800"))["status"],
                         "unknown_invalid_text_encoding")

    def test_scope_and_partial_totals(self):
        a, b = board(), board("specs/two/tasks.md")
        c = board("specs/other/tasks.md", scope=SUPPLEMENT, repo="other")
        result = observe([a, b, c], [receipt(a), receipt(c, OLD, H)])
        groups = {g["source_scope"]: g for g in result["project_scope_summaries"]}
        self.assertIsNone(groups[PRIMARY]["counts"])
        self.assertEqual(groups[PRIMARY]["expected_prior_paths"], 2)
        self.assertEqual(groups[PRIMARY]["counted_paths"], 1)
        self.assertEqual(groups[SUPPLEMENT]["counts"]["open"], 1)
        self.assertEqual(groups[SUPPLEMENT]["expected_prior_paths"], 1)

    def test_scope_duplicate_and_unplanned_rejected(self):
        b = board()
        x = receipt(b)
        for prior, current in (([b, b], [x]), ([b], [x, x]),
                              ([b], [dict(x, path="specs/new/tasks.md")]),
                              ([b, dict(b, source_scope=SUPPLEMENT)], []),
                              ([], [])):
            with self.assertRaises(ValueError):
                observe(prior, current)

    def test_mixed_repository_revisions_rejected(self):
        a, b = board(), board("specs/two/tasks.md")
        with self.assertRaisesRegex(ValueError, "mixed revisions"):
            observe([a, b], [receipt(a), receipt(b, OLD, H)])

    def test_bad_receipt_fields_and_timestamps_rejected(self):
        b = board()
        for change in ({"observed_utc": "2026-02-30T00:00:00Z"},
                       {"observed_utc": "2026-12-25T10:00:00"},
                       {"bytes": True}, {"board_text": None}, {"current_commit": "main"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                observe([b], [dict(receipt(b), **change)])
        with self.assertRaises(ValueError):
            observe([dict(b, path="../tasks.md")], [])

    def test_order_and_no_mutation(self):
        a, b = board(), board("specs/two/tasks.md")
        prior, current = [a, b], [receipt(a), receipt(b)]
        original = copy.deepcopy((prior, current))
        self.assertEqual(observe(prior, current),
                         observe(list(reversed(prior)), list(reversed(current))))
        self.assertEqual((prior, current), original)


if __name__ == "__main__":
    unittest.main()
