import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.conformal import conformal_quantile, interval_scores


class ConformalQuantileTests(unittest.TestCase):
    def test_finite_sample_rank(self):
        scores = np.arange(1, 20, dtype=float)  # n = 19 -> rank ceil(20 * 0.9) = 18
        self.assertEqual(conformal_quantile(scores, 0.1), 18.0)

    def test_too_few_scores_give_infinite_radius(self):
        self.assertEqual(conformal_quantile([1.0, 2.0], 0.1), float("inf"))

    def test_marginal_coverage_on_exchangeable_data(self):
        rng = np.random.default_rng(0)
        hits = []
        for _ in range(300):
            calibration, test = np.abs(rng.standard_t(3, 200)), np.abs(rng.standard_t(3, 50))
            radius = conformal_quantile(calibration, 0.1)
            hits.append(np.mean(test <= radius))
        self.assertGreaterEqual(np.mean(hits), 0.895)
        self.assertLessEqual(np.mean(hits), 0.92)

    def test_rejects_non_finite_scores(self):
        with self.assertRaises(ValueError):
            conformal_quantile([1.0, float("nan")], 0.1)


class IntervalScoreTests(unittest.TestCase):
    def test_winkler_penalty(self):
        rows = [{"target_eur": math.expm1(1.0)}, {"target_eur": math.expm1(3.0)}]
        f = np.array([1.0, 1.0]); low = np.array([0.5, 0.5]); high = np.array([1.5, 1.5])
        scores = interval_scores(rows, f, low, high, 0.1)
        self.assertAlmostEqual(scores["coverage"], 0.5)
        # second row misses by 1.5 on log scale: width 1 + (2/0.1) * 1.5 = 31
        self.assertAlmostEqual(scores["mean_interval_score_log"], (1 + 31) / 2)


class ConformalReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "reports/conformal_experiment.json"
        if not path.exists():
            raise unittest.SkipTest("conformal experiment has not been run")
        cls.report = json.loads(path.read_text(encoding="utf-8"))
        cls.config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))

    def test_backtest_uses_only_calibration_dates(self):
        backtest = self.report["backtest"]
        dates = set(backtest["calibrate_dates"]) | set(backtest["score_dates"])
        self.assertTrue(dates <= set(self.config["calibration_target_dates"]))
        self.assertLess(max(backtest["calibrate_dates"]), min(backtest["score_dates"]))
        self.assertLess(max(self.config["calibration_target_dates"]), min(self.config["evaluation_target_dates"]))

    def test_choice_follows_declared_rule(self):
        results = self.report["backtest"]["results"]
        eligible = [name for name, value in results.items() if value["pooled"]["coverage"] >= 0.88]
        self.assertEqual(sorted(eligible), sorted(self.report["eligible"]))
        best = min(eligible, key=lambda name: results[name]["pooled"]["mean_interval_score_log"])
        self.assertEqual(best, self.report["chosen"])

    def test_same_test_rows_as_point_model(self):
        rows = {name: value["pooled"]["rows"] for name, value in self.report["final_test"].items()}
        self.assertEqual(set(rows.values()), {4335})

    def test_current_intervals_contain_point_and_are_labelled(self):
        values = json.loads((ROOT / "data/processed/player_values_v2.json").read_text(encoding="utf-8"))
        self.assertEqual(values["interval_policy"]["interval_id"], self.report["interval_id"])
        checked = 0
        for value in values["by_profile"].values():
            model = value.get("experimental_estimate", value)
            if model.get("kind") != "model_estimate":
                continue
            self.assertIn(model["interval_method"], ("cqr", "split", "normalized", "mondrian"))
            self.assertLessEqual(model["lower_eur"], model["value_eur"])
            self.assertGreaterEqual(model["upper_eur"], model["value_eur"])
            if model["interval_method"] != "split":
                self.assertEqual(model["prediction_mode"], "delta")
            checked += 1
        self.assertGreater(checked, 2000)


if __name__ == "__main__":
    unittest.main()
