import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from football_dss.competencies import STYLES, STYLE_RELIABILITY, CompetencyModel, derive
from football_dss.squad_chemistry import bond, chemistry_index, formation_denominator, link_weight, pair_terms
from football_dss.squad_robust import FORMATIONS, solve, worst_case_cost
from football_dss import squad_current

POOL_PATH = ROOT / "data/processed/squad_pool_current.json"


def player(pid, role, clubs=("A",), prev=("A",), nation="FRA", score=50.0, cost=5e6):
    return {"profile_id": f"ps_{pid}", "player_id": f"p_{pid}", "player_name": f"Oyuncu {pid}", "subrole": role, "side": None,
            "clubs": list(clubs), "previous_clubs": list(prev), "nation": nation, "score": score, "cost_eur": int(cost),
            "deviation_eur": int(cost * 0.2), "transfermarkt_id": None}


class StyleWeightTests(unittest.TestCase):
    def test_style_rows_sum_to_one_with_reliability(self):
        for style, (_, roles) in STYLES.items():
            for role, weights in roles.items():
                self.assertAlmostEqual(sum(weights.values()) + STYLE_RELIABILITY, 1.0, places=6, msg=f"{style}/{role}")

    def test_missing_competency_is_neutral_and_direction_is_respected(self):
        model = CompetencyModel().fit([("CB", {"cmppct": 0.70 + i / 1000, "loss_per_touch": 0.10 - i / 1000}) for i in range(40)])
        good, _ = model.competencies("CB", {"cmppct": 0.739, "loss_per_touch": 0.061})
        bad, _ = model.competencies("CB", {"cmppct": 0.700, "loss_per_touch": 0.100})
        self.assertGreater(good["pas_guvenligi"], 90)
        self.assertLess(bad["pas_guvenligi"], 10)
        self.assertIsNone(good["hava"])
        neutral = model.style_score("CB", {}, 50, "sahiplik")
        self.assertAlmostEqual(neutral, 50.0)

    def test_derive_requires_half_season_minutes(self):
        metrics = derive({"minutes": 900, "npg": 3, "on_goals_for": 10, "on_goals_against": 4}, {"minutes": 300, "kp": 9})
        self.assertAlmostEqual(metrics["npg90"], 0.3)
        self.assertAlmostEqual(metrics["onoff90"], 0.6)
        self.assertIsNone(metrics["kp90"])


class ChemistryTests(unittest.TestCase):
    def test_bond_rules(self):
        a, b = player(1, "CB", clubs=("X",), prev=("X",), nation="ESP"), player(2, "CB", clubs=("X",), prev=("Y",), nation="ESP")
        self.assertEqual(bond(a, b), 1.0)                       # same club (+ nation) capped at 1
        c = player(3, "FB", clubs=("Z",), prev=("X",), nation="ENG")
        self.assertAlmostEqual(bond(a, c), 0.6)                 # shared 2025/26 club
        d = player(4, "ST", clubs=("Q",), prev=("R",), nation="ESP")
        self.assertAlmostEqual(bond(a, d), 0.3)                 # nationality only
        self.assertEqual(link_weight("FB", "W"), 1.0)
        self.assertEqual(link_weight("GK", "ST"), 0.4)

    def test_index_is_100_when_all_pairs_fully_bonded(self):
        slots = FORMATIONS["4-3-3"]
        roles = {"GK": "GK", "CB": "CB", "LB": "FB", "RB": "FB", "DM": "DM", "CM": "CM", "LW": "W", "RW": "W", "ST": "ST"}
        squad, k = [], 0
        for slot, count in slots.items():
            for _ in range(count):
                k += 1
                squad.append(player(k, roles[slot], clubs=("Same",)))
        index, pairs = chemistry_index(squad, slots)
        self.assertAlmostEqual(index, 100.0)
        self.assertEqual(len(pairs), 55)
        self.assertGreater(formation_denominator(slots), 0)

    def test_chemistry_objective_prefers_bonded_pair_within_budget(self):
        slots = {"CB": 2}
        cands = [player(1, "CB", clubs=("A",), prev=("A",), nation="X", score=80), player(2, "CB", clubs=("B",), prev=("B",), nation="Y", score=79),
                 player(3, "CB", clubs=("A",), prev=("A",), nation="Z", score=70)]
        plain = solve(cands, slots, 100e6)
        self.assertEqual({p["player_id"] for p in plain["selected"]}, {"p_1", "p_2"})
        chem = solve(cands, slots, 100e6, pairs=pair_terms(cands), score_weight=0.5 / 2, pair_weight=0.5 * 100 / formation_denominator(slots))
        self.assertEqual({p["player_id"] for p in chem["selected"]}, {"p_1", "p_3"})
        self.assertGreater(chem["pair_variables"], 0)
        tight = solve(cands, slots, 10.5e6, gamma=1, pairs=pair_terms(cands), score_weight=0.25, pair_weight=1.0)
        self.assertLessEqual(worst_case_cost(tight["selected"], 1), 10.5e6 + 1)


