"""Offline tests of scientific coverage checks and immutable-cache behavior."""

import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


SPEC = importlib.util.spec_from_file_location("bootstrap_data", Path(__file__).resolve().parents[1] / "scripts/bootstrap_data.py")
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)


def fixture(match_id, home, away):
    return {
        "match_id": match_id, "match_date": "2016-01-01", "match_status": "available",
        "home_team": {"home_team_id": home, "home_team_name": f"Team {home}"},
        "away_team": {"away_team_id": away, "away_team_name": f"Team {away}"},
    }


class CoverageTests(unittest.TestCase):
    def test_complete_home_and_away_coverage(self):
        matches = [fixture(1, 1, 2), fixture(2, 2, 1)]
        self.assertTrue(bootstrap.audit_matches(matches, 2, 2)["metadata_coverage_pass"])

    def test_same_total_can_hide_uneven_team_coverage(self):
        matches = [fixture(1, 1, 2), fixture(2, 1, 3), fixture(3, 2, 1)]
        result = bootstrap.audit_matches(matches, 3, 2)
        self.assertEqual(result["matches"], result["expected_matches"])
        self.assertFalse(result["metadata_coverage_pass"])

    def test_duplicate_ids_and_fixtures_fail(self):
        result = bootstrap.audit_matches([fixture(1, 1, 2), fixture(1, 1, 2)], 2, 2)
        self.assertEqual(result["duplicate_match_ids"], 1)
        self.assertEqual(result["duplicate_home_away_fixtures"], 1)
        self.assertFalse(result["metadata_coverage_pass"])

    def test_event_player_missing_from_lineup_is_reported(self):
        sample = bootstrap.audit_sample(1, [{"id": "e1", "type": {"name": "Pass"}, "player": {"id": 9}}],
                                        [{"lineup": [{"player_id": 8}]}])
        self.assertEqual(sample["event_players_missing_from_lineups"], [9])


class SnapshotTests(unittest.TestCase):
    def test_offline_cache_integrity_and_no_network(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            commit = "a" * 40
            base = root / "data/raw/statsbomb" / commit
            target = base / "data/competitions.json"
            target.parent.mkdir(parents=True)
            payload = b'[{"competition_id": 2}]'
            target.write_bytes(payload)
            bootstrap.write_json(base / "source_manifest.json", {
                "repository": bootstrap.REPOSITORY, "commit": commit,
                "files": {"data/competitions.json": {"sha256": hashlib.sha256(payload).hexdigest()}},
            })
            reader = bootstrap.SnapshotReader(root, commit, offline=True)
            self.assertEqual(reader.get_json("data/competitions.json")[0]["competition_id"], 2)
            target.write_text('[{"competition_id": 3}]', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                reader.get_json("data/competitions.json")
            with self.assertRaisesRegex(ValueError, "Offline cache is incomplete"):
                reader.get_json("data/events/1.json")

    def test_no_source_lock_in_offline_mode(self):
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "No source lock"):
                bootstrap.resolve_commit(Path(temporary), offline=True)

    def test_disallow_paths_outside_provider_schema(self):
        with TemporaryDirectory() as temporary:
            reader = bootstrap.SnapshotReader(Path(temporary), "a" * 40, offline=True)
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                reader.get_json("../outside.json")


if __name__ == "__main__":
    unittest.main()
