"""Synthetic filesystem fixtures only; no real watcher directory."""
import hashlib
import os
import stat
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools import company_mc_watcher_report_select as m

OLDER = "company-source-watch-20260101T100000000001Z.json"
NEWER = "company-source-watch-20260101T100000000002Z.json"
BODY = b'{"synthetic":true}\n'


def st(mode, *, inode=20, size=len(BODY), uid=1000, links=1, mtime=1, ctime=1):
    return SimpleNamespace(st_mode=mode, st_uid=uid, st_gid=1000, st_dev=1,
                           st_ino=inode, st_nlink=links, st_size=size,
                           st_mtime_ns=mtime, st_ctime_ns=ctime)


class Fixture:
    def __init__(self):
        self.dir = st(stat.S_IFDIR | 0o700, inode=11, size=0, links=2)
        self.file = st(stat.S_IFREG | 0o600)
        self.names = [OLDER, "ignore.txt", NEWER]
        self.reads = [BODY, b""]
        self.opens = []
        self.closes = []
        self.stats = []
        self.directory_stats = [self.dir, self.dir]
        self.file_stats = [self.file, self.file]
        self.entry_stats = [self.file, self.file]
        self.entry_effect = None
        self.open_effect = None

    def open(self, name, flags, *, dir_fd=None):
        self.opens.append((name, flags, dir_fd))
        if self.open_effect is not None:
            self.open_effect(name)
        return len(self.opens)

    def scandir(self, fd):
        self.assert_fd = fd
        it = Mock()
        it.__enter__ = Mock(return_value=iter(SimpleNamespace(name=n) for n in self.names))
        it.__exit__ = Mock(return_value=False)
        return it

    def fstat(self, fd):
        return (self.directory_stats if fd == 3 else self.file_stats).pop(0)

    def stat(self, name, *, dir_fd, follow_symlinks):
        self.stats.append((name, dir_fd, follow_symlinks))
        if self.entry_effect is not None:
            return self.entry_effect()
        return self.entry_stats.pop(0)

    def run(self, path="/approved/reports"):
        with patch.multiple(m.os, open=self.open, close=self.closes.append,
                            scandir=self.scandir, fstat=self.fstat, stat=self.stat,
                            read=lambda fd,n:self.reads.pop(0), geteuid=lambda:1000):
            return m.select_latest_watcher_report(path)


