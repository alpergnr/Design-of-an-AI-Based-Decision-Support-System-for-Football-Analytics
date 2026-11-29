import importlib.util
import itertools
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.valuations import cost_at_date, match_identity, name_birth_index, preference_score, select_valuations
HAS_MODELS = all(importlib.util.find_spec(package) is not None for package in ("numpy", "scipy"))
if HAS_MODELS:
    import numpy as np
    from football_dss.squad import greedy_assignment, solve_assignment, validate_parameters, verify_selection


def candidate(identity, cost, scores, **updates):
    return {"profile_id": str(identity), "player_id": str(identity), "transfermarkt_id": identity,
            "cost_eur": cost * 1_000_000, "scores": scores, "position_families": list(scores), **updates}


class MatchingTests(unittest.TestCase):
    def test_only_unique_accent_preserving_name_and_birth_links(self):
        players = [{"player_id": "1", "name": "José Test", "date_of_birth": "1990-01-01"}]
        index = name_birth_index(players)
        row = {"player_name": "JOSÉ TEST", "birth_year": 1990}
        self.assertEqual(match_identity(row, index)["transfermarkt_id"], 1)
        self.assertEqual(match_identity({**row, "player_name": "Jose Test"}, index)["status"], "unmatched_exact")
        self.assertEqual(match_identity({**row, "birth_year": None}, index)["status"], "missing_birth")
        index = name_birth_index(players + [{**players[0], "player_id": "2"}])
        self.assertEqual(match_identity(row, index)["status"], "ambiguous_exact")

    def test_latest_asof_ignores_future_and_rejects_stale(self):
        rows = [{"player_id": "1", "date": when, "market_value_in_eur": value} for when, value in (("2024-08-01", "100"), ("2025-06-01", "200"), ("2025-08-01", "999"))]
        values = select_valuations(rows, "2025-07-01")
        self.assertEqual(values[1]["value_eur"], 200)
        self.assertEqual(cost_at_date(values[1], "2025-07-01", 365)[1], "usable")
        self.assertEqual(cost_at_date(values[1], "2026-07-01", 365)[1], "stale_valuation")

    def test_conflicting_or_zero_latest_value_is_not_replaced_with_old_positive(self):
        rows = [{"player_id": "1", "date": "2025-06-01", "market_value_in_eur": "100"}, {"player_id": "1", "date": "2025-06-01", "market_value_in_eur": "200"}]
        self.assertEqual(cost_at_date(select_valuations(rows, "2025-07-01")[1], "2025-07-01", 365)[1], "conflicting_latest_valuation")
        rows += [{"player_id": "1", "date": "2025-06-15", "market_value_in_eur": "0"}]
        self.assertEqual(cost_at_date(select_valuations(rows, "2025-07-01")[1], "2025-07-01", 365)[1], "missing_or_zero_latest_valuation")

    def test_weighted_reference_ties_and_negative_direction(self):
        config = {"score_weights": {"DF": [{"field": "x", "denominator": "minutes", "weight": 1, "direction": 1}]}}
        reference = {"DF": [[0, 1, 1, 2]]}
        self.assertEqual(preference_score({"x": 2, "minutes": 180}, "DF", reference, config)[0], 50)
        config["score_weights"]["DF"][0]["direction"] = -1
        self.assertEqual(preference_score({"x": 4, "minutes": 180}, "DF", reference, config)[0], 12.5)
        self.assertIsNone(preference_score({"x": None, "minutes": 180}, "DF", reference, config)[0])


