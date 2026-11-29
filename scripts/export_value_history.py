"""Write a compact per-player market value history for the web value-trend chart.

Reads the already exported season files (apps/web/saha-analitik/dist/data/players_*.json) and writes
dist/data/value_history.json: {player_id: [[season, value_eur, kind], ...]} where kind is "s" for a
dated/archival source record and "m" for a model estimate. One value per player and season: the
league profile with the most minutes. Run after scripts/export_web_data.py.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "apps/web/saha-analitik/dist/data"
SOURCE_KINDS = {"verified_source", "dated_source_reference", "archival_source"}


def build(data_dir=DATA):
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    best = {}
    for season in manifest["seasons"]:
        players = json.loads((data_dir.parent / season["path"]).read_text(encoding="utf-8"))
        for player in players:
            value = player.get("market_value") or {}
            if not player.get("player_id") or not isinstance(value.get("value_eur"), (int, float)):
                continue
            key = (player["player_id"], player["season"])
            if key not in best or (player.get("minutes") or 0) > best[key][0]:
                kind = "s" if value.get("kind") in SOURCE_KINDS else "m"
                best[key] = (player.get("minutes") or 0, [player["season"], int(value["value_eur"]), kind])
    history = {}
    for (player_id, _), (_, row) in sorted(best.items()):
        history.setdefault(player_id, []).append(row)
    return {"schema_version": "value-history-v1", "dataset_version": manifest["dataset_version"], "players": history}


def main():
    output = build()
    target = DATA / "value_history.json"
    target.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(output['players'])} oyuncu, {target.stat().st_size / 1e6:.1f} MB -> {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
