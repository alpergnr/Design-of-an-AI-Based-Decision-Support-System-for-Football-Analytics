import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
HAS_MODELS = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))
if HAS_MODELS:
    import numpy as np
    from football_dss.market_values import value_history
    from football_dss.role_value_data import input_at, season_history
    from football_dss.role_value_model import RoleFeatures, choose_and_fit


def period(season="2023/2024", **updates):
    return {"player_id": "p1", "season": season, "available_at": f"{int(season[:4]) + 1}-07-01", "core_quality_ok": True,
            "reported_primary_position": "DF", "league": "La Liga", "minutes": 1800, "appearances": 20,
            "tackles_won": 20, "tackles": 30, "interceptions": 25, "clearances": 90, "progressive_passes": 60, "pass_completion_pct": 85,
            "goals": 2, "assists": 1, "shots": 10, **updates}


def sample(**updates):
    return {"player_id": "p1", "player_name": "Test", "birth_year": 2000, "age_reported": 24, "family": "DF", "league": "La Liga",
            "origin_date": "2024-07-26", "target_date": "2024-10-24", "target_eur": 2000, "baseline_eur": 1000,
            "baseline_age_days": 30, "older_eur": 800, "history": [period(), period("2022/2023")], **updates}


@unittest.skipUnless(HAS_MODELS, "Use the model environment")
class RoleValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))

    def test_defender_predictions_cannot_depend_on_goals_assists_or_shots(self):
        row = sample()
        feature = RoleFeatures("DF", self.config, price=True, performance=True).fit([row])
        altered = sample(history=[{**p, "goals": 9999, "assists": 9999, "shots": 9999} for p in row["history"]])
        np.testing.assert_allclose(feature.transform([row]), feature.transform([altered]))
        self.assertFalse(any(any(word in name for word in ("goals", "assists", "shots")) for name in feature.feature_names))

    def test_target_price_and_target_date_are_not_model_features(self):
        row = sample()
        feature = RoleFeatures("DF", self.config, price=True, performance=True).fit([row])
        altered = {**row, "target_eur": 999999999, "target_date": "2099-12-31"}
        np.testing.assert_allclose(feature.transform([row]), feature.transform([altered]))

    def test_season_after_decision_date_is_excluded(self):
        history = season_history([period(), period("2024/2025")], "2025-01-01")
        self.assertEqual([p["season"] for p in history], ["2023/2024"])

    def test_lagged_price_does_not_read_target_window_value(self):
        history = value_history([{"player_id": "1", "date": when, "market_value_in_eur": value} for when, value in (("2024-06-01", "1000"), ("2024-10-01", "999999"))])
        row = {**period(), "player_name": "Test", "birth_year": 2000, "age_reported": 24}
        result = input_at(row, "2024-07-26", "2024-10-24", [period()], {"transfermarkt_id": 1}, history, self.config)
        self.assertEqual(result["baseline_eur"], 1000)
        self.assertEqual(result["baseline_date"], "2024-06-01")

    def test_level_model_does_not_use_baseline_price(self):
        row = sample()
        feature = RoleFeatures("DF", self.config, price=False, performance=True).fit([row])
        np.testing.assert_allclose(feature.transform([row]), feature.transform([{**row, "baseline_eur": 1e9, "older_eur": 1e9}]))

    def test_missing_role_metric_is_not_an_observed_zero(self):
        row = sample()
        feature = RoleFeatures("DF", self.config, price=True, performance=True).fit([row])
        missing = sample(history=[{**p, "clearances": None} for p in row["history"]])
        zeros = sample(history=[{**p, "clearances": 0} for p in row["history"]])
        self.assertFalse(np.array_equal(feature.transform([missing]), feature.transform([zeros])))

    def test_percentage_is_not_converted_to_per90(self):
        row = sample()
        feature = RoleFeatures("DF", self.config).fit([row])
        self.assertEqual(feature.metric(period(), {"field": "pass_completion_pct", "denominator": None}), .85)

    def test_calibration_and_final_rows_never_enter_fitting(self):
        phases = [[sample(player_id=f"{name}{i}", target_eur=1000) for i in range(size)] for name, size in (("train", 5), ("select", 30), ("cal", 30), ("test", 30))]
        fake = {"family": "DF", "mode": "delta", "candidate": "persistence", "features": SimpleNamespace(feature_names=[], unavailable_training_features=[]), "estimator": None, "constant": 0., "bounds": None}
        config = {**self.config, "delta_candidates": ["persistence"], "minimum_training_rows_per_family": 1}
        with patch("football_dss.role_value_model.fit_bundle", return_value=dict(fake)) as fitted:
            choose_and_fit(*phases, "DF", config, "delta")
        fitted_ids = {row["player_id"] for call in fitted.call_args_list for row in call.args[0]}
        self.assertFalse(any(identity.startswith(("cal", "test")) for identity in fitted_ids))
        self.assertTrue(any(identity.startswith("select") for identity in fitted_ids))

    def test_temporal_phases_are_disjoint_and_ordered(self):
        phases = [self.config[name + "_target_dates"] for name in ("training", "selection", "calibration", "evaluation")]
        self.assertTrue(all(max(a) < min(b) for a, b in zip(phases, phases[1:])))


if __name__ == "__main__":
    unittest.main()
