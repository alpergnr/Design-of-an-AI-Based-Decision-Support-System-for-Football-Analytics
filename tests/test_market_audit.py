"""Guard identity denominators and the archival/current price boundary."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from football_dss.market_audit import archive_value, cohort_coverage, current_identities
from football_dss.valuations import name_birth_index


def club_row(name="José Test", born="2000", club="A", minutes="300"):
    return {"Player": name, "Born": born, "Squad": club, "Comp": "eng Premier League", "Pos": "MF", "Min": minutes}


class MarketAuditTests(unittest.TestCase):
    def test_club_stints_share_one_key_but_missing_births_stay_separate(self):
        records, keys = current_identities([club_row(), club_row(name="JOSÉ TEST", club="B"), club_row(name="Jose Test", club="C"), club_row(born="", club="D"), club_row(born="", club="E")], 2026)
        self.assertEqual((len(records), len(keys)), (5, 4))
        self.assertEqual(records[0]["player_id"], records[1]["player_id"])
        self.assertNotEqual(records[0]["player_id"], records[2]["player_id"])
        self.assertNotEqual(records[3]["player_id"], records[4]["player_id"])
        self.assertEqual([row["minutes"] for row in keys[0]["observed_club_stints"]], [300, 300])

    def test_duplicate_or_aggregate_rows_and_invalid_minutes_stop_the_audit(self):
        for rows in ([club_row(), club_row()], [club_row(club="2 squads")], [club_row(minutes="nan")], [club_row(minutes="-1")], [club_row(minutes="1.5")]):
            with self.assertRaises(ValueError):
                current_identities(rows, 2026)

    def test_recent_archive_value_is_still_not_a_verified_current_price(self):
        latest = {1: {"date": "2026-10-23", "value_eur": 1000, "conflict": False}}
        value = archive_value({"status": "unique_exact_name_birth_year", "transfermarkt_id": 1}, latest, "2026-10-24")
        self.assertEqual(value["archive_value_eur"], 1000)
        self.assertEqual(value["archive_value_age_days"], 1)
        self.assertFalse(value["current_value_verified"])
        self.assertIsNone(value["current_value_eur"])

    def test_zero_conflict_missing_and_ambiguous_values_do_not_get_a_price(self):
        for valuation in (None, {"date": "2026-06-01", "value_eur": 0, "conflict": False}, {"date": "2026-06-01", "value_eur": 100, "conflict": True}):
            latest = {} if valuation is None else {1: valuation}
            value = archive_value({"status": "unique_exact_name_birth_year", "transfermarkt_id": 1}, latest, "2026-10-24")
            self.assertIsNone(value["archive_value_eur"])
            self.assertFalse(value["current_value_verified"])
        ambiguous = archive_value({"status": "ambiguous_exact", "transfermarkt_id": None}, {}, "2026-10-24")
        self.assertEqual(ambiguous["price_refresh_status"], "requires_identity_review")

    def test_coverage_reports_row_and_identity_denominators_separately(self):
        index = name_birth_index([{"player_id": "1", "name": "José Test", "date_of_birth": "2000-01-01"}])
        records, keys = current_identities([club_row(), club_row(club="B")], 2026)
        self.assertEqual(cohort_coverage(records, index, {}, "2026-10-24")["denominator"], 2)
        coverage = cohort_coverage(keys, index, {}, "2026-10-24")
        self.assertEqual(coverage["denominator"], 1)
        self.assertEqual(coverage["exact_link_percent"], 100)
        self.assertEqual(coverage["verified_current_values"], 0)


if __name__ == "__main__":
    unittest.main()
