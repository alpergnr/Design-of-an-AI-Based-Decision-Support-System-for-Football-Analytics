"""Independent source-total reconciliation and optional repeat-build check."""

import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rebuild once and require identical output bytes")
    args = parser.parse_args()
    audit_path = ROOT / "reports/player_seasons_quality.json"
    before = json.loads(audit_path.read_text(encoding="utf-8"))
    if args.rebuild:
        subprocess.run([sys.executable, str(ROOT / "scripts/build_player_seasons.py")], check=True, cwd=ROOT)
        after = json.loads(audit_path.read_text(encoding="utf-8"))
        assert before["output_sha256"] == after["output_sha256"], "Rebuild output hashes differ"
        print("Repeat build: identical SQLite and JSON output hashes")
    config = json.loads((ROOT / "config/player_seasons.json").read_text(encoding="utf-8"))
    mappings = json.loads((ROOT / config["mapping_file"]).read_text(encoding="utf-8"))
    totals = defaultdict(float)
    rows = 0
    compared = ("minutes", "goals", "assists", "expected_goals", "passes_completed", "passes_attempted")
    for source in config["sources"]:
        mapping = mappings[source["mapping"]]
        with zipfile.ZipFile(ROOT / source["archive"]) as archive:
            for file_config in source["files"]:
                for raw in csv.DictReader(io.StringIO(archive.read(file_config["name"]).decode("utf-8-sig"))):
                    rows += 1
                    for metric in compared:
                        value = raw[mapping[metric]].strip().replace(",", "")
                        if value:
                            totals[metric] += float(value)
    connection = sqlite3.connect(ROOT / "data/processed/football.sqlite")
    try:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT COUNT(*) FROM player_club_seasons").fetchone()[0] == rows
        for table in ("player_club_seasons", "player_seasons"):
            for metric in compared:
                result = connection.execute(f'SELECT SUM("{metric}") FROM "{table}"').fetchone()[0]
                assert abs(result - totals[metric]) < 1e-6, f"Source total mismatch: {table}.{metric}"
            bad_rates = connection.execute(f"SELECT COUNT(*) FROM {table} WHERE ABS(goals_per90 - 90.0*goals/minutes)>0.000000001").fetchone()[0]
            assert bad_rates == 0, f"Invalid saved per-90 calculations in {table}"
        assert connection.execute("SELECT COUNT(*) FROM player_club_seasons WHERE position_families NOT LIKE '%GK%' AND saves IS NOT NULL").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM player_seasons WHERE core_quality_ok=0 AND eligible_for_outfield_models=1").fetchone()[0] == 0
        for name, expected in json.loads(audit_path.read_text(encoding="utf-8"))["output_sha256"].items():
            assert hashlib.sha256((ROOT / "data/processed" / name).read_bytes()).hexdigest() == expected
    finally:
        connection.close()
    print(f"Reconciled {rows} source rows and 6 totals through both database tables")
    print("Saved rate, keeper applicability, quarantine and output-integrity checks passed")


if __name__ == "__main__":
    main()
