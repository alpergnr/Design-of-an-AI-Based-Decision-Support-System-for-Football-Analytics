import json
from pathlib import Path
import sqlite3
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from football_dss.assistant import chat
from football_dss.assistant.store import normalize, open_store
from football_dss.assistant.tools import AssistantTools, TOOL_SCHEMAS, ToolError

WEB_MANIFEST = ROOT / "apps/web/saha-analitik/dist/data/manifest.json"


class NumberCheckTests(unittest.TestCase):
    def test_turkish_and_english_formats_match_tool_values(self):
        evidence = {90000000.0, 1793808.59, 0.891, 2014.0, 27.0}
        answer = "Değeri 90 mn €, MAE 1,79 milyon €, kapsama %89,1; 2.014 dakikada 27 gol."
        result = chat.verify_numbers(answer, evidence)
        self.assertEqual(result["unverified"], [])
        self.assertEqual(result["checked"], 5)

    def test_invented_numbers_are_reported(self):
        result = chat.verify_numbers("Piyasa değeri 75 milyon € ve 31 gol attı.", {90000000.0, 27.0})
        self.assertEqual(result["verified"], 0)
        self.assertEqual(len(result["unverified"]), 2)

    def test_list_markers_formations_seasons_and_small_counts_are_not_claims(self):
        text = "1. 4-3-3 dizilişi\n2. 2025/2026 sezonunda 3 oyuncu"
        self.assertEqual(chat.extract_numbers(text), [])

    def test_collect_numbers_reads_nested_values_and_strings(self):
        found = chat.collect_numbers({"a": [1.5, {"b": "2026-06-05"}], "ok": True, "c": None})
        self.assertTrue({1.5, 2026.0, 6.0, 5.0} <= found)
        self.assertNotIn(1.0, found)  # booleans are not numbers


class FakeTools:
    latest, completed = "2026/2027", "2025/2026"

    def __init__(self):
        self.calls = []

    def call(self, name, arguments):
        self.calls.append((name, arguments))
        if name == "get_player":
            return {"oyuncu": "Arda Güler", "guncel_piyasa_degeri": {"eur": 90000000}}
        raise ToolError("bilinmeyen")


class ChatLoopTests(unittest.TestCase):
    def test_tool_round_then_answer_is_verified(self):
        replies = iter([
            {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "get_player", "arguments": {"name": "Arda Güler"}}}]}},
            {"message": {"role": "assistant", "content": "Arda Güler'in değeri 90 mn € (tarihli kaynak kaydı)."}},
        ])
        sent = []
        tools = FakeTools()
        result = chat.run_chat(tools, [{"role": "user", "content": "Arda Güler kaç para?"}], model="test",
                               post=lambda path, payload, timeout: sent.append(payload) or next(replies))
        self.assertEqual(tools.calls, [("get_player", {"name": "Arda Güler"})])
        self.assertEqual(result["verification"]["unverified"], [])
        self.assertTrue(result["tools"][0]["ok"])
        self.assertEqual(sent[1]["messages"][-1]["role"], "tool")
        self.assertIn("tools", sent[0])

    def test_text_json_tool_call_fallback_and_tool_errors_are_returned_to_model(self):
        replies = iter([
            {"message": {"content": '{"name": "nope", "arguments": {}}'}},
            {"message": {"content": "Bu bilgi veride yok."}},
        ])
        result = chat.run_chat(FakeTools(), [{"role": "user", "content": "?"}], model="t", post=lambda *a: next(replies))
        self.assertFalse(result["tools"][0]["ok"])
        self.assertEqual(result["answer"], "Bu bilgi veride yok.")

    def test_tool_rounds_are_bounded(self):
        call = {"message": {"content": "", "tool_calls": [{"function": {"name": "get_player", "arguments": {"name": "x"}}}]}}
        payloads = []
        result = chat.run_chat(FakeTools(), [{"role": "user", "content": "döngü"}], model="t",
                               post=lambda path, payload, timeout: payloads.append(payload) or call)
        self.assertEqual(len(payloads), chat.MAX_TOOL_ROUNDS + 1)
        self.assertNotIn("tools", payloads[-1])  # last round must answer without tools
        self.assertTrue(result["answer"])

    def test_unverified_numbers_trigger_one_self_correction_round(self):
        replies = iter([
            {"message": {"content": "", "tool_calls": [{"function": {"name": "get_player", "arguments": {"name": "Arda Güler"}}}]}},
            {"message": {"content": "Değeri 75 milyon €."}},
            {"message": {"content": "Değeri 90 mn € (tarihli kaynak kaydı)."}},
        ])
        sent = []
        result = chat.run_chat(FakeTools(), [{"role": "user", "content": "Arda kaç para?"}], model="t",
                               post=lambda path, payload, timeout: sent.append(payload) or next(replies))
        self.assertEqual(len(sent), 3)
        self.assertNotIn("tools", sent[2])
        self.assertIn("75 milyon", sent[2]["messages"][-1]["content"])
        self.assertEqual(result["first_pass"]["verification"]["unverified"], ["75 milyon"])
        self.assertEqual(result["verification"]["unverified"], [])
        self.assertIn("90 mn", result["answer"])

    def test_per_90_units_are_not_numeric_claims(self):
        shown = [item[0] for item in chat.extract_numbers("90 dakika başına 1,07 gol; 0,82/90 şut")]
        self.assertEqual(shown, ["1,07", "0,82"])

    def test_history_validation(self):
        with self.assertRaises(ValueError):
            chat.clean_history([{"role": "system", "content": "x"}])
        with self.assertRaises(ValueError):
            chat.clean_history([{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}])
        long = chat.clean_history([{"role": "user", "content": "x" * 5000}])
        self.assertEqual(len(long[0]["content"]), chat.MAX_USER_CHARS)


