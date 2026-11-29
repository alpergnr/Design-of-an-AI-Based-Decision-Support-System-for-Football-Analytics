"""Compare conformal interval methods on the frozen role-value-v2 point model.

Protocol (declared before looking at final-test intervals):
1. The v2 point models in artifacts/role_values_v2 are loaded unchanged.
2. Scale / quantile models use only training + selection target dates.
3. Method choice uses a temporal backtest inside the calibration period:
   conformal quantiles from the earlier calibration dates, scoring on the later ones.
4. Rule: among methods with pooled backtest coverage >= nominal - 0.02, choose the
   lowest mean Winkler interval score; ties keep the simpler (earlier listed) method.
5. The chosen method is recalibrated on its full calibration window and reported on
   the untouched final-test dates together with every other method (descriptive only).
"""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.conformal import METHODS, FamilyIntervals, interval_scores, price_tier
from football_dss.player_seasons import POSITION_ORDER
from football_dss.role_value_data import load_data, samples_for_dates
from football_dss.valuations import digest, write_json

ALPHA = 0.10
RECENT_DATES = 2
TOLERANCE = 0.02
CANDIDATES = [m for m in METHODS] + [m + "_recent" for m in METHODS]


def with_baseline(rows, family):
    return [row for row in rows if row["family"] == family and row["baseline_eur"] is not None]


def window(rows, dates):
    keep = set(dates)
    return [row for row in rows if row["target_date"] in keep]


def pooled(parts, alpha):
    rows = [row for part in parts for row in part[0]]
    stack = [np.concatenate([part[i] for part in parts]) for i in (1, 2, 3)]
    return interval_scores(rows, *stack, alpha)


def evaluate(models, calibration_rows, test_rows, calibration_dates, alpha):
    """Return per-method pooled + per-family scores and the raw parts for grouping."""
    out = {}
    for candidate in CANDIDATES:
        method = candidate.replace("_recent", "")
        dates = calibration_dates[-RECENT_DATES:] if candidate.endswith("_recent") else calibration_dates
        parts, families = [], {}
        for family in POSITION_ORDER:
            model = models[family]
            model.calibrate(window(calibration_rows[family], dates))
            rows = test_rows[family]
            f, low, high = model.interval(rows, method)
            parts.append((rows, f, low, high))
            families[family] = interval_scores(rows, f, low, high, alpha)
        out[candidate] = {"pooled": pooled(parts, alpha), "families": families, "parts": parts}
    return out


def grouped(parts, key, alpha):
    buckets = defaultdict(lambda: [[], [], [], []])
    for rows, f, low, high in parts:
        for i, row in enumerate(rows):
            bucket = buckets[key(row)]
            bucket[0].append(row)
            bucket[1].append(f[i]); bucket[2].append(low[i]); bucket[3].append(high[i])
    return {str(k): interval_scores(v[0], np.array(v[1]), np.array(v[2]), np.array(v[3]), alpha) for k, v in sorted(buckets.items())}


def paired_bootstrap(first, second, alpha, resamples=500):
    """Player-clustered bootstrap of coverage and Winkler-score differences (second - first)."""
    def per_row(parts):
        values = []
        for rows, f, low, high in parts:
            y = np.log1p([row["target_eur"] for row in rows])
            cover = ((y >= low) & (y <= high)).astype(float)
            score = (high - low) + (2 / alpha) * (np.maximum(0, low - y) + np.maximum(0, y - high))
            values += [(row["transfermarkt_id"], c, s) for row, c, s in zip(rows, cover, score)]
        return values
    a, b = per_row(first), per_row(second)
    clusters = defaultdict(lambda: np.zeros(3))
    for (pid, ca, sa), (_, cb, sb) in zip(a, b, strict=True):
        clusters[pid] += (cb - ca, sb - sa, 1)
    array = np.array(list(clusters.values()))
    rng = np.random.default_rng(42)
    draws = []
    for _ in range(resamples):
        sample = array[rng.integers(0, len(array), len(array))]
        draws.append((sample[:, 0].sum() / sample[:, 2].sum(), sample[:, 1].sum() / sample[:, 2].sum()))
    draws = np.array(draws)
    return {"resamples": resamples, "unit": "source_player_ID", "players": len(array),
            "coverage_difference_ci95": np.quantile(draws[:, 0], [.025, .975]).tolist(),
            "interval_score_difference_ci95": np.quantile(draws[:, 1], [.025, .975]).tolist()}


def strip(result):
    return {name: {"pooled": value["pooled"], "families": value["families"]} for name, value in result.items()}


