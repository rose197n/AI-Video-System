"""Read-only verification of the production library against the Step 2.1 baseline."""

import hashlib
import json
from pathlib import Path
import sqlite3

PROJECT = Path(__file__).resolve().parents[1]


def main():
    baseline = json.loads((PROJECT / "docs/step21-production-baseline.json").read_text(encoding="utf-8"))
    library = PROJECT / "library"
    actual = {"files": {p.relative_to(library).as_posix(): {
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    "size": p.stat().st_size, "mtime_ns": p.stat().st_mtime_ns}
                for p in library.rglob("*") if p.is_file()},
              "directories": sorted(p.relative_to(library).as_posix() for p in library.rglob("*") if p.is_dir())}
    # Never open production through Library: immutable read-only SQLite creates no sidecars.
    with sqlite3.connect((library / "memory.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        actual["record_count"] = db.execute("SELECT count(*) FROM records").fetchone()[0]
    binary_count = sum(p.is_file() for p in (library / "blobs/sha256").rglob("*"))
    ok = actual == baseline and actual["record_count"] == 0 and binary_count == 0
    print(json.dumps({"decision": "PASS" if ok else "FAIL", "unchanged": actual == baseline,
                      "record_count": actual["record_count"], "managed_binary_count": binary_count,
                      "files": actual["files"],
                      "checks": "SHA-256, sizes, last-write times, directory inventory, read-only row count"}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
