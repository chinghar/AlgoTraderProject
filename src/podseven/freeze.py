"""PDF §2.4 freeze: record the exact config, decisions and code before the one out-of-sample run.

`create` writes a JSON record of SHA-256 hashes; `verify` recomputes them and refuses any change.
The team creates the real record (`python -m podseven.freeze`); nothing here runs it automatically.
"""
import hashlib
import json
import subprocess
from datetime import datetime, timezone

import pandas as pd

from . import ROOT, load_params


def frozen_files():
    """Everything that can change a result: config, decisions, the spec and every source module (D41)."""
    fixed = ["config/params.yaml", "DECISIONS.md", "POD_7_Proposal.pdf"]
    return fixed + sorted(str(f.relative_to(ROOT)) for f in (ROOT / "src" / "podseven").glob("*.py"))


def fingerprint():
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in frozen_files()}


def git_state():
    """(HEAD commit, uncommitted changes to frozen files). Both None outside a git checkout."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *frozen_files()], cwd=ROOT,
                               capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None, None
    return head.stdout.strip(), dirty.stdout.strip()


def create(p):
    """Write the freeze record. Refuses to overwrite one, and (real path) refuses uncommitted frozen files."""
    path = ROOT / p["paths"]["freeze"]
    if path.exists():
        raise FileExistsError(f"freeze record already exists: {path}")
    head, dirty = git_state()
    if not p["is_synthetic"] and (head is None or dirty):
        raise RuntimeError(f"commit every frozen file before freezing; uncommitted:\n{dirty}")
    rec = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_head": head,
           "synthetic": p["is_synthetic"], "oos_start": p["pass_fail"]["oos_start"],
           "sample_end": p["pass_fail"]["sample_end"], "files": fingerprint()}
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x") as f:  # "x": never overwrite, even under a race
        json.dump(rec, f, indent=2)
    return rec


def verify(p):
    """The freeze record, if every frozen file still matches it; raises otherwise."""
    path = ROOT / p["paths"]["freeze"]
    if not path.exists():
        raise FileNotFoundError(f"no freeze record at {path}: freeze first")
    rec = json.loads(path.read_text())
    now = fingerprint()
    bad = sorted(f for f in set(rec["files"]) | set(now) if rec["files"].get(f) != now.get(f))
    if bad:
        raise RuntimeError(f"frozen files changed since the freeze: {bad}")
    if rec["synthetic"] != p["is_synthetic"]:
        raise RuntimeError("freeze record and run disagree on synthetic vs real")
    if pd.Timestamp(rec["oos_start"]) != pd.Timestamp(p["pass_fail"]["oos_start"]):
        raise RuntimeError("out-of-sample start differs from the freeze record")
    return rec


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="Create the freeze record (team step; run once, before the OOS run)")
    ap.add_argument("--synthetic", action="store_true", help="freeze the synthetic tree instead of the real one")
    args = ap.parse_args(argv)
    rec = create(load_params(synthetic=args.synthetic))
    print(f"frozen at {rec['git_head']} ({len(rec['files'])} files hashed)")


if __name__ == "__main__":
    main()
