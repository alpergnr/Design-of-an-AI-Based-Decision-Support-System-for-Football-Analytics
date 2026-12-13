"""Attach 2025/26 first-half advanced statistics to the web season file (idempotent).

FBref removed its Opta-based fields on 20 January 2026, so the final 2025/26 source has no xG, progressive
actions, key passes, tackles or clearances. The last archived version that still has them (Kaggle v25) covers
roughly the first half of the season. Each 2025/26 profile gets a separate `first_half_advanced` object with its own
minutes; the season totals are not overwritten, so the two sources are never mixed.
Run after scripts/export_web_data.py. Updates the season file's size/hash in the manifest.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.competencies import HALF_ZIP, HALF_MIN_MINUTES, read_source  # noqa: E402

SEASON = "2025/2026"
FIELDS = {"Min": "minutes", "xG": "xg", "npxG": "npxg", "xAG": "xag", "Sh": "shots", "KP": "key_passes", "PrgP": "progressive_passes",
          "PrgC": "progressive_carries", "PrgR": "progressive_receptions", "PPA": "passes_penalty_area", "SCA": "shot_creating_actions",
          "GCA": "goal_creating_actions", "Cmp": "passes_completed", "Att": "passes_attempted", "Tkl": "tackles", "TklW": "tackles_won",
          "Int": "interceptions", "Clr": "clearances", "Blocks_stats_defense": "blocks", "Recov": "recoveries", "Won": "aerials_won",
          "Lost_stats_misc": "aerials_lost", "Succ": "takeons_won", "Att_stats_possession": "takeons_attempted", "Touches": "touches"}
SOURCE = {"label": "FBref (Kaggle sürüm 25) · 2025/26 ilk yarı, 20 Ocak 2026 öncesi son kayıt", "path": HALF_ZIP}


def main():
    data_dir = ROOT / "apps/web/saha-analitik/dist/data"
    manifest_path = data_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = next(s for s in manifest["seasons"] if s["season"] == SEASON)
    path = data_dir.parent / entry["path"]
    players = json.loads(path.read_text(encoding="utf-8"))
    half = read_source(ROOT, HALF_ZIP, FIELDS)
    attached = 0
    for player in players:
        record = half.get((player["player_id"], player["league"]))
        player.pop("first_half_advanced", None)
        if not record or record.get("minutes", 0) < HALF_MIN_MINUTES:
            continue
        values = {k: (int(v) if float(v).is_integer() else round(v, 2)) for k, v in record.items() if not k.startswith("_")}
        if values.get("passes_attempted"):
            values["pass_completion_pct"] = round(100 * values["passes_completed"] / values["passes_attempted"], 1)
        aerials = values.get("aerials_won", 0) + values.get("aerials_lost", 0)
        if aerials:
            values["aerials_won_pct"] = round(100 * values["aerials_won"] / aerials, 1)
        player["first_half_advanced"] = values
        attached += 1
    body = json.dumps(players, ensure_ascii=False, separators=(",", ":"))
    path.write_text(body, encoding="utf-8")
    raw = path.read_bytes()
    entry["bytes"] = len(raw)
    entry["sha256"] = hashlib.sha256(raw).hexdigest()
    manifest["first_half_advanced"] = {**SOURCE, "season": SEASON, "minimum_minutes": HALF_MIN_MINUTES, "profiles": attached}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{attached} / {len(players)} profil -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
