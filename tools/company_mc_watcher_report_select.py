"""Select one report from an explicitly approved local directory; no discovery elsewhere."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import os
import re
import stat

_NAME = re.compile(r"company-source-watch-(\d{8}T\d{12}Z)\.json")
MAX_ENTRIES = 1000
MAX_REPORT_BYTES = 1024 * 1024


class ReportSelectionError(ValueError):
    """A safe, generic failure; no local paths or report content in messages."""


@dataclass(frozen=True)
class SelectedReport:
    filename: str
    filename_time_utc: str
    sha256: str
    size_bytes: int
    raw_bytes: bytes = field(repr=False)


def _require(condition, message):
    if not condition:
        raise ReportSelectionError(message)


def _flags(*names):
    _require(all(hasattr(os, name) for name in names),
             "required no-follow filesystem operations unavailable")
    return os.O_RDONLY | sum(getattr(os, name) for name in names)


def _directory(approved_dir):
    # Never normalize away '..', empty components, or symlinks. Open the
    # exact owner-supplied absolute path component-by-component with dir FDs.
    path = os.fspath(approved_dir)
    _require(type(path) is str and path.startswith("/") and len(path) > 1
             and not any(c in path for c in ("\x00", "\r", "\n"))
             and all(part not in ("", ".", "..") for part in path[1:].split("/")),
             "approved directory must be an exact absolute path")
    flags = _flags("O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC")
    fd = os.open("/", flags)
    try:
        for part in path[1:].split("/"):
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def _private(st, *, directory):
    correct_type = stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)
    _require(correct_type and st.st_uid == os.geteuid() and not st.st_mode & 0o077,
             "report path is not an owner-only directory or regular file")
    if not directory:
        _require(st.st_nlink == 1 and 0 < st.st_size <= MAX_REPORT_BYTES,
                 "report is empty, oversized, or multiply linked")


def _seal(st):
    # Exclude atime, which a normal read may update. ctime/mtime, identity,
    # mode, link count and size must remain stable during this observation.
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _latest(fd):
    chosen = None
    with os.scandir(fd) as entries:
        for number, entry in enumerate(entries, 1):
            _require(number <= MAX_ENTRIES, "approved report directory entry limit exceeded")
            match = _NAME.fullmatch(entry.name)
            if not match:
                continue
            try:
                stamp = datetime.strptime(match.group(1), "%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
            except ValueError:
                raise ReportSelectionError("matching report name contains an invalid UTC timestamp") from None
            if chosen is None or stamp > chosen[0]:
                chosen = stamp, entry.name
    _require(chosen is not None, "no matching report in approved directory")
    return chosen


def _read_report(directory_fd, name):
    # Reject a nonregular entry before open; O_NONBLOCK and O_NOFOLLOW also
    # prevent a raced FIFO/symlink replacement from causing a blocking read.
    before = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    _private(before, directory=False)
    flags = _flags("O_NOFOLLOW", "O_NONBLOCK", "O_CLOEXEC")
    fd = os.open(name, flags, dir_fd=directory_fd)
    try:
        opened = os.fstat(fd)
        _private(opened, directory=False)
        _require(_seal(opened) == _seal(before), "report entry changed before read")
        body = bytearray()
        while True:
            chunk = os.read(fd, min(65536, MAX_REPORT_BYTES + 1 - len(body)))
            if not chunk:
                break
            body.extend(chunk)
            _require(len(body) <= MAX_REPORT_BYTES, "report exceeds byte limit")
        current = os.fstat(fd)
        entry = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        _require(_seal(current) == _seal(opened) == _seal(entry)
                 and len(body) == opened.st_size, "report changed during read")
        return bytes(body)
    finally:
        os.close(fd)


def select_latest_watcher_report(approved_dir):
    """Return one exact byte receipt from a caller-approved report directory.

    The caller must establish the fixed directory's authorization independently.
    This is a bounded POSIX owner/mode and stable-read check, not independent
    authentication of a watcher, OS authorization, or proof of current status.
    It never follows symlinks, writes files, or prints raw content.
    """
    try:
        fd = _directory(approved_dir)
        try:
            initial = os.fstat(fd)
            _private(initial, directory=True)
            stamp, name = _latest(fd)
            raw = _read_report(fd, name)
            _require(_seal(initial) == _seal(os.fstat(fd)),
                     "approved report directory changed during selection")
        finally:
            os.close(fd)
    except (OSError, NotImplementedError, TypeError):
        raise ReportSelectionError("unable to select report safely from approved directory") from None
    return SelectedReport(name, stamp.isoformat(timespec="microseconds").replace("+00:00", "Z"),
                          hashlib.sha256(raw).hexdigest(), len(raw), raw)