@unittest.skipUnless(HAS_MODELS, "Use the model environment for optimization tests")
class OptimizationTests(unittest.TestCase):
    def test_milp_matches_exhaustive_assignments_under_same_constraints(self):
        players = [candidate(1, 5, {"GK": 60}), candidate(2, 10, {"GK": 90}), candidate(3, 5, {"DF": 50}), candidate(4, 10, {"DF": 95}), candidate(5, 5, {"FW": 40}), candidate(6, 15, {"FW": 100})]
        slots = {"GK": 1, "DF": 1, "FW": 1}
        brute = max(sum(player["scores"][role] for role, player in zip(slots, choice)) for choice in itertools.product(*[[player for player in players if role in player["scores"]] for role in slots]) if sum(player["cost_eur"] for player in choice) <= 25_000_000)
        result = solve_assignment(players, slots, 25_000_000)
        self.assertEqual(result["status"], "optimal")
        self.assertEqual(result["total_score"], brute)
        self.assertEqual(brute, 225)
        self.assertEqual(verify_selection(result["selected"], slots, 25_000_000)["role_counts"], slots)

    def test_multirole_player_cannot_fill_two_slots(self):
        players = [candidate(1, 3, {"MF": 100, "FW": 100}), candidate(2, 1, {"MF": 20}), candidate(3, 1, {"FW": 30})]
        result = solve_assignment(players, {"MF": 1, "FW": 1}, 4_000_000)
        self.assertEqual(result["total_score"], 130)
        self.assertEqual(len({player["player_id"] for player in result["selected"]}), 2)

    def test_both_external_and_local_identity_uniqueness_are_enforced(self):
        for changes in ({"transfermarkt_id": 1}, {"player_id": "1"}):
            players = [candidate(1, 1, {"GK": 100}), candidate(2, 1, {"DF": 100}, **changes), candidate(3, 2, {"GK": 10}), candidate(4, 2, {"DF": 20})]
            result = solve_assignment(players, {"GK": 1, "DF": 1}, 4_000_000)
            self.assertEqual(result["total_score"], 120)

    def test_infeasible_and_minimum_cost_cases(self):
        players = [candidate(1, 2, {"GK": 50}), candidate(2, 1, {"GK": 30})]
        self.assertEqual(solve_assignment(players, {"GK": 1}, 0)["status"], "infeasible")
        self.assertEqual(solve_assignment(players, {"DF": 1}, 5_000_000)["status"], "infeasible")
        self.assertEqual(solve_assignment(players, {"GK": 1}, objective="cost")["total_cost_eur"], 1_000_000)

    def test_time_limit_incumbent_is_never_called_optimal(self):
        players = [candidate(1, 1, {"DF": 50})]
        with patch("football_dss.squad.milp", return_value=SimpleNamespace(status=1, x=np.array([1.0]), mip_gap=.4)):
            self.assertEqual(solve_assignment(players, {"DF": 1}, 2_000_000)["status"], "limit_feasible")
        with patch("football_dss.squad.milp", return_value=SimpleNamespace(status=1, x=None, mip_gap=None)):
            self.assertEqual(solve_assignment(players, {"DF": 1}, 2_000_000)["status"], "limit_no_solution")
        with patch("football_dss.squad.milp", return_value=SimpleNamespace(status=0, x=np.array([.5]), mip_gap=0)):
            self.assertEqual(solve_assignment(players, {"DF": 1}, 2_000_000)["status"], "invalid_solution")

    def test_greedy_failure_does_not_claim_global_infeasibility(self):
        players = [candidate(1, 1, {"GK": 100, "DF": 100}), candidate(2, 2, {"GK": 10})]
        greedy = greedy_assignment(players, {"GK": 1, "DF": 1}, 3_000_000, ["GK", "DF"])
        self.assertEqual(greedy["status"], "incomplete")
        self.assertEqual(solve_assignment(players, {"GK": 1, "DF": 1}, 3_000_000)["status"], "optimal")

    def test_invalid_request_parameters_and_stale_pool_are_rejected(self):
        pool = {"pool_version": "v1", "config": {"default_formation": "4-3-3", "formations": {"4-3-3": {}}}, "coverage": {"by_league": {"La Liga": 2}}}
        for payload in ({"budget_eur": True}, {"budget_eur": float("nan")}, {"budget_eur": -1}, {"budget_eur": .5}, {"formation": "bad"}, {"league": "bad"}, {"minimum_minutes": 0}, {"pool_version": "stale"}, {"command": "bad"}):
            with self.assertRaises(ValueError):
                validate_parameters(payload, pool)


if __name__ == "__main__":
    unittest.main()
