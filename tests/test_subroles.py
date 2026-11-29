import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.subroles import (FAMILY_OF_SUBROLE, FULL_FEATURES, REDUCED_FEATURES, SUBROLE_OF, SUBROLE_ORDER,
                                   MajorityByFamily, feature_names, feature_vector)


class SubroleUnitTests(unittest.TestCase):
    def test_every_source_label_maps_to_a_known_subrole_and_family(self):
        for label, role in SUBROLE_OF.items():
            self.assertIn(role, SUBROLE_ORDER)
            self.assertIn(FAMILY_OF_SUBROLE[role], ("GK", "DF", "MF", "FW"))
        self.assertEqual(SUBROLE_OF["Left-Back"], SUBROLE_OF["Right-Back"])

    def test_missing_stats_stay_missing(self):
        profile = {"minutes": 900, "goals": 3, "assists": None, "position_families": ["MF", "FW"]}
        vector = feature_vector(profile, REDUCED_FEATURES)
        self.assertEqual(len(vector), len(feature_names(REDUCED_FEATURES)))
        self.assertTrue(np.isnan(vector[1]))
        self.assertEqual(vector[-4:], [0.0, 1.0, 1.0, 1.0])

    def test_full_set_adds_pass_completion(self):
        self.assertIn("pass_completion", feature_names(FULL_FEATURES))
        self.assertNotIn("pass_completion", feature_names(REDUCED_FEATURES))

    def test_majority_baseline_uses_listed_family(self):
        x = np.array([[0, 1, 0, 0, 0], [0, 1, 0, 0, 0], [0, 0, 1, 0, 0]], dtype=float)
        model = MajorityByFamily().fit(x, np.array(["CB", "CB", "CM"]))
        self.assertEqual(list(model.predict(x)), ["CB", "CB", "CM"])


class SubroleArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "reports/subrole_experiment.json"
        if not path.exists():
            raise unittest.SkipTest("sub-role experiment has not been run")
        cls.report = json.loads(path.read_text(encoding="utf-8"))
        cls.assignments = json.loads((ROOT / "data/processed/player_subroles.json").read_text(encoding="utf-8"))["by_profile"]

    def test_classifier_beats_family_majority_on_held_out_players(self):
        for item in self.report["feature_sets"].values():
            self.assertGreater(item["holdout"]["macro_f1"], item["holdout_majority_baseline"]["macro_f1"] + 0.2)

    def test_estimates_are_marked_with_probability(self):
        for entry in self.assignments.values():
            if entry["basis"].startswith("classifier"):
                self.assertTrue(0 < entry["probability"] <= 1)
            else:
                self.assertIsNone(entry["probability"])

    def test_every_current_profile_has_a_subrole(self):
        current = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
        for profile in current:
            self.assertIn(self.assignments[profile["profile_id"]]["subrole"], SUBROLE_ORDER)


if __name__ == "__main__":
    unittest.main()
