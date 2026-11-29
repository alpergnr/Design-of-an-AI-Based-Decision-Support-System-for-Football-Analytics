"""Build the local multi-season data foundation from pinned, cached ZIPs."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from football_dss.player_seasons import build


if __name__ == "__main__":
    audit = build(ROOT, ROOT / "config/player_seasons.json")
    print(f"Source club-season records: {audit['source_records']}")
    print(f"League-season profiles: {audit['league_season_profiles']}")
    print(f"Records requiring review: {len(audit['issues'])}")
    print("Report: reports/02_player_seasons_quality.md")
