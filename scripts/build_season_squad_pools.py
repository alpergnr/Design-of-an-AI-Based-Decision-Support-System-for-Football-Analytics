"""Build one squad-planning pool per past season (2017/18–2025/26).

For a past season the decision is descriptive: who was available at the end of that season and what were they worth.
  * candidates: profiles with >= 900 minutes, a sub-role and a value record of that season;
  * cost: the season's value record (dated archive value, or a retrospective model estimate where the archive has none);
    there is no forecast interval, so the robust deviation is 0 and Gamma is not used;
  * scores: the same sub-role preference score and competency / playing-style scores as the current pool, fitted on
    that season's reference group; 2017/18–2024/25 use the FBref archive fields stored on the profile, 2025/26 the full
    and first-half sources (see competencies.py);
  * chemistry: clubs of that season, clubs of the previous season, nationality.
Output: data/processed/squad_pools/<season>.json and apps/web/saha-analitik/dist/data/squad_pools/<season>.json
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.competencies import (FULL_FIELDS, FULL_ZIP, HALF_FIELDS, HALF_MIN_MINUTES, HALF_ZIP, STYLES, COMPETENCIES,  # noqa: E402
                                       CompetencyModel, derive, derive_profile, read_source)
from football_dss.subrole_scores import SubroleScorer, best_profile, mid_percentile  # noqa: E402
from football_dss.valuations import write_json  # noqa: E402

MIN_MINUTES = 900
WEB = ROOT / "apps/web/saha-analitik/dist/data"


def season_file(season):
    return json.loads((WEB / f"players_{season.replace('/', '_')}.json").read_text(encoding="utf-8"))


def build(season, roles, nations, previous_clubs, extra_sources):
    players = [p for p in season_file(season) if p.get("core_quality_ok", True)]
    with_role = [p for p in players if p["profile_id"] in roles and roles[p["profile_id"]]["subrole"]]
    reference = [p for p in with_role if (p.get("minutes") or 0) >= MIN_MINUTES]
    scorer = SubroleScorer().fit((p, roles[p["profile_id"]]["subrole"]) for p in reference)
    if extra_sources:
        full, half = extra_sources
        metrics_of = lambda p: derive(full.get((p["player_id"], p["league"])), half.get((p["player_id"], p["league"])))
    else:
        metrics_of = derive_profile
    model = CompetencyModel().fit((roles[p["profile_id"]]["subrole"], metrics_of(p)) for p in reference)
    minutes_ref = {}
    for p in reference:
        minutes_ref.setdefault(roles[p["profile_id"]]["subrole"], []).append(p["minutes"])
    minutes_ref = {k: sorted(v) for k, v in minutes_ref.items()}
    exclusions = Counter()
    candidates = []
    for p in best_profile(reference).values():
        role = roles[p["profile_id"]]
        value = p.get("market_value") or {}
        if not value.get("value_eur"):
            exclusions["no_value_record"] += 1; continue
        score = scorer.score(p, role["subrole"])
        if score is None:
            exclusions["score_field_missing"] += 1; continue
        competencies, coverage = model.competencies(role["subrole"], metrics_of(p))
        reliability = 100 * mid_percentile(minutes_ref[role["subrole"]], p["minutes"])
        styles = {"dengeli": round(score, 4)}
        for style in STYLES:
            v = model.style_score(role["subrole"], competencies, reliability, style)
            styles[style] = round(score, 4) if v is None else v
        cost = int(value["value_eur"])
        candidates.append({
            "profile_id": p["profile_id"], "player_id": p["player_id"], "transfermarkt_id": role.get("transfermarkt_id"),
            "player_name": p["player_name"], "clubs": p["clubs"], "league": p["league"], "age": p.get("age_reported"),
            "subrole": role["subrole"], "subrole_tr": role["subrole_tr"], "side": role.get("side"), "subrole_basis": role["basis"],
            "subrole_probability": role.get("probability"), "foot": role.get("foot"), "contract_expiration_date": None,
            "score": round(score, 4), "stats_season": season, "stats_league": p["league"], "stats_minutes": p["minutes"],
            "cost_eur": cost, "lower_eur": cost, "upper_eur": cost, "deviation_eur": 0, "known_price_eur": cost if value.get("kind") != "model_estimate" else None,
            "known_price_date": value.get("valuation_date"), "value_kind": value.get("kind"), "forecast_target": None, "interval_method": None,
            "current_minutes": p["minutes"], "style_scores": styles, "competencies": competencies,
            "competency_coverage": round(sum(coverage.values()) / len(coverage), 3), "half_season_minutes": 0,
            "nation": nations.get(p["profile_id"]), "previous_clubs": previous_clubs.get(p["player_id"], [])})
    candidates.sort(key=lambda c: c["profile_id"])
    end_year = int(season[:4]) + 1
    config = {"season": season, "decision_date": f"{end_year}-07-01", "stats_season": season, "robust": False,
              "minimum_minutes_options": [900, 1800, 2700], "gamma_options": [0],
              "cost_type": "season_end_market_value_eur_no_interval",
              "score_type": "human_weighted_subrole_percentile_not_learned_quality",
              "styles": {"dengeli": "Dengeli (tercih puanı)", **{k: v[0] for k, v in STYLES.items()}},
              "competencies": {k: {"label": v[0], "metrics": v[1]} for k, v in COMPETENCIES.items()}}
    coverage = {"current_players": len(best_profile(players)), "usable_players": len(candidates), "exclusions": dict(exclusions),
                "by_league": dict(Counter(c["league"] for c in candidates)), "by_subrole": dict(Counter(c["subrole"] for c in candidates)),
                "value_kinds": dict(Counter(c["value_kind"] for c in candidates)), "with_nation": sum(1 for c in candidates if c["nation"])}
    body = json.dumps(candidates, sort_keys=True, ensure_ascii=False).encode()
    return {"schema_version": "squad-pool-season-v1", "pool_version": f"season-{season.replace('/', '')}-" + hashlib.sha256(body).hexdigest()[:12],
            "config": config, "coverage": coverage, "candidates": candidates}


def main():
    roles = json.loads((ROOT / "data/processed/player_subroles.json").read_text(encoding="utf-8"))["by_profile"]
    con = sqlite3.connect(ROOT / "data/processed/football.sqlite")
    nations = {pid: (json.loads(labels or "[]") or [""])[0].split(" ")[-1] or None for pid, labels in con.execute("SELECT profile_id, nation_labels FROM player_seasons")}
    con.close()
    manifest = json.loads((WEB / "manifest.json").read_text(encoding="utf-8"))
    seasons = sorted(s["season"] for s in manifest["seasons"] if s["season"] != manifest["latest_season"])
    full, half = read_source(ROOT, FULL_ZIP, FULL_FIELDS), read_source(ROOT, HALF_ZIP, HALF_FIELDS)
    index = []
    previous = {}
    for season in seasons:
        players = season_file(season)
        if season == "2025/2026":
            nations.update({p["profile_id"]: ((p.get("nation_labels") or [""])[0].split(" ")[-1] or None) for p in players})
        pool = build(season, roles, nations, previous, (full, half) if season == "2025/2026" else None)
        name = season.replace("/", "_") + ".json"
        write_json(ROOT / "data/processed/squad_pools" / name, pool)
        write_json(WEB / "squad_pools" / name, pool)
        index.append({"season": season, "path": f"data/squad_pools/{name}", "pool_version": pool["pool_version"], "players": len(pool["candidates"])})
        previous = {pid: p["clubs"] for pid, p in best_profile(players).items()}
        print(season, json.dumps(pool["coverage"], ensure_ascii=False)[:200], flush=True)
    write_json(WEB / "squad_pools" / "index.json", {"schema_version": "squad-pool-index-v1", "seasons": index})


if __name__ == "__main__":
    main()