def run():
    config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))
    data = load_data(ROOT, config)
    phases = {p: samples_for_dates(data, config[p + "_target_dates"], config)[0] for p in ("training", "selection", "calibration", "evaluation")}
    calibration_dates = config["calibration_target_dates"]
    early, late = calibration_dates[:3], calibration_dates[3:]
    models, cal_rows, test_rows, point_ids = {}, {}, {}, {}
    for family in POSITION_ORDER:
        checkpoint = joblib.load(ROOT / f"artifacts/role_values_v2/{family}_delta.joblib")
        point_ids[family] = checkpoint["model_id"]
        bundle = checkpoint["bundle"]
        models[family] = FamilyIntervals(family, bundle, config, ALPHA).fit(with_baseline(phases["training"], family), with_baseline(phases["selection"], family))
        cal_rows[family] = with_baseline(phases["calibration"], family)
        test_rows[family] = with_baseline(phases["evaluation"], family)
    # Step 3: backtest inside the calibration period.
    backtest = evaluate(models, {f: window(cal_rows[f], early) for f in POSITION_ORDER},
                        {f: window(cal_rows[f], late) for f in POSITION_ORDER}, early, ALPHA)
    eligible = [c for c in CANDIDATES if backtest[c]["pooled"]["coverage"] >= 1 - ALPHA - TOLERANCE]
    if not eligible:
        eligible = CANDIDATES
    chosen = min(eligible, key=lambda c: (backtest[c]["pooled"]["mean_interval_score_log"], CANDIDATES.index(c)))
    # Step 5: full calibration window, untouched final test.
    final = evaluate(models, cal_rows, test_rows, calibration_dates, ALPHA)
    tiers = models["DF"].tiers
    bootstrap = paired_bootstrap(final["split"]["parts"], final[chosen]["parts"], ALPHA)
    conditional = {}
    for name in ("split", chosen):
        parts = final[name]["parts"]
        conditional[name] = {
            "by_target_date": grouped(parts, lambda r: r["target_date"], ALPHA),
            "by_price_tier": grouped(parts, lambda r: ["<1M", "1-3M", "3-10M", "10-30M", ">=30M"][int(np.digitize(r["baseline_eur"], [1e6, 3e6, 1e7, 3e7]))], ALPHA),
            "by_family": final[name]["families"]}
    # Deployed interval components (recalibrated on chosen window) for current forecasts.
    method = chosen.replace("_recent", "")
    dates = calibration_dates[-RECENT_DATES:] if chosen.endswith("_recent") else calibration_dates
    for family in POSITION_ORDER:
        models[family].calibrate(window(cal_rows[family], dates))
    deploy = {"method": method, "candidate": chosen, "calibration_dates": dates, "alpha": ALPHA, "point_model_ids": point_ids,
              "price_tier_cuts_eur": {f: models[f].cuts for f in POSITION_ORDER}}
    artifacts = ROOT / "artifacts/conformal_v3"
    artifacts.mkdir(parents=True, exist_ok=True)
    joblib.dump({"deploy": deploy, "models": models}, artifacts / "intervals.joblib", compress=3)
    provenance = {"code_sha256": digest(Path(__file__)), "module_sha256": digest(ROOT / "src/football_dss/conformal.py"),
                  "checkpoint_sha256": {f: digest(ROOT / f"artifacts/role_values_v2/{f}_delta.joblib") for f in POSITION_ORDER}}
    interval_id = "conformal-v3-" + hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:12]
    deploy["interval_id"] = interval_id
    joblib.dump({"deploy": deploy, "models": models}, artifacts / "intervals.joblib", compress=3)
    report = {"schema_version": "conformal-experiment-v3", "interval_id": interval_id, "alpha": ALPHA, "nominal_coverage": 1 - ALPHA,
              "protocol": __doc__.strip(), "backtest": {"calibrate_dates": early, "score_dates": late, "results": strip(backtest)},
              "eligible": eligible, "chosen": chosen, "final_test": strip(final), "conditional": conditional,
              "chosen_minus_split_bootstrap": bootstrap, "deploy": deploy,
              "provenance": provenance, "tiers_for_mondrian": tiers}
    write_json(ROOT / "reports/conformal_experiment.json", report)
    print(json.dumps({"chosen": chosen, "eligible": eligible,
                      "backtest": {c: {k: round(v, 4) for k, v in backtest[c]["pooled"].items() if k != "rows"} for c in CANDIDATES},
                      "final": {c: {k: round(v, 4) for k, v in final[c]["pooled"].items() if k != "rows"} for c in CANDIDATES}}, indent=1))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        run()
