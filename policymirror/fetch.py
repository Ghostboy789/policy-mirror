"""Download one lender-year from the HMDA Data Browser API and record its SHA-256 in config/manifest.csv."""
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config/frozen.yaml").read_text())
MANIFEST = ROOT / "config/manifest.csv"
API = "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?years={y}&leis={lei}&actions_taken=1,2,3"


def raw_name(year, lei=CFG["lei"]):
    return f"hmda_{year}_{lei}.csv"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_manifest():
    if not MANIFEST.exists():
        return {}
    with open(MANIFEST) as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def write_manifest(rows):
    with open(MANIFEST, "w", newline="") as f:
        w = csv.DictWriter(f, ["file", "year", "lei", "bytes", "rows", "sha256", "url"])
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: r["file"]))


def fetch(year, raw_dir):
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    out = raw_dir / raw_name(year)
    url = API.format(y=year, lei=CFG["lei"])
    if not out.exists():
        # The API redirects to a static file; its CDN refuses browser-like agents, so send curl's own.
        subprocess.run(["curl", "-sSfL", "--compressed", "-o", str(out), url], check=True)
    with open(out) as f:
        header = f.readline()
        rows = sum(1 for _ in f)
    assert header.startswith("activity_year,lei,"), f"{out} is not a HMDA CSV"
    man = read_manifest()
    rec = {"file": out.name, "year": str(year), "lei": CFG["lei"], "bytes": str(out.stat().st_size),
           "rows": str(rows), "sha256": sha256(out), "url": url}
    old = man.get(out.name)
    assert old is None or old["sha256"] == rec["sha256"], f"{out.name} changed since it was first hashed"
    man[out.name] = rec
    write_manifest(man)
    return out


if __name__ == "__main__":
    fetch(int(sys.argv[1]), sys.argv[2])
