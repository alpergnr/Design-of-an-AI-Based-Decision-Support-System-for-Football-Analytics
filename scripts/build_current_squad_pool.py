"""Build the 2026/27 robust-squad candidate pool.

Candidate: a 2026/27 big-five league player with
  * a completed 2025/26 big-five season profile (>= 900 minutes) for the reference score,
  * a sub-role (source snapshot label or labelled classifier estimate),
  * a 90-day forecast from a known dated price (delta mode) with a conformal range.
Players without a dated price (level-mode forecast) are excluded from the default pool
because their error is much larger; they remain visible in discovery screens.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.subrole_scores import SUBROLE_WEIGHTS, SubroleScorer, best_profile, mid_percentile
from football_dss.competencies import (COMPETENCIES, FULL_FIELDS, FULL_ZIP, HALF_FIELDS, HALF_MIN_MINUTES, HALF_ZIP, STYLES,
                                       CompetencyModel, derive, read_source)
from football_dss.valuations import write_json

STATS_SEASON = "2025/2026"
MIN_MINUTES = 900


def run():
    current = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
    completed = json.loads((ROOT / "data/processed/additional_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
    roles = json.loads((ROOT / "data/processed/player_subroles.json").read_text(encoding="utf-8"))["by_profile"]
    values = json.loads((ROOT / "data/processed/player_values_v2.json").read_text(encoding="utf-8"))
    reference = [p for p in completed if (p.get("minutes") or 0) >= MIN_MINUTES and p["profile_id"] in roles]
    scorer = SubroleScorer().fit((p, roles[p["profile_id"]]["subrole"]) for p in reference)
    stats_by_player = best_profile([p for p in completed if (p.get("minutes") or 0) >= MIN_MINUTES])
    full = read_source(ROOT, FULL_ZIP, FULL_FIELDS)
    half = read_source(ROOT, HALF_ZIP, HALF_FIELDS)
    metrics_of = lambda p: derive(full.get((p["player_id"], p["league"])), half.get((p["player_id"], p["league"])))
    competency_model = CompetencyModel().fit((roles[p["profile_id"]]["subrole"], metrics_of(p)) for p in reference)
    minutes_reference = {}
    for p in reference:
        minutes_reference.setdefault(roles[p["profile_id"]]["subrole"], []).append(p["minutes"])
    minutes_reference = {k: sorted(v) for k, v in minutes_reference.items()}
    current_by_player = best_profile(current)
    exclusions = Counter()
    candidates = []
    for player_id, profile in current_by_player.items():
        stats = stats_by_player.get(player_id)
        role = roles.get(profile["profile_id"])
        value = values["by_profile"].get(profile["profile_id"])
        model = (value or {}).get("experimental_estimate", value) or {}
        if stats is None:
            exclusions["no_completed_2025_26_profile_with_900_minutes"] += 1; continue
        if role is None:
            exclusions["no_subrole"] += 1; continue
        if model.get("kind") != "model_estimate" or model.get("prediction_mode") != "delta":
            exclusions["no_dated_price_forecast"] += 1; continue
        score = scorer.score(stats, role["subrole"])
        if score is None:
            exclusions["score_field_missing"] += 1; continue
        metrics = metrics_of(stats)
        competencies, coverage = competency_model.competencies(role["subrole"], metrics)
        reliability = 100 * mid_percentile(minutes_reference[role["subrole"]], stats["minutes"])
        style_scores = {"dengeli": round(score, 4)}
        for style in STYLES:
            value = competency_model.style_score(role["subrole"], competencies, reliability, style)
            style_scores[style] = round(score, 4) if value is None else value
        half_record = half.get((player_id, stats["league"])) or {}
        candidates.append({
            "profile_id": profile["profile_id"], "player_id": player_id, "transfermarkt_id": role.get("transfermarkt_id"),
            "player_name": profile["player_name"], "clubs": profile["clubs"], "league": profile["league"], "age": profile.get("age_reported"),
            "subrole": role["subrole"], "subrole_tr": role["subrole_tr"], "side": role.get("side"), "subrole_basis": role["basis"],
            "subrole_probability": role.get("probability"), "foot": role.get("foot"), "contract_expiration_date": role.get("contract_expiration_date"),
            "score": round(score, 4), "stats_season": STATS_SEASON, "stats_league": stats["league"], "stats_minutes": stats["minutes"],
            "cost_eur": int(model["value_eur"]), "lower_eur": int(model["lower_eur"]), "upper_eur": int(model["upper_eur"]),
            "deviation_eur": int(max(0, model["upper_eur"] - model["value_eur"])), "known_price_eur": model.get("known_price_eur"),
            "known_price_date": model.get("known_price_date"), "forecast_target": model.get("forecast_target"),
            "interval_method": model.get("interval_method"), "current_minutes": profile.get("minutes"),
            "style_scores": style_scores, "competencies": competencies,
            "competency_coverage": round(sum(coverage.values()) / len(coverage), 3),
            "half_season_minutes": int(half_record.get("minutes", 0)) if half_record.get("minutes", 0) >= HALF_MIN_MINUTES else 0,
            "nation": (full.get((player_id, stats["league"])) or {}).get("_nation") or None,
            "previous_clubs": stats["clubs"]})
    candidates.sort(key=lambda c: c["profile_id"])
    config = {"season": "2026/2027", "decision_date": values.get("as_of", "2026-10-24"), "stats_season": STATS_SEASON,
              "minimum_minutes_options": [900, 1800, 2700], "gamma_options": [0, 1, 2, 3, 5, 11],
              "cost_type": "v2_90_day_market_value_forecast_eur_with_conformal_upper_bound",
              "score_type": "human_weighted_subrole_percentile_on_2025_26_reduced_fields_not_learned_quality",
              "score_weights": {k: [{"field": f, "denominator": d, "weight": w, "direction": s} for f, d, w, s in v] for k, v in SUBROLE_WEIGHTS.items()},
              "interval_policy": values.get("interval_policy"),
              "styles": {"dengeli": "Dengeli (tercih puanı)", **{k: v[0] for k, v in STYLES.items()}},
              "style_weights": {k: v[1] for k, v in STYLES.items()},
              "competencies": {k: {"label": v[0], "metrics": v[1]} for k, v in COMPETENCIES.items()},
              "competency_sources": {"full_season": FULL_ZIP, "first_half": HALF_ZIP, "first_half_min_minutes": HALF_MIN_MINUTES}}
    coverage = {"current_players": len(current_by_player), "usable_players": len(candidates), "exclusions": dict(exclusions),
                "by_league": dict(Counter(c["league"] for c in candidates)), "by_subrole": dict(Counter(c["subrole"] for c in candidates)),
                "by_subrole_basis": dict(Counter(c["subrole_basis"] for c in candidates)),
                "with_first_half_advanced": sum(1 for c in candidates if c["half_season_minutes"]),
                "with_nation": sum(1 for c in candidates if c["nation"])}
    body = json.dumps(candidates, sort_keys=True, ensure_ascii=False).encode()
    pool = {"schema_version": "squad-pool-current-v1", "pool_version": "current-" + hashlib.sha256(body).hexdigest()[:16],
            "config": config, "coverage": coverage, "candidates": candidates}
    write_json(ROOT / "data/processed/squad_pool_current.json", pool)
    write_json(ROOT / "apps/web/saha-analitik/dist/data/squad_pool_current.json", pool)
    print(json.dumps(coverage, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    run()
