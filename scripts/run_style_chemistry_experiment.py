"""Experiments for playing-style scores and the chemistry multi-objective squad model (2026/27 pool).

1. Style effect: squads per playing style at several budgets (Jaccard vs. balanced, competency profile of the eleven).
2. Chemistry trade-off: lambda sweep (mean preference score vs. chemistry index, solve time, gap); pruning check.
3. Weight sensitivity: random +-20% perturbations of each style's weights and stability of the chosen eleven.
Output: reports/style_chemistry_experiment.json
"""
import json
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.competencies import COMPETENCIES, STYLE_RELIABILITY, STYLES  # noqa: E402
from football_dss.squad_chemistry import chemistry_index, formation_denominator, pair_terms, prune  # noqa: E402
from football_dss.squad_current import filtered  # noqa: E402
from football_dss.squad_robust import FORMATIONS, jaccard, solve  # noqa: E402

FORMATION, GAMMA = "4-3-3", 2
BUDGETS = (60_000_000, 100_000_000, 150_000_000)
LAMBDAS = (0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3)
SEEDS = 30


def summary(result, slots):
    if not result.get("selected"):
        return {"status": result["status"]}
    index, pairs = chemistry_index(result["selected"], slots)
    comps = {k: [p["competencies"].get(k) for p in result["selected"] if p.get("competencies") and p["competencies"].get(k) is not None] for k in COMPETENCIES}
    return {"status": result["status"], "seconds": round(result["seconds"], 2), "mip_gap": result.get("mip_gap"),
            "mean_score": round(result["total_score"] / len(result["selected"]), 3), "chemistry_index": index, "bonded_pairs": len(pairs),
            "worst_case_cost_eur": result.get("worst_case_cost_eur"), "players": sorted(p["player_name"] for p in result["selected"]),
            "player_ids": sorted(p["player_id"] for p in result["selected"]),
            "competency_means": {k: round(sum(v) / len(v), 2) if v else None for k, v in comps.items()},
            "pair_variables": result.get("pair_variables", 0)}


def chem_solve(candidates, slots, budget, lam, time_limit):
    pool = prune(candidates, slots)
    n = sum(slots.values())
    return solve(pool, slots, budget, gamma=GAMMA, pairs=pair_terms(pool), time_limit=time_limit,
                 score_weight=(1 - lam) / n, pair_weight=lam * 100 / formation_denominator(slots)), len(pool)


def perturbed_scores(candidates, style, rng):
    """Recompute one style's score with weights multiplied by U(0.8, 1.2) and renormalised to 0.85."""
    weights = {}
    for role, row in STYLES[style][1].items():
        raw = {k: w * rng.uniform(0.8, 1.2) for k, w in row.items()}
        scale = (1 - STYLE_RELIABILITY) / sum(raw.values())
        weights[role] = {k: v * scale for k, v in raw.items()}
    out = []
    for c in candidates:
        row = weights.get(c["subrole"])
        if row is None:
            out.append(c); continue
        rel = (c["style_scores"][style] - sum(w * (c["competencies"].get(k) if c["competencies"].get(k) is not None else 50.0)
                                              for k, w in STYLES[style][1][c["subrole"]].items())) / STYLE_RELIABILITY
        score = STYLE_RELIABILITY * rel + sum(w * (c["competencies"].get(k) if c["competencies"].get(k) is not None else 50.0) for k, w in row.items())
        out.append({**c, "score": score})
    return out


def main():
    pool = json.loads((ROOT / "data/processed/squad_pool_current.json").read_text(encoding="utf-8"))
    slots = FORMATIONS[FORMATION]
    base = {"minimum_minutes": 900, "league": ""}
    report = {"pool_version": pool["pool_version"], "formation": FORMATION, "gamma": GAMMA, "budgets": BUDGETS, "lambdas": LAMBDAS,
              "styles": {}, "chemistry": {}, "sensitivity": {}, "pruning_check": {}}
    started = time.time()
    # 1. style effect
    for budget in BUDGETS:
        rows = {}
        for style in ["dengeli", *STYLES]:
            r = solve(filtered(pool, {**base, "style": style}), slots, budget, gamma=GAMMA)
            rows[style] = summary(r, slots)
        for style, row in rows.items():
            row["jaccard_vs_dengeli"] = round(jaccard([{"player_id": x} for x in row["player_ids"]], [{"player_id": x} for x in rows["dengeli"]["player_ids"]]), 3)
        report["styles"][str(budget // 1_000_000)] = rows
        print("stil", budget // 1_000_000, {k: (v["mean_score"], v["jaccard_vs_dengeli"]) for k, v in rows.items()}, flush=True)
    # 2. chemistry trade-off (balanced style) + pruning check
    candidates = filtered(pool, {**base, "style": "dengeli"})
    for budget in BUDGETS:
        rows = {}
        full = solve(candidates, slots, budget, gamma=GAMMA)
        for lam in LAMBDAS:
            if lam == 0:
                r, pruned_size = full, len(candidates)
            else:
                r, pruned_size = chem_solve(candidates, slots, budget, lam, time_limit=90)
            row = summary(r, slots); row["pool_size"] = pruned_size
            rows[str(lam)] = row
        pruned0, size = chem_solve(candidates, slots, budget, 1e-9, time_limit=60)
        report["pruning_check"][str(budget // 1_000_000)] = {"full_total_score": full["total_score"], "pruned_total_score": pruned0["total_score"],
                                                             "pruned_pool": size, "full_pool": len(candidates)}
        report["chemistry"][str(budget // 1_000_000)] = rows
        print("kimya", budget // 1_000_000, {k: (v["mean_score"], v["chemistry_index"], v["status"], v["seconds"]) for k, v in rows.items()}, flush=True)
    # 3. weight sensitivity (100 M EUR, lambda = 0)
    rng = random.Random(42)
    for style in STYLES:
        original = report["styles"]["100"][style]["player_ids"]
        values = []
        for _ in range(SEEDS):
            r = solve(perturbed_scores(filtered(pool, {**base, "style": style}), style, rng), slots, 100_000_000, gamma=GAMMA)
            values.append(jaccard([{"player_id": x} for x in original], r["selected"]))
        values.sort()
        report["sensitivity"][style] = {"runs": SEEDS, "mean_jaccard": round(sum(values) / len(values), 3), "min_jaccard": round(values[0], 3),
                                        "median_jaccard": round(values[len(values) // 2], 3)}
        print("duyarlilik", style, report["sensitivity"][style], flush=True)
    report["elapsed_seconds"] = round(time.time() - started, 1)
    (ROOT / "reports/style_chemistry_experiment.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("bitti", report["elapsed_seconds"], "sn")


if __name__ == "__main__":
    main()
