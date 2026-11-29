"""Point-in-time rows for a 90-day role-specific valuation experiment."""
from collections import Counter, defaultdict
from datetime import date, timedelta
import csv
import io
import json
from pathlib import Path
import sqlite3
import zipfile

from .market_audit import MATCHED, table_rows
from .market_values import history_at, value_history
from .player_seasons import TOTAL_FIELDS, aggregate_profiles, normalize_record
from .valuations import cost_at_date, digest, match_identity, name_birth_index, write_json


def player_seasons(profiles):
    groups = defaultdict(list)
    for row in profiles:
        groups[(row["player_id"], row["season"])].append(row)
    output = []
    for (identity, season), group in sorted(groups.items()):
        dominant = max(group, key=lambda row: (row.get("minutes") or 0, row["profile_id"]))
        result = {key: dominant.get(key) for key in ("player_name", "birth_year", "age_reported", "identity_status", "reported_primary_position", "league")}
        result.update(player_id=identity, season=season, available_at=f"{int(season[:4]) + 1}-07-01", profile_ids=[row["profile_id"] for row in group], core_quality_ok=all(row["core_quality_ok"] for row in group))
        for field in ("minutes", "appearances") + TOTAL_FIELDS:
            values = [row.get(field) for row in group]
            result[field] = sum(values) if all(value is not None for value in values) else None
        attempts, completed = result.get("passes_attempted"), result.get("passes_completed")
        result["pass_completion_pct"] = 100 * completed / attempts if completed is not None and attempts and attempts > 0 else None
        output.append(result)
    return output


def season_history(timeline, origin, max_gap=3):
    candidates = [row for row in timeline if row["available_at"] <= origin and row["core_quality_ok"] and int(row["season"][:4]) >= int(origin[:4]) - max_gap]
    return sorted(candidates, key=lambda row: row["season"], reverse=True)[:2]


def input_at(row, origin, target, timeline, link, histories, config):
    history = season_history(timeline, origin, config["maximum_history_gap_years"])
    anchor = history[0] if history else row
    source_id = link.get("transfermarkt_id") if link else None
    baseline, _ = cost_at_date(history_at(histories, source_id, origin), origin, config["maximum_baseline_age_days"])
    earlier_date = (date.fromisoformat(origin) - timedelta(days=config["previous_price_lag_days"])).isoformat()
    older, _ = cost_at_date(history_at(histories, source_id, earlier_date), earlier_date, config["maximum_baseline_age_days"])
    return {"player_id": row["player_id"], "player_name": row["player_name"], "birth_year": row.get("birth_year"),
            "age_reported": row.get("age_reported"), "family": anchor["reported_primary_position"], "league": anchor["league"],
            "origin_date": origin, "target_date": target, "history": history, "transfermarkt_id": source_id,
            "baseline_eur": baseline["value_eur"] if baseline else None, "baseline_date": baseline["valuation_date"] if baseline else None,
            "baseline_age_days": baseline["age_days"] if baseline else None,
            "older_eur": older["value_eur"] if older else None, "older_date": older["valuation_date"] if older else None}


def load_data(root, config):
    db = root / "data/processed/football.sqlite"
    quality = json.loads((root / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
    if digest(db) != quality["output_sha256"]["football.sqlite"]:
        raise ValueError("Frozen database changed")
    connection = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        historical = [dict(row) for row in connection.execute("SELECT * FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    source = config["additional_season"]
    archive_path = root / source["path"]
    if digest(archive_path) != source["sha256"]:
        raise ValueError("Additional season archive changed")
    mappings = json.loads((root / "config/feature_mappings.json").read_text(encoding="utf-8"))["latest"]
    with zipfile.ZipFile(archive_path) as archive:
        reader = csv.DictReader(io.StringIO(archive.read(source["member"]).decode("utf-8-sig")))
        records = [normalize_record(raw, mappings, {"id": "kaggle_2025_2026_v36"}, source["member"], line, 2025, 600) for line, raw in enumerate(reader, 2)]
    additional = aggregate_profiles(records, 600)
    if sum(row["minutes"] for row in records) != sum(row["minutes"] for row in additional):
        raise ValueError("Additional season minutes changed")
    additional_report = {"season": "2025/2026", "source_rows": len(records), "league_profiles": len(additional),
                         "provisional_players": len({row["player_id"] for row in additional}), "source_minutes": sum(row["minutes"] for row in records),
                         "version": source["version"], "updated_at": source["updated_at"], "archive_sha256": digest(archive_path),
                         "quality_flags": dict(Counter(flag for row in records for flag in row["quality_flags"])),
                         "source_url": "https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2025-2026"}
    write_json(root / "data/processed/additional_player_seasons.json", {"report": additional_report, "profiles": additional})
    timelines = defaultdict(list)
    all_seasons = player_seasons(historical + additional)
    for row in all_seasons:
        timelines[row["player_id"]].append(row)
    snapshot = json.loads((root / "reports/kaggle_market_snapshot.json").read_text(encoding="utf-8"))
    index = name_birth_index(table_rows(root, snapshot, "players.csv"))
    identities = {row["player_id"]: row for row in all_seasons}
    links = {identity: match_identity(row, index) for identity, row in identities.items()}
    histories = value_history(table_rows(root, snapshot, "player_valuations.csv"))
    return {"profiles": historical + additional, "additional": additional, "additional_report": additional_report,
            "timelines": timelines, "identities": identities, "links": links, "histories": histories, "identity_index": index}


def samples_for_dates(data, targets, config):
    rows, excluded = [], Counter()
    for target in targets:
        origin = (date.fromisoformat(target) - timedelta(days=config["horizon_days"])).isoformat()
        for identity, timeline in sorted(data["timelines"].items()):
            history = season_history(timeline, origin, config["maximum_history_gap_years"])
            if not history:
                excluded["no_prior_statistics"] += 1
                continue
            row, link = history[0], data["links"][identity]
            if link["status"] != MATCHED:
                excluded[link["status"]] += 1
                continue
            observation = history_at(data["histories"], link["transfermarkt_id"], target)
            price, reason = cost_at_date(observation, target, config["horizon_days"])
            if price is None or observation["date"] <= origin:
                excluded[reason if price is None else "no_new_valuation_in_window"] += 1
                continue
            sample = input_at(row, origin, target, timeline, link, data["histories"], config)
            sample.update(target_eur=price["value_eur"], target_valuation_date=observation["date"])
            assert all(period["available_at"] <= origin for period in sample["history"])
            rows.append(sample)
    keys = [(row["transfermarkt_id"], row["target_date"]) for row in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate source player/snapshot target")
    return rows, dict(excluded)
