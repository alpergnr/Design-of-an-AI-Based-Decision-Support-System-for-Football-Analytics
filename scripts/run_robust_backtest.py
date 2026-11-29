"""Out-of-sample backtest of nominal vs robust budgeted squad selection.

For each final-test target date T (never used to fit any model) the decision is made at
origin T-90 days with information available then:
  * candidates: test rows with a recorded valuation at T (the only rows whose realized
    cost can be checked), latest completed season 2024/25 and >= 900 minutes;
  * score: human-weighted sub-role reference percentile on 2024/25 statistics;
  * costs: (a) last known price, or (b) v2 90-day point forecast; deviation d_i is the
    selected conformal (CQR) upper bound minus the forecast.
Realized squad cost is the sum of the recorded values at T. A plan "overruns" if the
realized cost exceeds the budget. Sub-role labels are the undated June-2026 snapshot,
so position information is slightly later than the decision date (stated limitation).
"""
from collections import defaultdict
import json
import math
from pathlib import Path
import sqlite3
import sys
import time

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.role_value_data import load_data, samples_for_dates
from football_dss.role_value_model import predict_log
from football_dss.squad_robust import FORMATIONS, jaccard, solve
from football_dss.subrole_scores import SubroleScorer
from football_dss.valuations import write_json

BUDGETS_M = (30, 60, 100, 150, 250)
LEAGUES = ("", "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1")
FORMATION = "4-3-3"
GAMMAS = (1, 2, 3, 5, 11)
MIN_MINUTES = 900
STATS_SEASON = "2024/2025"


def strategies():
    yield "last_price", "baseline", 0
    yield "forecast", "forecast", 0
    for gamma in GAMMAS:
        yield f"robust_g{gamma}", "forecast", gamma


