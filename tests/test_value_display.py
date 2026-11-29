from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from football_dss.value_display import evidence_first_value


class DisplayEvidenceTests(unittest.TestCase):
    def fixture(self):
        return {"kind": "model_estimate", "context": "current_season_archival_trained_estimate", "value_eur": 17_810_000,
                "lower_eur": 3_966_050, "upper_eur": 80_009_704, "model_id": "frozen-v1", "estimate_generated_as_of": "2026-10-24",
                "archive_value_eur": 90_000_000, "archive_valuation_date": "2026-06-05", "archive_source_url": "https://www.transfermarkt.co.uk/arda-guler/profil/spieler/861410",
                "identity_match_status": "unique_exact_name_birth_year", "is_verified_current": False}

    def test_dated_evidence_does_not_get_replaced_by_model_or_claim_current_verification(self):
        original = self.fixture()
        result = evidence_first_value(original)
        self.assertEqual(result["kind"], "dated_source_reference")
        self.assertEqual(result["value_eur"], 90_000_000)
        self.assertEqual(result["valuation_date"], "2026-06-05")
        self.assertFalse(result["is_verified_current"])
        self.assertEqual(result["experimental_estimate"]["value_eur"], 17_810_000)
        self.assertEqual(original["value_eur"], 17_810_000)
        self.assertIsNone(result["lower_eur"])

    def test_without_evidence_every_player_still_has_an_explicit_experimental_estimate(self):
        result = evidence_first_value({**self.fixture(), "archive_value_eur": None})
        self.assertEqual(result["kind"], "model_estimate")
        self.assertTrue(result["experimental_only"])

    def test_verified_and_historical_values_preserve_existing_policy(self):
        for kind, context in (("verified_source", "source_checked_current"), ("archival_source", "historical_snapshot"), ("model_estimate", "retrospective_backcast")):
            value = {**self.fixture(), "kind": kind, "context": context}
            self.assertEqual(evidence_first_value(value), value)

    def test_future_dates_and_ambiguous_links_cannot_promote_a_source_value(self):
        for changes in ({"archive_valuation_date": "2026-10-25"}, {"identity_match_status": "ambiguous_exact"}):
            with self.assertRaises(ValueError):
                evidence_first_value({**self.fixture(), **changes})


if __name__ == "__main__":
    unittest.main()
