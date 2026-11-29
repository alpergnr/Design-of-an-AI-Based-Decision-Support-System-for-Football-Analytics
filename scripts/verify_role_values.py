"""Verify temporal provenance and every current checkpoint-to-web forecast."""
from datetime import date, timedelta
import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_values import rounded_eur
from football_dss.role_value_data import input_at, load_data, player_seasons
from football_dss.role_value_model import predict_log
from football_dss.valuations import digest, match_identity, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    reproducible = None
    if args.rebuild:
        files = ["reports/role_value_experiment.json", "data/processed/player_values_v2.json", "apps/web/saha-analitik/dist/data/manifest.json"]
        files += [str(path.relative_to(ROOT)) for path in sorted((ROOT / "artifacts/role_values_v2").glob("*.joblib"))]
        before = {path: digest(ROOT / path) for path in files}
        for script in ("train_role_values.py", "export_web_data.py"):
            subprocess.run([sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        reproducible = all(digest(ROOT / path) == expected for path, expected in before.items())
        assert reproducible, "Rebuild changed frozen data/model outputs"
    report = json.loads((ROOT / "reports/role_value_experiment.json").read_text(encoding="utf-8"))
    config = report["config"]
    assert digest(ROOT / "config/role_value_experiment.json") == report["provenance"]["config_sha256"]
    for relative, expected in report["provenance"]["protected_sha256"].items():
        assert digest(ROOT / relative) == expected
    bundles = {}
    for name, expected in report["checkpoint_sha256"].items():
        path = ROOT / "artifacts/role_values_v2" / name
        assert digest(path) == expected
        artifact = joblib.load(path)
        assert artifact["model_id"] == report["model_id"]
        bundles[name.removesuffix(".joblib")] = artifact["bundle"]
    samples_seen, phase_counts = set(), {}
    with (ROOT / "reports/role_value_samples.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = row["transfermarkt_id"], row["target_date"]
            assert key not in samples_seen
            samples_seen.add(key)
            origin, target = date.fromisoformat(row["origin_date"]), date.fromisoformat(row["target_date"])
            assert (target - origin).days == config["horizon_days"]
            assert row["origin_date"] < row["target_valuation_date"] <= row["target_date"]
            assert row["latest_statistics_available_at"] <= row["origin_date"]
            assert row["target_date"] in config[row["phase"] + "_target_dates"]
            if row["baseline_eur"]:
                assert row["baseline_date"] <= row["origin_date"] and int(row["baseline_eur"]) > 0
            phase_counts[row["phase"]] = phase_counts.get(row["phase"], 0) + 1
    assert phase_counts == {phase: counts["rows"] for phase, counts in report["phase_counts"].items()}
    for family, modes in report["families"].items():
        for mode, result in modes.items():
            selected = min(enumerate(result["selection_candidates"]), key=lambda pair: (pair[1]["mae_eur"], pair[0]))[1]["candidate"]
            assert result["selected_candidate"] == selected
            if family == "DF":
                assert not any(any(word in key for word in ("goals", "assists", "shots")) for key in result["feature_names"])
    data = load_data(ROOT, config)
    current = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
    shipped = json.loads((ROOT / "apps/web/saha-analitik/dist/data/players_2026_2027.json").read_text(encoding="utf-8"))
    by_profile = {row["profile_id"]: row for row in shipped}
    raw = json.loads((ROOT / "data/processed/player_values_v2.json").read_text(encoding="utf-8"))["by_profile"]
    origin = (date.fromisoformat(config["as_of"]) - timedelta(days=config["horizon_days"])).isoformat()
    checked = 0
    for row in player_seasons(current):
        link = match_identity(row, data["identity_index"])
        sample = input_at(row, origin, config["as_of"], data["timelines"].get(row["player_id"], []), link, data["histories"], config)
        mode = "delta" if sample["baseline_eur"] is not None else "level"
        bundle = bundles[f"{sample['family']}_{mode}"]
        prediction = float(predict_log(bundle, [sample])[0])
        if not sample["history"] and sample["baseline_eur"]:
            prediction = math.log1p(sample["baseline_eur"])
        expected = rounded_eur(math.expm1(prediction))
        for identity in row["profile_ids"]:
            displayed = by_profile[identity]["market_value"]
            forecast = displayed.get("experimental_estimate", displayed)
            raw_forecast = raw[identity].get("experimental_estimate", raw[identity])
            assert forecast["model_id"] == report["model_id"] and forecast["method_version"] == "role-value-v2"
            assert expected == forecast["value_eur"] == raw_forecast["value_eur"]
            assert forecast["lower_eur"] <= expected <= forecast["upper_eur"]
            assert all(when <= origin for when in forecast["statistics_available_at"])
            assert forecast["known_price_date"] is None or forecast["known_price_date"] <= origin
            if displayed["kind"] == "dated_source_reference":
                assert displayed["value_eur"] == displayed["archive_value_eur"] and displayed["is_verified_current"] is False
            checked += 1
    assert checked == len(current) == 2210
    result = {"model_id": report["model_id"], "temporal_rows_checked": len(samples_seen), "current_checkpoint_to_web_profiles": checked,
              "phase_counts_checked": phase_counts, "defender_goal_assist_shot_features_absent": True,
              "frozen_v1_and_squad_unchanged": True, "rebuild_identical": reproducible}
    write_json(ROOT / "reports/role_value_validation.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        main()
