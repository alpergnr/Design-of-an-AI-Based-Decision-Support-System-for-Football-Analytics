"""Check trained artifacts against exported vectors; optionally rerun the frozen experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import joblib
import numpy as np
from football_dss.profiles import feature_matrix


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot():
    report = read(ROOT / "reports/profile_experiment.json")
    return {"model_id": report["model_id"], "files": {item["path"]: item["sha256"] for item in report["web_seasons"]},
            "metrics": {family: {key: summary[key] for key in ("selected_algorithm", "k", "validation_silhouette", "evaluation_silhouette", "bootstrap_ari_mean")} for family, summary in report["families"].items()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    before = snapshot()
    if args.rebuild:
        subprocess.run([sys.executable, str(ROOT / "scripts/train_profiles.py")], cwd=ROOT, check=True)
        if before != snapshot():
            raise AssertionError("Frozen rerun changed model identity, vector hashes or evaluation values")
    report = read(ROOT / "reports/profile_experiment.json")
    manifest = read(ROOT / "apps/web/saha-analitik/dist/data/model_manifest.json")
    if report["model_id"] != manifest["model_id"]:
        raise AssertionError("Report and web model IDs differ")
    connection = sqlite3.connect((ROOT / "data/processed/football.sqlite").as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    checked = 0
    try:
        models = {family: joblib.load(ROOT / f"artifacts/profiles/{family}.joblib") for family in report["families"]}
        for file in manifest["seasons"]:
            path = ROOT / "apps/web/saha-analitik/dist" / file["path"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != file["sha256"]:
                raise AssertionError("Web vector file hash mismatch")
            profiles = read(path)["profiles"]
            for family, artifact in models.items():
                profile_id = next(key for key, value in profiles.items() if value["family"] == family)
                row = dict(connection.execute("SELECT * FROM player_seasons WHERE profile_id=?", (profile_id,)).fetchone())
                z = artifact["preprocessing"].transform(feature_matrix([row], artifact["config"]["features"]))
                expected = profiles[profile_id]
                np.testing.assert_allclose(z[0], expected["z"], atol=5.1e-8, rtol=0)
                if artifact["model_id"] != manifest["model_id"] or int(artifact["estimator"].predict(z)[0]) != expected["cluster"]:
                    raise AssertionError("Trained artifact and web cluster assignment differ")
                checked += 1
    finally:
        connection.close()
    print(f"Verified {checked} source-to-model-to-web examples across 8 seasons and 3 families")
    if args.rebuild:
        print("Frozen rerun: identical model ID, 8 vector hashes and selected validation/evaluation/stability values")


if __name__ == "__main__":
    main()