@unittest.skipUnless(POOL_PATH.exists(), "current pool not built")
class CurrentScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))

    def test_pool_carries_styles_competencies_and_chemistry_fields(self):
        c = self.pool["candidates"][0]
        self.assertEqual(set(c["style_scores"]), {"dengeli", *STYLES})
        self.assertIn("nation", c)
        self.assertIn("previous_clubs", c)
        self.assertGreater(self.pool["coverage"]["with_first_half_advanced"], 0.8 * len(self.pool["candidates"]))

    def test_style_and_chemistry_validation_and_result(self):
        with self.assertRaises(ValueError):
            squad_current.validate({"style": "tiki-taka"}, self.pool)
        with self.assertRaises(ValueError):
            squad_current.validate({"chemistry": 0.5}, self.pool)
        result = squad_current.scenario(self.pool, {"budget_eur": 100_000_000, "formation": "4-3-3", "gamma": 0, "style": "sahiplik"})
        robust = result["robust"]
        self.assertEqual(len(robust["selected"]), 11)
        self.assertTrue(0 <= robust["chemistry_index"] <= 100)
        for item in robust["selected"]:
            self.assertEqual(item["score"], item["style_scores"]["sahiplik"])


if __name__ == "__main__":
    unittest.main()


SEASON_POOL = ROOT / "data/processed/squad_pools/2021_2022.json"


@unittest.skipUnless(POOL_PATH.exists() and SEASON_POOL.exists(), "pools not built")
class LockedAndSeasonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = json.loads(POOL_PATH.read_text(encoding="utf-8"))
        cls.past = json.loads(SEASON_POOL.read_text(encoding="utf-8"))

    def test_locked_player_stays_in_its_slot(self):
        cb = sorted((c for c in self.current["candidates"] if c["subrole"] == "CB"), key=lambda c: c["cost_eur"])[5]
        result = squad_current.scenario(self.current, {"budget_eur": 150_000_000, "formation": "4-3-3", "gamma": 0,
                                                       "locked": [{"profile_id": cb["profile_id"], "slot": "CB"}]})
        chosen = [p for p in result["robust"]["selected"] if p["profile_id"] == cb["profile_id"]]
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0]["slot"], "CB")
        self.assertTrue(chosen[0]["locked"])

    def test_unaffordable_lock_explains_the_budget(self):
        star = max(self.current["candidates"], key=lambda c: c["cost_eur"])
        slot = {"GK": "GK", "CB": "CB", "FB": "RB", "DM": "DM", "CM": "CM", "AM": "CM", "W": "RW" if star.get("side") != "L" else "LW", "ST": "ST"}[star["subrole"]]
        result = squad_current.scenario(self.current, {"budget_eur": 10_000_000, "formation": "4-3-3", "gamma": 0,
                                                       "locked": [{"profile_id": star["profile_id"], "slot": slot}]})
        self.assertEqual(result["robust"]["selected"], [])
        self.assertIn("Sabitlenen", result["robust"]["message"])

    def test_past_season_pool_is_nominal(self):
        self.assertFalse(self.past["config"]["robust"])
        self.assertTrue(all(c["deviation_eur"] == 0 for c in self.past["candidates"]))
        result = squad_current.scenario(self.past, {"season": "2021/2022", "budget_eur": 100_000_000, "formation": "4-4-2", "gamma": 0, "style": "kanat"})
        self.assertEqual(len(result["robust"]["selected"]), 11)
        self.assertFalse(result["robust_available"])
        with self.assertRaises(ValueError):
            squad_current.validate({"season": "2021/2022", "gamma": 2}, self.past)