class SelectorTests(unittest.TestCase):
    def test_latest_exact_bytes_hash_and_safe_open(self):
        f = Fixture()
        r = f.run()
        self.assertEqual(r.filename, NEWER)
        self.assertEqual(r.filename_time_utc, "2026-01-01T10:00:00.000002Z")
        self.assertEqual(r.sha256, hashlib.sha256(BODY).hexdigest())
        self.assertEqual(r.raw_bytes, BODY)
        self.assertNotIn("synthetic", repr(r))
        self.assertEqual(r.size_bytes, len(BODY))
        self.assertEqual([v[0] for v in f.opens], ["/", "approved", "reports", NEWER])
        self.assertEqual([v[2] for v in f.opens], [None, 1, 2, 3])
        self.assertTrue(all(flags & os.O_NOFOLLOW for _,flags,_ in f.opens))
        self.assertTrue(all(flags & os.O_DIRECTORY for _,flags,_ in f.opens[:3]))
        self.assertTrue(f.opens[-1][1] & os.O_NONBLOCK)
        self.assertEqual(f.stats, [(NEWER,3,False),(NEWER,3,False)])
        self.assertEqual(f.closes, [1,2,4,3])

    def test_no_matching_or_invalid_date_or_entry_limit(self):
        for names in (["not-a-report.json"],
                      [OLDER, "company-source-watch-20260230T100000000000Z.json"],
                      ["junk"] * (m.MAX_ENTRIES + 1)):
            with self.subTest(count=len(names)):
                f=Fixture();f.names=names
                with self.assertRaises(m.ReportSelectionError):f.run()
                self.assertEqual(len(f.opens),3)

    def test_reject_non_exact_paths_before_open(self):
        for path in ("relative", "/a/../b", "/a//b", "/a/./b", "/a/", "/", "/a\n/b"):
            f=Fixture()
            with self.assertRaises(m.ReportSelectionError):f.run(path)
            self.assertEqual(f.opens,[])

    def test_directory_owner_and_mode(self):
        for directory in (st(stat.S_IFDIR|0o755),st(stat.S_IFDIR|0o700,uid=1001),
                          st(stat.S_IFLNK|0o700),st(stat.S_IFREG|0o600)):
            f=Fixture();f.directory_stats[0]=directory
            with self.assertRaises(m.ReportSelectionError):f.run()
            self.assertEqual(len(f.opens),3)

    def test_latest_unsafe_file_no_downgrade(self):
        for entry in (st(stat.S_IFLNK|0o700),st(stat.S_IFIFO|0o600),st(stat.S_IFDIR|0o700),
                      st(stat.S_IFREG|0o644),st(stat.S_IFREG|0o600,uid=1001),
                      st(stat.S_IFREG|0o600,links=2),st(stat.S_IFREG|0o600,size=0),
                      st(stat.S_IFREG|0o600,size=m.MAX_REPORT_BYTES+1)):
            f=Fixture();f.entry_stats[0]=entry
            with self.assertRaises(m.ReportSelectionError):f.run()
            self.assertEqual(len(f.opens),3)
            self.assertEqual(f.stats,[(NEWER,3,False)])

    def test_races_before_during_and_directory(self):
        for target in ("before","during","entry","directory","short"):
            f=Fixture()
            changed=st(stat.S_IFREG|0o600,ctime=2)
            if target=="before":f.file_stats[0]=changed
            elif target=="during":f.file_stats[1]=changed
            elif target=="entry":f.entry_stats[1]=changed
            elif target=="directory":f.directory_stats[1]=st(stat.S_IFDIR|0o700,inode=11,size=0,links=2,mtime=2)
            else:f.reads=[BODY[:-1],b""]
            with self.assertRaises(m.ReportSelectionError):f.run()
            self.assertIn(3,f.closes)

    def test_open_failure_is_generic_and_closes_ancestor(self):
        f=Fixture()
        def fail(name):
            if name=="reports":raise OSError("sensitive-path-should-not-leak")
        f.open_effect=fail
        with self.assertRaisesRegex(m.ReportSelectionError,"unable to select") as err:
            f.run()
        self.assertNotIn("sensitive-path",str(err.exception))
        self.assertEqual(f.closes,[1,2])

class PosixFilesystemTests(unittest.TestCase):
    """Real but wholly synthetic temporary files in a writable test runner."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.reports = self.root / "reports"
        self.reports.mkdir(mode=0o700)
        self.reports.chmod(0o700)

    def put(self, name, body=BODY):
        target = self.reports / name
        target.write_bytes(body)
        target.chmod(0o600)
        return target

    def test_real_temp_exact_selection(self):
        self.put(OLDER,b"older")
        self.put(NEWER)
        self.assertEqual(m.select_latest_watcher_report(self.reports).raw_bytes,BODY)

    def test_real_temp_symlinks_and_hardlink(self):
        source = self.put(OLDER)
        link = self.reports / NEWER
        link.symlink_to(source)
        with self.assertRaises(m.ReportSelectionError):
            m.select_latest_watcher_report(self.reports)
        link.unlink()
        os.link(source,link)
        with self.assertRaises(m.ReportSelectionError):
            m.select_latest_watcher_report(self.reports)
        alias = self.root / "alias"
        alias.symlink_to(self.reports,target_is_directory=True)
        with self.assertRaises(m.ReportSelectionError):
            m.select_latest_watcher_report(alias)


if __name__ == "__main__":
    unittest.main()
