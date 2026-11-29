"""Numerical and leakage checks for the optional model environment."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
AVAILABLE = all(importlib.util.find_spec(package) is not None for package in ("numpy", "sklearn", "scipy"))
if AVAILABLE:
    import numpy as np
    from football_dss.profiles import (StylePreprocessor, bootstrap_indices, eligible_rows, feature_matrix,
                                      fit_checked, select_candidate, validate_protocol)


@unittest.skipUnless(AVAILABLE, "Use .venv-models to run model tests")
class ProfileTests(unittest.TestCase):
    def test_counts_are_per90_but_percentages_are_not(self):
        features = [{"key": "shots", "per90": True}, {"key": "pass_completion_pct", "per90": False}]
        row = {"profile_id": "p", "minutes": 180, "shots": 4, "pass_completion_pct": 80}
        np.testing.assert_array_equal(feature_matrix([row], features), [[2, 80]])
        with self.assertRaises(ValueError):
            feature_matrix([{**row, "minutes": 0}], features)

    def test_evaluation_cannot_change_preprocessing_parameters(self):
        features = [{"key": "shots", "per90": True}, {"key": "pass_completion_pct", "per90": False}]
        pre = StylePreprocessor(features).fit(np.array([[0, 60], [1, 70], [2, 80], [3, 90.0]]))
        before = copy.deepcopy(pre.metadata())
        pre.transform(np.array([[1000000, 100], [np.nan, np.nan]]))
        self.assertEqual(before, pre.metadata())
        self.assertEqual(pre.training_rows, 4)

    def test_missing_imputed_from_training_and_zero_is_observed(self):
        features = [{"key": "shots", "per90": True}]
        pre = StylePreprocessor(features, (0, 1)).fit(np.array([[0.0], [1.0], [3.0]]))
        transformed = pre.transform(np.array([[np.nan], [1.0], [0.0]]))
        self.assertAlmostEqual(transformed[0, 0], transformed[1, 0])
        self.assertNotEqual(transformed[0, 0], transformed[2, 0])

    def test_quality_minutes_family_and_missing_rules(self):
        config = {"minimum_minutes": 600, "families": ["DF", "MF", "FW"], "features": [{"key": "a"}, {"key": "b"}], "preprocessing": {"max_missing_features": 1}}
        base = {"core_quality_ok": 1, "minutes": 600, "reported_primary_position": "MF", "a": 0, "b": 1}
        rows = [base, {**base, "core_quality_ok": 0}, {**base, "minutes": 599}, {**base, "reported_primary_position": "GK"}, {**base, "a": None, "b": None}]
        accepted, reasons = eligible_rows(rows, config)
        self.assertEqual(accepted, [base])
        self.assertEqual(sum(reasons.values()), 4)

    def test_season_order_and_forbidden_inputs(self):
        config = {"training_seasons": ["2021/2022"], "validation_season": "2022/2023", "evaluation_season": "2023/2024", "refit_after_validation": False, "features": [{"key": "shots"}]}
        validate_protocol(config)
        for update in ({"training_seasons": ["2022/2023"]}, {"evaluation_season": "2021/2022"}, {"features": [{"key": "player_name"}]}, {"refit_after_validation": True}):
            with self.assertRaises(ValueError):
                validate_protocol({**config, **update})

    def test_model_selection_ignores_final_evaluation(self):
        choices = [
            {"algorithm": "kmeans", "k": 2, "eligible": True, "validation_silhouette": .3, "evaluation_silhouette": -.5},
            {"algorithm": "gmm_diag", "k": 3, "eligible": True, "validation_silhouette": .2, "evaluation_silhouette": .9},
            {"algorithm": "kmeans", "k": 4, "eligible": False, "validation_silhouette": .8}]
        self.assertEqual(select_candidate(choices)["k"], 2)
        choices[0]["evaluation_silhouette"] = 1
        self.assertEqual(select_candidate(choices)["k"], 2)

    def test_bootstrap_keeps_all_rows_of_sampled_players_together(self):
        identities = ["a", "a", "a", "b", "b", "c"]
        indices = bootstrap_indices(identities, np.random.default_rng(7))
        counts = {index: int(np.sum(indices == index)) for index in range(6)}
        self.assertEqual(counts[0], counts[1])
        self.assertEqual(counts[1], counts[2])
        self.assertEqual(counts[3], counts[4])

    def test_real_estimators_recover_separated_groups(self):
        from sklearn.metrics import adjusted_rand_score
        from threadpoolctl import threadpool_limits
        rng = np.random.default_rng(42)
        x = np.concatenate([rng.normal(-4, .2, (40, 3)), rng.normal(4, .2, (40, 3))])
        expected = np.repeat([0, 1], 40)
        config = {"kmeans_n_init": 3, "gmm_n_init": 2}
        with threadpool_limits(limits=1):
            for algorithm in ("kmeans", "gmm_diag"):
                model, converged = fit_checked(algorithm, 2, config, x, 42)
                self.assertTrue(converged)
                self.assertGreater(adjusted_rand_score(expected, model.predict(x)), .99)


if __name__ == "__main__":
    unittest.main()
