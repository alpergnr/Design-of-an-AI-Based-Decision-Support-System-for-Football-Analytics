"""Write the initial multi-season input contract from already audited ZIP hashes.

This is an explicit local pinning step, not an automatic data refresh.
"""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    historical = next(item for item in json.loads((ROOT / "reports/dataset_alternatives_metadata.json").read_text(encoding="utf-8"))
                      if "akshankrithick" in item["url"])
    latest = next(item for item in json.loads((ROOT / "reports/kaggle_source_review.json").read_text(encoding="utf-8"))["datasets"]
                  if item["season"] == "2024-2025")
    latest_file = next(item for item in latest["files"] if "light" not in item["file"])
    config = {
        "schema_version": "player-seasons-v1", "minimum_minutes": 600,
        "identity_policy": "provisional_exact_nfc_casefold_name_and_birth_year_no_fuzzy_linking",
        "sources": [
            {"id": f"fbref_historical_v{historical['currentVersionNumber']}", "mapping": "historical", "url": historical["url"],
             "archive": f"data/raw/kaggle/akshankrithick_fbref-2017-2024-for-europes-top-5-leagues/v{historical['currentVersionNumber']}/dataset.zip",
             "archive_sha256": historical["archive_sha256"],
             "files": [{"name": item["file"], "season_start": int(item["file"][8:12]), "expected_rows": item["rows"], "sha256": item["sha256"]}
                       for item in historical["csv_audit"]]},
            {"id": f"fbref_2024_2025_v{latest['version']}", "mapping": "latest", "url": latest["url"],
             "archive": f"data/raw/kaggle/football-players-stats-2024-2025/v{latest['version']}/dataset.zip",
             "archive_sha256": latest["archive_sha256"],
             "files": [{"name": latest_file["file"], "season_start": 2024, "expected_rows": latest_file["rows"], "sha256": latest_file["sha256"]}]},
        ],
        "mapping_file": "config/feature_mappings.json",
        "mapping_sha256": hashlib.sha256((ROOT / "config/feature_mappings.json").read_bytes()).hexdigest(),
    }
    destination = ROOT / "config/player_seasons.json"
    if destination.exists():
        raise SystemExit("Input contract already exists; review intentional source changes before repinning.")
    destination.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Pinned 8 season CSVs: config/player_seasons.json")