def run():
    config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))
    data = load_data(ROOT, config)
    rows, _ = samples_for_dates(data, config["evaluation_target_dates"], config)
    rows = [r for r in rows if r["baseline_eur"] is not None and r["history"] and r["history"][0]["season"] == STATS_SEASON and (r["history"][0].get("minutes") or 0) >= MIN_MINUTES]
    roles = json.loads((ROOT / "data/processed/player_subroles.json").read_text(encoding="utf-8"))["by_profile"]
    intervals = joblib.load(ROOT / "artifacts/conformal_v3/intervals.joblib")
    method = intervals["deploy"]["method"]
    # reference group for scores: all 2024/25 profiles with >= 900 minutes and a sub-role
    connection = sqlite3.connect((ROOT / "data/processed/football.sqlite").as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    reference = [dict(p) for p in connection.execute("select * from player_seasons where season = ? and minutes >= ?", (STATS_SEASON, MIN_MINUTES))]
    scorer = SubroleScorer().fit((p, roles[p["profile_id"]]["subrole"]) for p in reference if p["profile_id"] in roles)
    candidates = defaultdict(list)
    for family in ("GK", "DF", "MF", "FW"):
        bundle = joblib.load(ROOT / f"artifacts/role_values_v2/{family}_delta.joblib")["bundle"]
        subset = [r for r in rows if r["family"] == family]
        if not subset:
            continue
        point = np.expm1(predict_log(bundle, subset))
        _, _, high = intervals["models"][family].interval(subset, method)
        for row, f, h in zip(subset, point, np.expm1(high)):
            stats = row["history"][0]
            role_info = next((roles[pid] for pid in stats["profile_ids"] if pid in roles), None)
            if role_info is None:
                continue
            score = scorer.score(stats, role_info["subrole"])
            if score is None:
                continue
            candidates[row["target_date"]].append({
                "profile_id": f"{row['player_id']}@{row['target_date']}", "player_id": row["player_id"], "transfermarkt_id": row["transfermarkt_id"],
                "player_name": row["player_name"], "league": stats["league"], "subrole": role_info["subrole"], "side": role_info.get("side"),
                "subrole_basis": role_info["basis"], "score": score, "baseline_eur": float(row["baseline_eur"]), "forecast_eur": float(f),
                "upper_eur": float(max(h, f)), "realized_eur": float(row["target_eur"])})
    slots = FORMATIONS[FORMATION]
    records = []
    started = time.time()
    for target, pool in sorted(candidates.items()):
        for league in LEAGUES:
            subset = [c for c in pool if not league or c["league"] == league]
            for budget_m in BUDGETS_M:
                budget = budget_m * 1_000_000
                nominal_selection = None
                for name, cost_key, gamma in strategies():
                    items = [{**c, "cost_eur": c[cost_key + "_eur"] if cost_key == "baseline" else c["forecast_eur"],
                              "deviation_eur": max(0.0, c["upper_eur"] - c["forecast_eur"]) if cost_key == "forecast" else 0.0} for c in subset]
                    result = solve(items, slots, budget, gamma=gamma, time_limit=30)
                    record = {"target_date": target, "league": league or "Tüm ligler", "budget_m": budget_m, "strategy": name, "gamma": gamma,
                              "status": result["status"], "candidates": len(subset), "seconds": result["seconds"]}
                    if result["selected"]:
                        realized = sum(item["realized_eur"] for item in result["selected"])
                        record.update(score=result["total_score"], planned_cost=result["nominal_cost_eur"], worst_case=result["worst_case_cost_eur"],
                                      realized_cost=realized, overrun=realized > budget, overrun_eur=max(0.0, realized - budget),
                                      players=[item["player_id"] for item in result["selected"]])
                        if name == "forecast":
                            nominal_selection = result["selected"]
                        if nominal_selection is not None and name.startswith("robust"):
                            record["jaccard_vs_forecast"] = jaccard(nominal_selection, result["selected"])
                    records.append(record)
        print(json.dumps({"target": target, "pool": len(pool), "elapsed": round(time.time() - started, 1)}), flush=True)
    summary = {}
    for name, _, gamma in strategies():
        items = [r for r in records if r["strategy"] == name and "score" in r]
        feasible = len(items)
        overruns = [r for r in items if r["overrun"]]
        summary[name] = {"gamma": gamma, "scenarios": len([r for r in records if r["strategy"] == name]), "feasible": feasible,
                         "overrun_rate": len(overruns) / feasible if feasible else None,
                         "mean_overrun_eur_when_over": float(np.mean([r["overrun_eur"] for r in overruns])) if overruns else 0.0,
                         "mean_overrun_eur_all": float(np.mean([r["overrun_eur"] for r in items])) if items else None,
                         "mean_score": float(np.mean([r["score"] for r in items])) if items else None,
                         "mean_realized_over_budget_ratio": float(np.mean([r["realized_cost"] / (r["budget_m"] * 1e6) for r in items])) if items else None,
                         "mean_jaccard_vs_forecast": float(np.mean([r["jaccard_vs_forecast"] for r in items if "jaccard_vs_forecast" in r])) if name.startswith("robust") else None}
    # paired comparison on scenarios where every strategy is feasible
    keys = defaultdict(dict)
    for r in records:
        if "score" in r:
            keys[(r["target_date"], r["league"], r["budget_m"])][r["strategy"]] = r
    names = [n for n, _, _ in strategies()]
    common = [v for v in keys.values() if all(n in v for n in names)]
    paired = {n: {"scenarios": len(common), "overrun_rate": float(np.mean([v[n]["overrun"] for v in common])),
                  "mean_score": float(np.mean([v[n]["score"] for v in common])),
                  "score_loss_vs_forecast_pct": float(np.mean([100 * (v["forecast"]["score"] - v[n]["score"]) / v["forecast"]["score"] for v in common]))} for n in names}
    report = {"schema_version": "robust-squad-backtest-v1", "protocol": __doc__.strip(), "formation": FORMATION, "slots": slots,
              "budgets_million_eur": BUDGETS_M, "leagues": LEAGUES, "gammas": GAMMAS, "minimum_minutes": MIN_MINUTES,
              "interval_method": method, "interval_id": intervals["deploy"]["interval_id"],
              "pool_sizes": {k: len(v) for k, v in candidates.items()}, "summary": summary, "paired_common_scenarios": paired, "records": records}
    write_json(ROOT / "reports/robust_squad_backtest.json", report)
    print(json.dumps({"summary": summary, "paired": paired}, indent=1))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        run()
