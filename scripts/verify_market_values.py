"""Check source dates, checkpoint-to-web predictions and unchanged frozen artifacts."""
from datetime import date
import argparse
import csv
import json
import math
from pathlib import Path
import sys
import subprocess

import joblib
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_values import aggregate_players, rounded_eur
from football_dss.valuations import digest, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    arguments = parser.parse_args()
    rebuild_identical = None
    if arguments.rebuild:
        paths = ["data/processed/current_player_seasons.json", "data/processed/player_display_values.json", "reports/market_value_experiment.json",
                 "artifacts/market_values/production.joblib", "artifacts/market_values/evaluation.joblib", "apps/web/saha-analitik/dist/data/manifest.json"]
        before = {path: digest(ROOT / path) for path in paths}
        for script in ("build_current_data.py", "train_market_values.py", "export_web_data.py"):
            subprocess.run([sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        rebuild_identical = all(digest(ROOT / path) == value for path, value in before.items())
        assert rebuild_identical, "Frozen rebuild changed one of the data/model outputs"
    report = json.loads((ROOT / "reports/market_value_experiment.json").read_text(encoding="utf-8"))
    model_id = report["model_id"]
    for name, expected in report["checkpoint_sha256"].items():
        assert digest(ROOT / "artifacts/market_values" / name) == expected
    artifact = joblib.load(ROOT / "artifacts/market_values/production.joblib")
    assert artifact["model_id"] == model_id
    current = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))
    players = aggregate_players(current["profiles"])
    shipped = current["profiles"]
    raw_values = json.loads((ROOT / "data/processed/player_display_values.json").read_text(encoding="utf-8"))["by_profile"]
    by_profile = {row["profile_id"]: row for row in shipped}
    assert len(by_profile) == 2210 and len(players) == 2190
    sample = players[::max(1, len(players) // 16)][:16] + [row for row in players if row["birth_year"] is None]
    predictions = artifact["estimator"].predict(artifact["features"].transform(sample))
    verified = 0
    for row, prediction in zip(sample, predictions, strict=True):
        expected = rounded_eur(math.expm1(max(0, float(prediction))))
        for profile_id in row["profile_ids"]:
            displayed = raw_values[profile_id]
            value = displayed.get("experimental_estimate", displayed)
            if displayed["kind"] == "dated_source_reference":
                assert displayed["value_eur"] == value["archive_value_eur"]
                assert displayed["valuation_date"] == value["archive_valuation_date"]
                assert displayed["is_verified_current"] is False
            if value["kind"] == "model_estimate":
                assert value["value_eur"] == expected and value["model_id"] == model_id
                assert value["lower_eur"] <= expected <= value["upper_eur"]
                assert value["is_verified_current"] is False
                verified += 1
    labels = set()
    with (ROOT / "reports/market_value_labels.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = row["transfermarkt_id"], row["season"]
            assert key not in labels
            labels.add(key)
            age = (date.fromisoformat(row["target_as_of"]) - date.fromisoformat(row["target_date"])).days
            assert 0 <= age <= report["config"]["maximum_label_age_days"] and int(row["target_eur"]) > 0
    assert len(labels) == report["labelled_rows"]
    frozen = json.loads((ROOT / "reports/kaggle_player_scores_audit.json").read_text(encoding="utf-8"))["provenance"]["preserved_artifacts_sha256"]
    assert all(digest(ROOT / path) == expected for path, expected in frozen.items())
    assert digest(ROOT / "src/football_dss/market_values.py") == report["provenance"]["code_sha256"]
    result = {"model_id": model_id, "checkpoint_to_web_vectors_verified": verified, "labels_date_and_identity_checks": len(labels),
              "scope": "frozen_v1_processed_values_only; verify_role_values.py_checks_current_web",
              "current_profiles": len(shipped), "current_provisional_players": len(players), "frozen_artifacts_unchanged": True,
              "rebuild_identical": rebuild_identical}
    write_json(ROOT / "reports/market_value_validation.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        main()
