# Bounded local watcher report selector

The helper `select_latest_watcher_report(approved_dir)` selects a single
`company-source-watch-YYYYMMDDTHHMMSSffffffZ.json` entry by valid UTC
filename timestamp, from the **one exact absolute owner-approved directory**
passed by the caller. It does not discover directories, search ancestors,
fetch data, schedule anything, write output, or read credentials.

POSIX no-follow directory descriptors are used for every path component.
The selected directory/file must be owned by the effective user and have
no group/other mode bits; a selected file must be regular, nonempty and
singly linked. A malformed matching name or unsafe latest file fails;
there is no fallback to an older report. Limits: 1000 directory entries,
1 MiB report content. Stable inode, metadata, byte length and directory
observations are checked around reading. This does not prove filesystem
immutability, extended ACLs, content authenticity, freshness after return,
or independent authorization.

The frozen receipt contains basename, filename timestamp, exact SHA-256,
byte count and private raw bytes; the raw bytes are excluded from repr.
No CLI, no raw content printing. A separately authorized caller must pass
the selected bytes to the existing summary adapter. The filename timestamp
is not proof that the watcher actually ran. No WSF admission or authority
claim is made. Tests use a bounded synthetic filesystem model and, on a writable test runner, synthetic temporary directories only.

`python3 -m unittest discover -s tests -p test_company_mc_watcher_report_select.py -v`
