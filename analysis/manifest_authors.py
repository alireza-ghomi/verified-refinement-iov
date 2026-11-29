"""Hash every file of the authors' code. Read-only with respect to paper_code.

usage: manifest_authors.py write <out.json> | check <out.json>
"""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "paper_code"


def build():
    out = {}
    for d, _, files in os.walk(ROOT):
        for f in files:
            p = Path(d) / f
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            out[p.relative_to(ROOT).as_posix()] = h.hexdigest()
    return out


mode, path = sys.argv[1], sys.argv[2]
cur = build()
if mode == "write":
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, indent=0, ensure_ascii=False, sort_keys=True)
    print("files hashed:", len(cur))
else:
    with open(path, encoding="utf-8") as fh:
        old = json.load(fh)
    changed = [k for k in old if k in cur and old[k] != cur[k]]
    missing = [k for k in old if k not in cur]
    added = [k for k in cur if k not in old]
    print(f"files: {len(cur)} changed: {len(changed)} missing: {len(missing)} added: {len(added)}")
    for k in changed + missing + added:
        print("  ", k)
    sys.exit(1 if changed or missing or added else 0)