@unittest.skipUnless(WEB_MANIFEST.exists(), "web export not built")
class AssistantToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = open_store(ROOT)
        pool_path = ROOT / "data/processed/squad_pool_current.json"
        pool = json.loads(pool_path.read_text(encoding="utf-8")) if pool_path.exists() else None
        cls.tools = AssistantTools(cls.con, pool, {"value_model": {"model_mae_eur": 1.5, "rows": 3}})

    def test_store_is_read_only_and_matches_web_export(self):
        manifest = json.loads(WEB_MANIFEST.read_text(encoding="utf-8"))
        total = self.con.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        self.assertEqual(total, manifest["total_profiles"])
        with self.assertRaises(sqlite3.OperationalError):
            self.con.execute("DELETE FROM players")

    def test_normalize_handles_turkish_and_accents(self):
        self.assertEqual(normalize("Arda Güler"), "arda guler")
        self.assertEqual(normalize("Kylian Mbappé"), "kylian mbappe")

    def test_search_filters_and_whitelisted_sort(self):
        result = self.tools.search_players(league="premier", position="FW", max_age=23, sort_by="goals", limit=3)
        self.assertLessEqual(len(result["sonuclar"]), 3)
        goals = [row["goals"] for row in result["sonuclar"]]
        self.assertEqual(goals, sorted(goals, reverse=True))
        for row in result["sonuclar"]:
            self.assertEqual(row["lig"], "Premier League")
            self.assertLessEqual(row["yas"], 23)
        with self.assertRaises(ToolError):
            self.tools.search_players(sort_by="goals; DROP TABLE players")
        with self.assertRaises(ToolError):
            self.tools.search_players(season="1999/2000")

    def test_player_lookup_history_and_dominant_namesake(self):
        player = self.tools.get_player(name="arda guler")
        self.assertEqual(player["oyuncu"], "Arda Güler")
        history = self.tools.player_history(name="Arda Güler")
        self.assertEqual([s["sezon"] for s in history["sezonlar"]], sorted(s["sezon"] for s in history["sezonlar"]))
        compared = self.tools.compare_players(["Haaland", "Mbappe"])
        self.assertTrue(all(not item.get("belirsiz") for item in compared["oyuncular"]))

    def test_similar_players_are_same_family_and_sorted(self):
        result = self.tools.similar_players(name="Bukayo Saka", limit=4)
        distances = [row["mesafe"] for row in result["benzerler"]]
        self.assertEqual(distances, sorted(distances))
        self.assertTrue(all(row["oyuncu"] != "Bukayo Saka" for row in result["benzerler"]))

    def test_dispatch_ignores_unknown_arguments_and_rejects_unknown_tools(self):
        self.assertIn("toplam_profil", self.tools.call("dataset_overview", {"evil": 1}))
        with self.assertRaises(ToolError):
            self.tools.call("run_sql", {})
        self.assertEqual({t["function"]["name"] for t in TOOL_SCHEMAS},
                         {"dataset_overview", "search_players", "get_player", "player_history", "compare_players",
                          "similar_players", "build_squad", "research_findings"})

    def test_build_squad_respects_budget(self):
        if self.tools.current_pool is None:
            self.skipTest("current squad pool not built")
        result = self.tools.build_squad(budget_million_eur=100, formation="4-3-3", gamma=2)
        self.assertEqual(len(result["kadro"]), 11)
        self.assertLessEqual(result["en_kotu_durum_maliyeti_eur"], 100_000_000)


if __name__ == "__main__":
    unittest.main()
