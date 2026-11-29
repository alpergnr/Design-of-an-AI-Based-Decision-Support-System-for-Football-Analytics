from itertools import combinations, product
import json
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.squad_robust import FORMATIONS, SLOT_ROLES, slot_score, solve, worst_case_cost
from football_dss.subrole_scores import SubroleScorer, mid_percentile


def candidate(i, role, cost, deviation, score, side=None):
    return {"profile_id": f"p{i:03d}", "player_id": f"local{i}", "transfermarkt_id": i, "player_name": f"P{i}",
            "subrole": role, "side": side, "score": score, "cost_eur": cost, "deviation_eur": deviation}


def brute_force(candidates, slots, budget, gamma):
    best = None
    slot_list = [slot for slot, count in slots.items() for _ in range(count)]
    for chosen in combinations(range(len(candidates)), len(slot_list)):
        players = [candidates[i] for i in chosen]
        for assignment in set(product(*[[s for s in slots if slot_score(p, s) is not None] for p in players])):
            if sorted(assignment) != sorted(slot_list):
                continue
            selected = [{**p, "slot": s, "slot_score": slot_score(p, s)} for p, s in zip(players, assignment)]
            if worst_case_cost(selected, gamma) > budget:
                continue
            total = sum(item["slot_score"] for item in selected)
            best = total if best is None or total > best else best
    return best


class RobustSquadTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(7)
        self.slots = {"GK": 1, "CB": 1, "ST": 1}
        self.pool = [candidate(i, role, rng.randint(1, 9) * 1_000_000, rng.randint(0, 5) * 1_000_000, rng.uniform(40, 95))
                     for i, role in enumerate(["GK", "GK", "GK", "CB", "CB", "CB", "CB", "ST", "ST", "ST"])]

    def test_matches_brute_force_for_several_gammas_and_budgets(self):
        for gamma in (0, 1, 2, 3):
            for budget in (8_000_000, 14_000_000, 20_000_000):
                result = solve(self.pool, self.slots, budget, gamma=gamma)
                expected = brute_force(self.pool, self.slots, budget, gamma)
                if expected is None:
                    self.assertEqual(result["status"], "infeasible")
                else:
                    self.assertEqual(result["status"], "optimal")
                    self.assertAlmostEqual(result["total_score"], expected, places=5)
                    self.assertLessEqual(result["worst_case_cost_eur"], budget)

    def test_score_is_monotone_non_increasing_in_gamma(self):
        scores = [solve(self.pool, self.slots, 16_000_000, gamma=g).get("total_score", float("-inf")) for g in range(4)]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_box_gamma_uses_every_upper_cost(self):
        result = solve(self.pool, self.slots, 20_000_000, gamma=3)
        self.assertEqual(result["worst_case_cost_eur"], result["upper_cost_eur"])

    def test_worst_case_cost_takes_largest_deviations(self):
        items = [{"cost_eur": 1, "deviation_eur": d} for d in (5, 1, 3)]
        self.assertEqual(worst_case_cost(items, 0), 3)
        self.assertEqual(worst_case_cost(items, 2), 3 + 5 + 3)
        self.assertEqual(worst_case_cost(items, 1.5), 3 + 5 + 1.5)

    def test_side_and_role_eligibility(self):
        left = candidate(1, "FB", 1, 0, 80, side="L")
        unknown = candidate(2, "FB", 1, 0, 80)
        self.assertIsNotNone(slot_score(left, "LB"))
        self.assertIsNone(slot_score(left, "RB"))
        self.assertIsNotNone(slot_score(unknown, "RB"))
        self.assertIsNone(slot_score(candidate(3, "ST", 1, 0, 80), "CB"))
        self.assertAlmostEqual(slot_score(candidate(4, "AM", 1, 0, 80), "CM"), 80 * 0.85)

    def test_formations_have_eleven_places_and_known_slots(self):
        for slots in FORMATIONS.values():
            self.assertEqual(sum(slots.values()), 11)
            self.assertTrue(set(slots) <= set(SLOT_ROLES))

    def test_same_player_cannot_fill_two_slots(self):
        twin = [candidate(1, "CM", 1_000_000, 0, 99), {**candidate(2, "CM", 1_000_000, 0, 98), "player_id": "local1"},
                candidate(3, "CM", 1_000_000, 0, 10)]
        result = solve(twin, {"CM": 2}, 10_000_000)
        self.assertEqual(len({item["player_id"] for item in result["selected"]}), 2)


class SubroleScoreTests(unittest.TestCase):
    def test_mid_percentile_handles_ties(self):
        self.assertAlmostEqual(mid_percentile([1, 2, 2, 3], 2), 0.5)

    def test_lower_goals_against_is_preferred(self):
        weights = [("goals_against", "minutes", 1.0, -1)]
        reference = [({"goals_against": g, "minutes": 900}, "GK") for g in (5, 10, 15)]
        scorer = SubroleScorer({"GK": weights}).fit(reference)
        self.assertGreater(scorer.score({"goals_against": 5, "minutes": 900}, "GK"), scorer.score({"goals_against": 15, "minutes": 900}, "GK"))

    def test_missing_field_gives_no_score(self):
        scorer = SubroleScorer().fit([({"tackles_won": 1, "interceptions": 1, "goals": 0, "minutes": 900}, "CB")])
        self.assertIsNone(scorer.score({"tackles_won": None, "interceptions": 1, "goals": 0, "minutes": 900}, "CB"))


class RobustBacktestReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "reports/robust_squad_backtest.json"
        if not path.exists():
            raise unittest.SkipTest("robust backtest has not been run")
        cls.report = json.loads(path.read_text(encoding="utf-8"))

    def test_worst_case_respects_budget_and_box_never_overruns(self):
        for record in self.report["records"]:
            if "score" in record and record["strategy"].startswith("robust"):
                self.assertLessEqual(record["worst_case"], record["budget_m"] * 1_000_000 + 1)
        self.assertEqual(self.report["summary"]["robust_g11"]["overrun_rate"], 0.0)

    def test_backtest_uses_only_final_test_targets(self):
        config = json.loads((ROOT / "config/role_value_experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(set(self.report["pool_sizes"]), set(config["evaluation_target_dates"]))


if __name__ == "__main__":
    unittest.main()
