"""Heuristic secret scan of the staged index and HEAD ancestry; never print values."""
from __future__ import annotations
import re
import subprocess
from pathlib import PurePosixPath

PATTERNS = {
    "GitHub token": rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})",
    "API token": rb"(?:sk-(?:proj-)?[A-Za-z0-9_-]{24,}|gsk_[A-Za-z0-9]{30,}|AIza[A-Za-z0-9_-]{35})",
    "AWS access key": rb"(?:AKIA|ASIA)[A-Z0-9]{16}",
    "Private key": rb"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----",
    "Literal credential": rb"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*=\s*[\"'][A-Za-z0-9+/=_-]{24,}[\"']",
}


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.PIPE)


def parse_records(raw):
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, path = item.split(b"\t", 1)
        parts = meta.split()
        yield parts[1].decode() if parts[1] == b"blob" else None, parts, path.decode("utf-8", errors="replace")


def main():
    hits = set()
    checked = set()
    entries = []
    for _, parts, path in parse_records(git("ls-files", "--stage", "-z")):
        if parts[0] != b"160000":  # skip submodule entries
            entries.append((parts[1].decode(), path))
    # Inspect every blob reachable from the release branch history, even if deleted.
    for commit in git("rev-list", "HEAD").decode().splitlines():
        for _, parts, path in parse_records(git("ls-tree", "-r", "-z", commit)):
            if parts[1] == b"blob":
                entries.append((parts[2].decode(), path))
    for oid, path in entries:
        name = PurePosixPath(path).name.lower()
        if ((name == ".env" or name.startswith(".env.")) and name != ".env.example") or name.endswith((".pem", ".p12", ".pfx", ".key")) or name in {"credentials.json", "id_rsa", "id_ed25519"}:
            hits.add((path, "Sensitive filename"))
        if (oid, path) in checked:
            continue
        checked.add((oid, path))
        data = git("cat-file", "blob", oid)
        for label, pattern in PATTERNS.items():
            if re.search(pattern, data):
                hits.add((path, label))
    if hits:
        print("Potential secret findings (paths and categories only):")
        for path, kind in sorted(hits):
            print(f"  {kind}: {path}")
        print("Stop. Review findings; if a real secret was committed, revoke it and remediate history before release.")
        raise SystemExit(1)
    print(f"Secret scan: no common secret signatures found across {len(checked)} staged/historical file versions.")
    print("Heuristic only; manually verify credentials and private data before publishing.")


if __name__ == "__main__":
    main()
