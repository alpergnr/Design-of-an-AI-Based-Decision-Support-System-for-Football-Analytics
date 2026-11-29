"""Keep the current, reduced-schema season separate from frozen thesis tables."""
from collections import Counter
import csv
import io
import json
from pathlib import Path
import zipfile

from .player_seasons import aggregate_profiles, normalize_record
from .valuations import digest, write_json


def build_current_data(root):
    review = json.loads((root / "reports/current_sources_review.json").read_text(encoding="utf-8"))["current_statistics"]
    path = root / review["archive"]
    if digest(path) != review["archive_sha256"]:
        raise ValueError("Current source archive changed")
    mapping = json.loads((root / "config/feature_mappings.json").read_text(encoding="utf-8"))["latest"]
    filename = "players_data-2026_2027.csv"
    with zipfile.ZipFile(path) as archive:
        reader = csv.DictReader(io.StringIO(archive.read(filename).decode("utf-8-sig")))
        columns = reader.fieldnames
        source = {"id": "kaggle_2026_2027_v8"}
        records = [normalize_record(row, mapping, source, filename, line, 2026, 600) for line, row in enumerate(reader, 2)]
    profiles = aggregate_profiles(records, 600)
    if sum(row["minutes"] for row in records) != sum(row["minutes"] for row in profiles):
        raise ValueError("Current minutes not conserved")
    report = {"schema_version": "current-season-v1", "season": "2026/2027", "source_rows": len(records),
              "league_profiles": len(profiles), "provisional_players": len({row["player_id"] for row in profiles}),
              "minutes": sum(row["minutes"] for row in records), "flags": dict(Counter(flag for row in records for flag in row["quality_flags"])),
              "source_archive": review["archive"], "source_archive_sha256": digest(path), "source_version": review["currentVersionNumber"],
              "source_updated": review["lastUpdated"], "code_sha256": digest(Path(__file__)),
              "unavailable_fields": [field for field in ("expected_goals", "non_penalty_xg", "progressive_passes", "progressive_carries", "key_passes", "passes_attempted", "pass_completion_pct", "tackles", "clearances") if all(row[field] is None for row in profiles)],
              "source_columns": columns}
    payload = {"report": report, "profiles": profiles}
    write_json(root / "data/processed/current_player_seasons.json", payload)
    write_json(root / "reports/current_player_seasons_quality.json", report)
    return payload
