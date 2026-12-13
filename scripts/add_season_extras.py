"""Attach the basic statistics that survived FBref's Opta removal to the 2025/26 and 2026/27 web season files (idempotent).

The season-end sources of these two seasons have no xG, progressive actions, key passes or tackles, but they still carry
shots on target, crosses, fouls, offsides, cards, on-pitch goals and goalkeeping fields. The web export kept only the
shared core columns, so the profile page showed almost nothing beyond goals and shots. Each profile gets a
`season_extras` object read from the same source version as its season totals (minutes are checked to match).
Run after scripts/export_web_data.py. Updates the season file's size/hash in the manifest.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.competencies import FULL_ZIP, read_source  # noqa: E402

SOURCES = {
    "2025/2026": FULL_ZIP,
    "2026/2027": "data/raw/kaggle/football-players-stats-2026-2027/v8/dataset.zip",
}
FIELDS = {"Min": "minutes", "Starts": "starts", "SoT": "shots_on_target", "Crs": "crosses", "TklW": "tackles_won",
          "Fls": "fouls_committed", "Fld": "fouls_drawn", "Off": "offsides", "CrdY": "yellow_cards", "CrdR": "red_cards",
          "OG": "own_goals", "onG": "on_goals_for", "onGA": "on_goals_against", "Compl": "complete_matches",
          "Subs": "sub_appearances", "GA": "gk_goals_against", "SoTA": "gk_shots_on_target_against", "Saves": "gk_saves",
          "CS": "gk_clean_sheets", "W": "gk_wins", "D": "gk_draws", "L": "gk_losses", "PKsv": "gk_penalties_saved"}
GK_ONLY = {k for k in FIELDS.values() if k.startswith("gk_")}


def extras(record, is_keeper):
    values = {k: int(round(v)) for k, v in record.items() if not k.startswith("_") and k != "minutes"}
    if not is_keeper:
        values = {k: v for k, v in values.items() if k not in GK_ONLY}
    values["plus_minus"] = values.get("on_goals_for", 0) - values.get("on_goals_against", 0)
    if is_keeper and values.get("gk_shots_on_target_against"):
        values["gk_save_pct"] = round(100 * values.get("gk_saves", 0) / values["gk_shots_on_target_against"], 1)
    return values


def main():
    data_dir = ROOT / "apps/web/saha-analitik/dist/data"
    manifest_path = data_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = {}
    for season, source in SOURCES.items():
        entry = next(s for s in manifest["seasons"] if s["season"] == season)
        path = data_dir.parent / entry["path"]
        players = json.loads(path.read_text(encoding="utf-8"))
        table = read_source(ROOT, source, FIELDS)
        attached = mismatched = 0
        for player in players:
            player.pop("season_extras", None)
            record = table.get((player["player_id"], player["league"]))
            if not record:
                continue
            if abs(record.get("minutes", 0) - (player.get("minutes") or 0)) > 1:
                mismatched += 1          # different source version or stint split; never mix
                continue
            player["season_extras"] = extras(record, "GK" in (player.get("position_families") or []))
            attached += 1
        raw = json.dumps(players, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        path.write_bytes(raw)
        entry["bytes"] = len(raw)
        entry["sha256"] = hashlib.sha256(raw).hexdigest()
        report[season] = {"source": source, "profiles": attached, "minutes_mismatch_skipped": mismatched}
        print(f"{season}: {attached} / {len(players)} profil (dakika uyuşmazlığı: {mismatched})")
    manifest["season_extras"] = report
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
