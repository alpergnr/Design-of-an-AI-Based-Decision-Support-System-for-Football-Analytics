"""Replace v2 split-conformal ranges with the selected conformal-v3 ranges.

Point forecasts, model IDs and dated source records are unchanged. Only the
interval of delta-mode (known-price) v2 forecasts is recomputed; level-mode
forecasts keep the v2 split-conformal range and say so.
"""
from datetime import date, timedelta
import json
import math
from pathlib import Path
import sys

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.role_value_data import input_at, load_data, player_seasons
from football_dss.valuations import match_identity, write_json


def update(value, low, high, deploy):
    if not isinstance(value, dict):
        return 0
    changed = 0
    if value.get("experimental_estimate"):
        changed += update(value["experimental_estimate"], low, high, deploy)
    if value.get("kind") == "model_estimate" and value.get("method_version") == "role-value-v2":
        value.setdefault("split_lower_eur", value.get("lower_eur"))
        value.setdefault("split_upper_eur", value.get("upper_eur"))
        if value.get("prediction_mode") == "delta" and low is not None:
            point = value["value_eur"]
            value["lower_eur"] = min(point, max(0, int(low)))
            value["upper_eur"] = max(point, int(high))
            value.update(interval_method=deploy["method"], interval_id=deploy["interval_id"], interval_nominal_coverage=1 - deploy["alpha"])
        else:
            value.update(interval_method="split", interval_id="role-value-v2-split", interval_nominal_coverage=1 - deploy["alpha"])
        changed += 1
    return changed


def run():
    config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))
    saved = joblib.load(ROOT / "artifacts/conformal_v3/intervals.joblib")
    deploy, models = saved["deploy"], saved["models"]
    data = load_data(ROOT, config)
    path = ROOT / "data/processed/player_values_v2.json"
    values = json.loads(path.read_text(encoding="utf-8"))
    current = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
    changed, counts = 0, {"delta": 0, "level": 0}
    for historical, profiles in ((False, current), (True, data["additional"])):
        target = "2026-07-01" if historical else config["as_of"]
        origin = (date.fromisoformat(target) - timedelta(days=config["horizon_days"])).isoformat()
        for row in player_seasons(profiles):
            link = match_identity(row, data["identity_index"])
            sample = input_at(row, origin, target, data["timelines"].get(row["player_id"], []), link, data["histories"], config)
            low = high = None
            if sample["baseline_eur"] is not None and sample["history"]:
                _, lo, hi = models[sample["family"]].interval([sample], deploy["method"])
                low, high = math.expm1(float(lo[0])), math.expm1(float(hi[0]))
                counts["delta"] += 1
            else:
                counts["level"] += 1
            for profile_id in row["profile_ids"]:
                changed += update(values["by_profile"].get(profile_id), low, high, deploy)
    values["interval_policy"] = {"interval_id": deploy["interval_id"], "method": deploy["method"], "calibration_dates": deploy["calibration_dates"],
                                 "nominal_coverage": 1 - deploy["alpha"], "level_mode": "v2 split conformal",
                                 "low_information_rows": "no completed history: v2 range kept",
                                 "report": "reports/16_conformal_intervals.md"}
    write_json(path, values)
    print(json.dumps({"updated_entries": changed, "samples": counts, "interval_id": deploy["interval_id"]}))


if __name__ == "__main__":
    run()
