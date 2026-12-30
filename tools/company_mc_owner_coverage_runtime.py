"""Current AMC read registration, distinct from immutable Positive19 provenance.

Only the native admitted launcher constructs ApprovedRegistration after exact
independent deployment and owner authority, original schema/TA/ARC admission,
and fresh startup DB readback. No database, file-write, or restart operation.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import plistlib
import re
import stat
import subprocess

LABEL = "com.arvectum.company.amc-owner-portal"
HEX = re.compile(r"[0-9a-f]{64}")

class RegistrationRejected(PermissionError):
    pass

def need(ok):
    if not ok:
        raise RegistrationRejected("current AMC read registration not admitted")

def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def exact_private(path, digest, uid):
    need(isinstance(path, Path) and path.is_absolute() and path.resolve(strict=True) == path
         and HEX.fullmatch(digest))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_uid == uid and before.st_nlink == 1
         and stat.S_IMODE(before.st_mode) == 0o600 and 0 < before.st_size <= 2 * 1024 * 1024)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        need(identity(os.fstat(f.fileno())) == identity(before))
        body = f.read(before.st_size + 1)
        need(len(body) == before.st_size and identity(os.fstat(f.fileno())) == identity(before))
    need(identity(path.lstat()) == identity(before) and hashlib.sha256(body).hexdigest() == digest)
    return body

@dataclass(frozen=True, slots=True)
class ApprovedRegistration:
    """Output of already verified native gate; expected plist digest comes
    from exact package derivation, NEVER arbitrary installed plist hashing.
    Every execution artifact of the read extension must be included.
    """
    uid: int
    plist_path: Path
    expected_plist_sha256: str
    argv: tuple[str, ...]
    working_directory: Path
    manifest_sha256: str
    independent_sha256: str
    authorization_sha256: str
    base_admission_sha256: str
    historical_final_sha256: str
    historical_positive19_sha256: str
    artifacts: tuple[tuple[Path, str], ...]

    def __post_init__(self):
        need(type(self.uid) is int and self.uid > 0 and self.plist_path.is_absolute()
             and self.working_directory.is_absolute() and self.plist_path.name == LABEL + ".plist")
        pins = (self.expected_plist_sha256, self.manifest_sha256, self.independent_sha256,
                self.authorization_sha256, self.base_admission_sha256,
                self.historical_final_sha256, self.historical_positive19_sha256)
        need(all(type(x) is str and HEX.fullmatch(x) for x in pins))
        need(type(self.argv) is tuple and len(self.argv) >= 8 and all(type(x) is str and x for x in self.argv)
             and self.argv[-4:] == ("--serve-active", self.manifest_sha256,
                                      self.authorization_sha256, self.independent_sha256))
        need(type(self.artifacts) is tuple and len(self.artifacts) >= 3
             and all(type(x) is tuple and len(x) == 2 and isinstance(x[0], Path)
                     and x[0].is_absolute() and type(x[1]) is str and HEX.fullmatch(x[1]) for x in self.artifacts))
        need(len({x[0] for x in self.artifacts}) == len(self.artifacts))
        need(set(pins[1:]) <= {x[1] for x in self.artifacts})

def parse_registration(text, expected):
    """Top-level launchctl registration, never nested state."""
    lines = text.splitlines()
    need(lines and lines[0] == f"gui/{expected.uid}/{LABEL} = {{" and lines[-1] == "}")
    top = [line[1:] for line in lines[1:-1] if line.startswith("\t") and not line.startswith("\t\t")]
    fields = {}
    for key in ("path", "type", "state", "program", "working directory", "pid", "active count"):
        hits = [x.split(" = ", 1)[1] for x in top if x.startswith(key + " = ")]
        need(len(hits) == 1)
        fields[key] = hits[0]
    need(fields["path"] == str(expected.plist_path) and fields["type"] == "LaunchAgent"
         and fields["state"] == "running" and fields["program"] == expected.argv[0]
         and fields["working directory"] == str(expected.working_directory)
         and fields["active count"] == "1" and re.fullmatch(r"[1-9][0-9]*", fields["pid"]))
    marker = "\targuments = {"
    need(lines.count(marker) == 1)
    start = lines.index(marker)
    try:
        end = lines.index("\t}", start + 1)
    except ValueError:
        need(False)
    av = lines[start+1:end]
    need(all(x.startswith("\t\t") and not x.startswith("\t\t\t") for x in av))
    need(tuple(x[2:] for x in av) == expected.argv)
    pid = int(fields["pid"])
    need(pid > 1)
    return pid

def _launchctl(uid):
    return subprocess.run(["/bin/launchctl", "print", f"gui/{uid}/{LABEL}"], check=True,
                          capture_output=True, text=True, timeout=5).stdout

def _process(pid):
    # Exact OS process-local start identity; no civil timestamp conversion.
    raw = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "lstart=", "-o", "uid=", "-o", "stat="],
                         check=True, capture_output=True, text=True, timeout=5).stdout.strip()
    parts = raw.rsplit(None, 2)
    need(len(parts) == 3 and parts[1].isdigit() and parts[2] and not parts[2].startswith("Z"))
    os.kill(pid, 0)  # existence probe only; no signal delivered
    return (" ".join(parts[0].split()), int(parts[1]))

def _observe(expected, *, read, launchctl, process, own_pid, own_uid):
    need(own_uid == expected.uid and type(own_pid) is int and own_pid > 1)
    plist = plistlib.loads(read(expected.plist_path, expected.expected_plist_sha256, expected.uid))
    need(plist.get("Label") == LABEL and tuple(plist.get("ProgramArguments", ())) == expected.argv
         and plist.get("WorkingDirectory") == str(expected.working_directory))
    for path, pin in expected.artifacts:
        read(path, pin, expected.uid)
    pid = parse_registration(launchctl(expected.uid), expected)
    need(pid == own_pid)
    started, uid = process(pid)
    need(type(started) is str and bool(started) and uid == expected.uid)
    need(parse_registration(launchctl(expected.uid), expected) == pid and process(pid) == (started, uid))
    read(expected.plist_path, expected.expected_plist_sha256, expected.uid)
    return pid, started

@dataclass(frozen=True, slots=True)
class CurrentRegistration:
    approved: ApprovedRegistration
    pid: int
    started: str
    observed_at: datetime

    def verify(self):
        """Validate still-running exact process; never renew a stale PID."""
        result = _native_observation(self.approved)
        need(result == (self.pid, self.started))
        return True

    def verify_for_positive19(self, *, base_admission_sha256, historical_final_sha256,
                              historical_positive19_sha256, full=True):
        need(type(full) is bool)
        need((base_admission_sha256, historical_final_sha256, historical_positive19_sha256) ==
             (self.approved.base_admission_sha256, self.approved.historical_final_sha256,
              self.approved.historical_positive19_sha256))
        if full:
            return self.verify()
        # Repeated callbacks inside a request after full scope verification:
        # no extra process can become self; keep all immutable authority pins.
        need(os.getpid() == self.pid and os.geteuid() == self.approved.uid)
        exact_private(self.approved.plist_path,self.approved.expected_plist_sha256,self.approved.uid)
        for path,pin in self.approved.artifacts:exact_private(path,pin,self.approved.uid)
        return True

    def audit(self):
        return {"schema": "amc.current-read-registration/1", "pid": self.pid,
                "started": self.started, "observed_at_utc": self.observed_at.isoformat(),
                "manifest_sha256": self.approved.manifest_sha256,
                "independent_sha256": self.approved.independent_sha256,
                "authorization_sha256": self.approved.authorization_sha256,
                "historical_final_sha256": self.approved.historical_final_sha256,
                "historical_positive19_sha256": self.approved.historical_positive19_sha256,
                "base_admission_sha256": self.approved.base_admission_sha256,
                "plist_sha256": self.approved.expected_plist_sha256}


def _native_observation(approved):
    try:
        return _observe(approved, read=exact_private, launchctl=_launchctl, process=_process,
                        own_pid=os.getpid(), own_uid=os.geteuid())
    except (OSError, ValueError, TypeError, subprocess.SubprocessError, plistlib.InvalidFileException) as e:
        raise RegistrationRejected("current AMC read registration not admitted") from e


def capture_current_registration(approved):
    """New per-process observation after native startup admission/readback.

    Same exact approved deployment can lawfully restart without owner action.
    No disk marker grants authority: new PID authenticated inside the newly
    admitted launchd process itself.
    """
    need(type(approved) is ApprovedRegistration)
    pid, started = _native_observation(approved)
    return CurrentRegistration(approved, pid, started, datetime.now(timezone.utc))
