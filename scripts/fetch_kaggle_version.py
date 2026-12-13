"""Download one version of a public Kaggle dataset and report whether it still carries FBref advanced stats.

FBref removed its Opta-based advanced stats on 20 January 2026. Versions of
hubertsidorowicz/football-players-stats-2025-2026 created before that date still contain xG, progressive passes,
key passes, tackles, clearances etc. for the first half of 2025/26.

Usage: python scripts/fetch_kaggle_version.py 24 [--ref hubertsidorowicz/football-players-stats-2025-2026]
Saves to data/raw/kaggle/<slug>/v<N>/dataset.zip (kept only if the download is a valid zip).
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADVANCED = ("xG", "PrgP", "KP", "Tkl", "Clr", "Cmp%", "Recov", "Won%")


def inspect(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    name = next(n for n in z.namelist() if n.startswith("players_data-") and n.endswith(".csv"))
    with z.open(name) as f:
        rows = list(csv.reader(io.TextIOWrapper(f, encoding="utf-8", errors="replace")))
    head, body = rows[0], rows[1:]
    idx = {h: i for i, h in enumerate(head)}
    filled = {c: sum(1 for r in body if c in idx and idx[c] < len(r) and r[idx[c]].strip() not in ("", "0")) for c in ADVANCED}
    minutes = sum(float(r[idx["Min"]].replace(",", "") or 0) for r in body if r[idx["Min"]].strip())
    return {"file": name, "rows": len(body), "columns": len(head), "total_minutes": int(minutes), "advanced_filled": filled}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("version", type=int)
    parser.add_argument("--ref", default="hubertsidorowicz/football-players-stats-2025-2026")
    args = parser.parse_args()
    url = f"https://www.kaggle.com/api/v1/datasets/download/{args.ref}?datasetVersionNumber={args.version}"
    request = urllib.request.Request(url, headers={"User-Agent": "research-data-pipeline"})
    with urllib.request.urlopen(request, timeout=120) as response:
        blob = response.read()
    report = {"ref": args.ref, "version": args.version, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
    try:
        report.update(inspect(blob))
    except (zipfile.BadZipFile, StopIteration, KeyError) as error:
        report["error"] = f"geçersiz içerik: {error}"
        print(json.dumps(report, ensure_ascii=False))
        return
    target = ROOT / "data/raw/kaggle" / args.ref.split("/")[1] / f"v{args.version}"
    target.mkdir(parents=True, exist_ok=True)
    (target / "dataset.zip").write_bytes(blob)
    (target / "download.json").write_text(json.dumps({**report, "url": url}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
