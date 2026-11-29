"""Export read-only, versioned research data for the Saha static web client."""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "apps/web/saha-analitik/dist/data"
sys.path.insert(0, str(ROOT / "src"))
from football_dss.value_display import evidence_first_value

FIELDS = (
    "profile_id", "player_id", "player_name", "birth_year", "age_reported", "season", "league", "clubs",
    "position_families", "reported_primary_position", "minutes", "appearances", "goals", "assists",
    "non_penalty_goals", "expected_goals", "non_penalty_xg", "progressive_passes", "progressive_carries",
    "passes_completed", "passes_attempted", "pass_completion_pct", "key_passes", "tackles", "tackles_won",
    "interceptions", "clearances", "shots", "saves", "goals_against", "clean_sheets", "core_quality_ok",
    "identity_status", "quality_flags",
)
JSON_FIELDS = {"clubs", "position_families", "quality_flags"}


def write(name, value):
    payload = (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
    (OUT / name).write_bytes(payload)
    return {"path": f"data/{name}", "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audit = json.loads((ROOT / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
    database = ROOT / "data/processed/football.sqlite"
    if hashlib.sha256(database.read_bytes()).hexdigest() != audit["output_sha256"]["football.sqlite"]:
        raise ValueError("Processed database differs from the audited source snapshot")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute("SELECT " + ",".join(FIELDS) + " FROM player_seasons ORDER BY season,player_name,league,profile_id")]
    finally:
        connection.close()
    historical_version = audit["config_sha256"][:12] + "-" + audit["pipeline_sha256"][:12]
    current_path = ROOT / "data/processed/current_player_seasons.json"
    values_path = ROOT / "data/processed/player_display_values.json"
    values = json.loads(values_path.read_text(encoding="utf-8")) if values_path.exists() else None
    legacy_model_id = values["model_id"] if values else None
    role_path = ROOT / "data/processed/player_values_v2.json"
    additional_path = ROOT / "data/processed/additional_player_seasons.json"
    role_values = json.loads(role_path.read_text(encoding="utf-8")) if role_path.exists() else None
    additional = json.loads(additional_path.read_text(encoding="utf-8")) if role_values and additional_path.exists() else None
    if role_values and values:
        values = {**values, "model_id": role_values["model_id"], "by_profile": {**values["by_profile"], **role_values["by_profile"]}}
    if additional:
        rows.extend(additional["profiles"])
    current = json.loads(current_path.read_text(encoding="utf-8")) if current_path.exists() and values else None
    if current:
        rows.extend(current["profiles"])
    if values and any(row["profile_id"] not in values["by_profile"] for row in rows):
        raise ValueError("A discovery player lacks a typed display valuation; rebuild the value model")
    subrole_path = ROOT / "data/processed/player_subroles.json"
    subroles = json.loads(subrole_path.read_text(encoding="utf-8"))["by_profile"] if subrole_path.exists() else {}
    seasons = defaultdict(list)
    histories = defaultdict(list)
    for row in rows:
        role = subroles.get(row["profile_id"])
        if role:
            row["subrole"] = role["subrole"]
            row["subrole_basis"] = role["basis"]
            row["subrole_probability"] = round(role["probability"], 3) if role.get("probability") is not None else None
            row["side"] = role.get("side")
            row["contract_expiration_date"] = role.get("contract_expiration_date")
            row["foot"] = role.get("foot")
        for field in JSON_FIELDS:
            if isinstance(row[field], str):
                row[field] = json.loads(row[field])
        row["core_quality_ok"] = bool(row["core_quality_ok"])
        if values:
            row["market_value"] = evidence_first_value(values["by_profile"][row["profile_id"]])
            row["valuation_eur"] = row["market_value"]["value_eur"]
        seasons[row["season"]].append(row)
        histories[row["player_id"]].append({key: row[key] for key in (
            "season", "league", "clubs", "minutes", "appearances", "goals", "assists", "expected_goals",
            "progressive_passes", "core_quality_ok",
        )})
    season_files = []
    for label, players in sorted(seasons.items(), reverse=True):
        file = write("players_" + label.replace("/", "_") + ".json", players)
        season_files.append({"season": label, "profiles": len(players), **file})
    history_file = write("histories.json", histories)
    manifest = {
        "schema_version": "saha-web-v1", "dataset_version": historical_version + ("-" + values["model_id"] + "-evidence-" + hashlib.sha256((ROOT / "src/football_dss/value_display.py").read_bytes()).hexdigest()[:10] if values else ""),
        "historical_dataset_version": historical_version,
        "title": "Saha", "latest_season": max(seasons), "total_profiles": len(rows), "historical_profiles": 20575,
        "source_records": audit["source_records"] + (current["report"]["source_rows"] if current else 0) + (additional["report"]["source_rows"] if additional else 0),
        "leagues": ["Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1"],
        "seasons": season_files, "history": history_file,
        "default_minimum_minutes": 0 if current else audit["minimum_minutes"], "default_sort": "valuation_eur" if values else "expected_goals",
        "quality": {"review_records": len(audit["issues"]), "missing_birth_records": audit["identity"]["missing_birth_records"]},
        "model_status": "historical_style_and_market_value_models", "cost_status": "typed_source_or_model_values" if values else "not_joined", "identity_status": "provisional_name_birth",
        "current_statistics": current["report"] if current else None,
        "market_values": {"model_id": values["model_id"], "legacy_model_id": legacy_model_id, "as_of": values["as_of"], "manifest_path": "data/role_value_manifest.json" if role_values else "data/market_value_manifest.json",
                          "display_policy": "dated_evidence_before_experimental_model_v2",
                          "current_profile_kinds": dict(Counter(row["market_value"]["kind"] for row in rows if row["season"] == "2026/2027"))} if values else None,
        "sources": [
            {"title": "FBref 2017–2024", "version": "2", "period": "2017/18–2023/24", "records": 18243,
             "url": "https://www.kaggle.com/datasets/akshankrithick/fbref-2017-2024-for-europes-top-5-leagues"},
            {"title": "Football Players Stats 2024–2025", "version": "43", "period": "2024/25", "records": 2854,
             "url": "https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025"},
        ],
    }
    if current:
        manifest["sources"].append({"title": "Football Players Stats 2026–2027", "version": str(current["report"]["source_version"]), "period": "2026/27 · 20 Ekim 2026", "records": current["report"]["source_rows"], "url": "https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2026-2027"})
    if additional:
        report = additional["report"]
        manifest["sources"].append({"title": "Football Players Stats 2025–2026", "version": str(report["version"]), "period": "2025/26 · 1 Haziran 2026 kaynağı", "records": report["source_rows"], "url": report["source_url"]})
    if subroles:
        manifest["subroles"] = {"schema_version": "subroles-v1", "report_path": "data/research_summary.json",
                                "labels_are_undated_snapshot": True}
    diagnostic_path = ROOT / "reports/value_model_diagnostic.json"
    if values and diagnostic_path.exists():
        diagnostic = json.loads(diagnostic_path.read_text(encoding="utf-8"))
        if diagnostic["model_id"] == values["model_id"]:
            write("value_model_diagnostic.json", diagnostic)
            manifest["market_values"]["diagnostic_path"] = "data/value_model_diagnostic.json"
    write("manifest.json", manifest)
    print(f"Exported {len(rows)} real profiles across {len(seasons)} seasons")
    print(f"History keys: {len(histories)}; manifest: apps/web/saha-analitik/dist/data/manifest.json")


if __name__ == "__main__":
    main()
