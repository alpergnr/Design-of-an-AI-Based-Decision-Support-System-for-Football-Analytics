"""Scientific data guards: rates, aggregation, identity limits and provenance."""

import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss import player_seasons as data

MAPPINGS = json.loads((ROOT / "config/feature_mappings.json").read_text(encoding="utf-8"))


def raw_record(style="historical", **changes):
    mapping = MAPPINGS[style]
    raw = {column: "0" for column in mapping.values()}
    canonical = {"player_name": "Example Player", "birth_year": "2000", "age_reported": "23",
                 "nation_reported": "England", "league": "Premier League", "club": "Club A",
                 "positions": "MF", "minutes": "900", "appearances": "10",
                 "goals": "2", "non_penalty_goals": "2", "assists": "1",
                 "passes_completed": "20", "passes_attempted": "40",
                 "source_pass_completion_pct": "50", "source_goals_per90": "0.20",
                 "source_assists_per90": "0.10"}
    canonical.update(changes)
    for name, value in canonical.items():
        if name in mapping:
            raw[mapping[name]] = value
    return raw


def normalized(style="historical", line=2, **changes):
    return data.normalize_record(raw_record(style, **changes), MAPPINGS[style], {"id": style},
                                 "fixture.csv", line, 2023, 600)


class NormalizationTests(unittest.TestCase):
    def test_misleading_minutes_label_is_checked_against_source_rate(self):
        row = normalized()
        self.assertEqual(row["minutes"], 900)
        self.assertAlmostEqual(row["goals_per90"], 0.2)
        self.assertTrue(row["core_quality_ok"])
        bad = normalized(source_goals_per90="2.00")
        self.assertFalse(bad["core_quality_ok"])
        self.assertIn("source_goals_per90_disagrees", bad["quality_flags"])

    def test_goal_components_must_reconcile(self):
        bad = normalized(non_penalty_goals="1")
        self.assertIn("goal_components_disagree", bad["quality_flags"])

    def test_zero_keeper_stats_are_not_applicable_for_outfield(self):
        self.assertIsNone(normalized()["saves"])
        self.assertEqual(normalized(positions="GK")["saves"], 0)

    def test_missing_birth_records_are_not_linked_across_rows(self):
        first = normalized(birth_year="", line=2)
        second = normalized(birth_year="", line=3)
        self.assertNotEqual(first["player_id"], second["player_id"])
        self.assertEqual(first["identity_status"], "unlinked_missing_birth")

    def test_accents_are_not_fuzzy_linked(self):
        self.assertNotEqual(normalized(player_name="José Example")["player_id"],
                            normalized(player_name="Jose Example")["player_id"])

    def test_same_name_birth_link_is_stable_across_source_schemas(self):
        self.assertEqual(normalized()["player_id"], normalized(style="latest")["player_id"])

    def test_impossible_minutes_quarantine_record_without_dropping_it(self):
        row = normalized(minutes="1000", appearances="10")
        self.assertEqual(row["minutes"], 1000)
        self.assertFalse(row["core_quality_ok"])
        self.assertIn("minutes_exceed_appearance_bound", row["quality_flags"])

    def test_non_finite_numbers_are_rejected(self):
        with self.assertRaises(ValueError):
            data.numeric("inf")


class AggregationTests(unittest.TestCase):
    def test_rates_use_total_minutes_and_attempts(self):
        first = normalized(style="latest", line=2, minutes="90", appearances="1", goals="1", non_penalty_goals="1",
                           passes_completed="5", passes_attempted="10", source_pass_completion_pct="50")
        second = normalized(style="latest", line=3, club="Club B", minutes="180", appearances="2", goals="0", non_penalty_goals="0",
                            passes_completed="90", passes_attempted="90", source_pass_completion_pct="100")
        profile = data.aggregate_profiles([first, second], 600)[0]
        self.assertEqual(profile["minutes"], 270)
        self.assertAlmostEqual(profile["goals_per90"], 1 / 3)
        self.assertEqual(profile["pass_completion_pct"], 95)
        self.assertEqual(profile["clubs"], ["Club A", "Club B"])

    def test_minute_threshold_is_applied_after_club_aggregation(self):
        first = normalized(style="latest", line=2, minutes="400", appearances="5")
        second = normalized(style="latest", line=3, club="Club B", minutes="400", appearances="5")
        self.assertFalse(first["meets_minutes_threshold"])
        self.assertTrue(data.aggregate_profiles([first, second], 600)[0]["eligible_for_outfield_models"])

    def test_different_leagues_remain_different_profiles(self):
        first = normalized(style="latest")
        second = normalized(style="latest", line=3, club="Club B", league="La Liga")
        profiles = data.aggregate_profiles([first, second], 600)
        self.assertEqual(len(profiles), 2)
        self.assertEqual(len({row["player_id"] for row in profiles}), 1)

    def test_partial_missing_total_is_not_filled_with_zero(self):
        first = normalized(style="latest")
        second = normalized(style="latest", line=3, club="Club B", expected_goals="")
        profile = data.aggregate_profiles([first, second], 600)[0]
        self.assertIsNone(profile["expected_goals"])
        self.assertIsNone(profile["expected_goals_per90"])

    def test_quarantine_survives_aggregation(self):
        row = normalized(minutes="1000", appearances="10")
        self.assertFalse(data.aggregate_profiles([row], 600)[0]["eligible_for_outfield_models"])


class PersistenceTests(unittest.TestCase):
    def test_changed_source_archive_is_rejected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "fixture.zip").write_bytes(b"changed")
            config = {"sources": [{"id": "fixture", "archive": "fixture.zip", "archive_sha256": "0" * 64}]}
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                data.load_sources(root, config)

    def test_database_can_be_replaced_and_preserves_nulls_and_lists(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "football.sqlite"
            row = normalized()
            for _ in range(2):
                data.write_database(path, {"player_club_seasons": [row]}, {"version": "test"})
            connection = sqlite3.connect(path)
            try:
                saved = connection.execute("SELECT saves,position_families,goals_per90 FROM player_club_seasons").fetchone()
                self.assertIsNone(saved[0])
                self.assertEqual(json.loads(saved[1]), ["MF"])
                self.assertAlmostEqual(saved[2], 0.2)
            finally:
                connection.close()


if __name__ == "__main__":
    unittest.main()
