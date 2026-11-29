"""Value-model guards: exposure, dates, calibration and serving coverage."""
import io
import importlib.util
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HAS_MODELS = all(importlib.util.find_spec(name) is not None for name in ("numpy", "sklearn"))
if HAS_MODELS:
    import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
if HAS_MODELS:
    from football_dss.market_values import ValueFeatures, aggregate_players, estimate_display, finite_sample_radius, history_at, load_verified_values, value_history


def row(identity="1", **changes):
    return {"player_id": identity, "profile_id": identity, "player_name": "A", "birth_year": 2000, "age_reported": 24,
            "season": "2024/2025", "identity_status": "provisional_name_birth", "league": "La Liga", "reported_primary_position": "MF",
            "minutes": 900, "appearances": 10, "goals": 1, "assists": 1, "shots": 10, "tackles_won": 10,
            "interceptions": 10, "saves": None, "goals_against": None, "core_quality_ok": True, **changes}


@unittest.skipUnless(HAS_MODELS, "Use the model environment for value tests")
class ValueTests(unittest.TestCase):
    def test_player_label_aggregates_leagues_without_partial_or_duplicate_totals(self):
        result = aggregate_players([row(), row(profile_id="2", league="Serie A", minutes=90, appearances=1, shots=None)])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["minutes"], 990)
        self.assertEqual(result[0]["goals"], 2)
        self.assertIsNone(result[0]["shots"])
        self.assertEqual(result[0]["league"], "La Liga")

    def test_finite_sample_interval_uses_ceiling_rank_and_rejects_tiny_calibration(self):
        self.assertEqual(finite_sample_radius(range(10), .2), 8)
        with self.assertRaises(ValueError):
            finite_sample_radius([.1], .1)

    def test_latest_zero_is_not_replaced_with_old_price_and_future_is_excluded(self):
        history = value_history([{"player_id": "1", "date": d, "market_value_in_eur": v} for d, v in (("2025-01-01", "100"), ("2025-06-01", "0"), ("2026-01-01", "500"))])
        self.assertEqual(history_at(history, 1, "2025-07-01")["value_eur"], 0)
        self.assertIsNone(history_at(history, 1, "2024-01-01"))

    def test_verified_value_requires_nonfuture_recent_source_observation(self):
        header = "transfermarkt_id,value_eur,valuation_date,observed_at,source_url\n"
        for content, expected_count in (("1,1000,2026-06-01,2026-10-24,https://example.org/p/1\n", 1), ("1,1000,2026-06-01,2026-10-01,https://example.org/p/1\n", 0)):
            with patch.object(Path, "exists", return_value=True), patch.object(Path, "open", return_value=io.StringIO(header + content)):
                self.assertEqual(len(load_verified_values(Path("unused"), "2026-10-24", 7)), expected_count)
        for content in ("1,0,2026-06-01,2026-10-24,https://example.org/p/1\n", "1,1000,2026-10-25,2026-10-24,https://example.org/p/1\n", "1,1000,2026-06-01,2026-10-25,https://example.org/p/1\n"):
            with patch.object(Path, "exists", return_value=True), patch.object(Path, "open", return_value=io.StringIO(header + content)), self.assertRaises(ValueError):
                load_verified_values(Path("unused"), "2026-10-24", 7)

    def test_unmatched_low_information_player_still_has_explicit_estimate(self):
        value = estimate_display(math.log1p(1000), 1.0, row(birth_year=None, minutes=1), "test-model", "2026-10-24")
        self.assertEqual(value["kind"], "model_estimate")
        self.assertLessEqual(value["lower_eur"], value["value_eur"])
        self.assertLessEqual(value["value_eur"], value["upper_eur"])
        self.assertFalse(value["is_verified_current"])
        self.assertIn("missing_birth_year", value["warnings"])

    def test_fitting_priors_are_not_changed_by_current_rows_or_total_exposure(self):
        rows = [row("1"), row("2", minutes=1800, appearances=20, goals=2, shots=20)]
        # Use shared outfield fields for the tiny fixture.
        feature = ValueFeatures(["goals", "shots"], 450).fit(rows)
        first = feature.transform([rows[0]])
        second = feature.transform([rows[1]])
        np.testing.assert_allclose(first, second)
        before = json.dumps(feature.priors, sort_keys=True)
        feature.transform([row("3", goals=999, birth_year=None)])
        self.assertEqual(json.dumps(feature.priors, sort_keys=True), before)


if __name__ == "__main__":
    unittest.main()
