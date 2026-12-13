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

    def test_unknown_name_is_answered_without_the_model(self):
        class Linked(FakeTools):
            def link_names(self, question):
                return {"known": [], "unknown": [{"name": "Kerem Zorlubaşoğlu", "suggestions": ["Kerem Aktürkoğlu"]}]}
        calls = []
        result = chat.run_chat(Linked(), [{"role": "user", "content": "Kerem Zorlubaşoğlu nerede oynuyor?"}], model="t",
                               post=lambda *a: calls.append(a) or {})
        self.assertEqual(calls, [])
        self.assertIn("bulunamadı", result["answer"])
        self.assertIn("Kerem Aktürkoğlu", result["answer"])

    def test_club_not_in_tool_results_triggers_correction(self):
        class Linked(FakeTools):
            def link_names(self, question):
                return {"known": [{"player_id": "p_1", "name": "Lamine Yamal"}], "unknown": []}

            def fact_card(self, pid):
                return {"oyuncu": "Lamine Yamal", "kulup": "Barcelona", "lig": "La Liga", "dakika": 738}

            def find_entities(self, text):
                found = [c for c in ("barcelona", "lille") if c in text.casefold()]
                return found, []
        replies = iter([{"message": {"content": "Lamine Yamal Lille'de oynuyor."}},
                        {"message": {"content": "Lamine Yamal Barcelona'da oynuyor."}}])
        sent = []
        result = chat.run_chat(Linked(), [{"role": "user", "content": "Lamine Yamal nerede oynuyor?"}], model="t",
                               post=lambda path, payload, timeout: sent.append(payload) or next(replies))
        self.assertEqual(result["first_pass"]["verification"]["unverified_entities"], ["lille"])
        self.assertEqual(result["verification"]["unverified_entities"], [])
        self.assertIn("Barcelona", result["answer"])
        self.assertEqual(result["facts"][0]["kulup"], "Barcelona")
        self.assertIn("p_1", sent[0]["messages"][1]["content"])   # grounding note with the exact id

    def test_history_validation(self):
        with self.assertRaises(ValueError):
            chat.clean_history([{"role": "system", "content": "x"}])
        with self.assertRaises(ValueError):
            chat.clean_history([{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}])
        long = chat.clean_history([{"role": "user", "content": "x" * 5000}])
        self.assertEqual(len(long[0]["content"]), chat.MAX_USER_CHARS)


class LanguageAndSquadCheckTests(unittest.TestCase):
    SQUAD = [{"pozisyon": "Sol bek", "oyuncu": "Ben Chilwell"}, {"pozisyon": "Sağ bek", "oyuncu": "Ainsley Maitland-Niles"},
             {"pozisyon": "Sol kanat", "oyuncu": "Jack Grealish"}, {"pozisyon": "Stoper", "oyuncu": "Michael Keane"},
             {"pozisyon": "Stoper", "oyuncu": "James Tarkowski"}]

    def test_foreign_script_is_detected_and_stripped(self):
        mixed = "Haaland 27 gol attı (2953 dakika对比分析：\n2025/26赛季，埃林·哈兰德\nMbappé 25 gol attı."
        self.assertGreater(chat.foreign_script(mixed), 0)
        self.assertEqual(chat.foreign_script("Güler, Şükrü, Çağlar, ölçüm: “%89,1” — €"), 0)
        cleaned = chat.strip_foreign_script(mixed)
        self.assertEqual(chat.foreign_script(cleaned), 0)
        self.assertEqual(cleaned, "Haaland 27 gol attı.\nMbappé 25 gol attı.")

    def test_squad_check_finds_moved_missing_and_repeated_players(self):
        wrong = ("- Sol kanat: Ben Chilwell (Crystal Palace)\n- Sol bek: Ainsley Maitland-Niles (Everton)\n"
                 "- Sağ bek: Ainsley Maitland-Niles (Everton)\n- Stoper: Michael Keane, James Tarkowski")
        issues = chat.verify_squad(wrong, [self.SQUAD])
        self.assertTrue(any("Ben Chilwell" in i and "Sol bek" in i for i in issues))
        self.assertTrue(any("Jack Grealish" in i and "yok" in i for i in issues))
        self.assertTrue(any("Maitland-Niles birden fazla" in i for i in issues))
        right = ("- Sol bek: Ben Chilwell\n- Sağ bek: Ainsley Maitland-Niles\n- Sol kanat: Jack Grealish\n"
                 "- Stoper: Michael Keane, James Tarkowski")
        self.assertEqual(chat.verify_squad(right, [self.SQUAD]), [])

    def test_mixed_language_answer_is_corrected_and_never_shown(self):
        replies = iter([
            {"message": {"content": "", "tool_calls": [{"function": {"name": "get_player", "arguments": {"name": "Arda Güler"}}}]}},
            {"message": {"content": "Değeri 90 mn €。他的市场价值"}},
            {"message": {"content": "Değeri 90 mn € 他的"}},
        ])
        sent = []
        result = chat.run_chat(FakeTools(), [{"role": "user", "content": "Arda kaç para?"}], model="t",
                               post=lambda path, payload, timeout: sent.append(payload) or next(replies))
        self.assertIn("Türkçe değil", sent[2]["messages"][-1]["content"])
        self.assertEqual(chat.foreign_script(result["answer"]), 0)
        self.assertTrue(result["verification"]["foreign_script_removed"])
        self.assertIn("90 mn", result["answer"])


class ComparisonAndSquadFormatTests(unittest.TestCase):
    COMPARISON = {"gol": "Erling Haaland 27 > Kylian Mbappé 25", "asist": "Erling Haaland 8 > Kylian Mbappé 5",
                  "dakika": "Erling Haaland 2953 > Kylian Mbappé 2599"}

    def test_compare_metrics_orders_players(self):
        from football_dss.assistant.tools import compare_metrics
        out = compare_metrics([{"oyuncu": "A", "goals": 5, "assists": 2}, {"oyuncu": "B", "goals": 9, "assists": 2}])
        self.assertEqual(out["gol"], "B 9 > A 5")
        self.assertTrue(out["asist"].startswith("eşit"))

    def test_wrong_comparison_is_found_and_right_ones_pass(self):
        wrong = "Haaland daha fazla dakika oynuyor ve daha fazla gol atmış, ancak Mbappé daha fazla asist vermiş (5 vs 8)."
        issues = chat.verify_comparisons(wrong, [self.COMPARISON])
        self.assertEqual(len(issues), 1)
        self.assertIn("asist", issues[0])
        right = ("Haaland, Mbappé'den daha fazla gol attı. Mbappé daha az asist yaptı. "
                 "Mbappé'ye göre Haaland daha çok dakika oynadı.")
        self.assertEqual(chat.verify_comparisons(right, [self.COMPARISON]), [])

    def test_asistan_slip_is_fixed_but_the_word_assistant_is_kept(self):
        self.assertEqual(chat.fix_terms("27 gol, 8 asistanla; Mbappé daha fazla asistan vermiş."),
                         "27 gol, 8 asistle; Mbappé daha fazla asist vermiş.")
        self.assertEqual(chat.fix_terms("Asistan bu soruyu yanıtladı."), "Asistan bu soruyu yanıtladı.")

    def test_internal_ids_are_removed_from_answers(self):
        text = ("Premier League'de en çok asist yapan bek Quilindschy Hartman'dır. Oyuncunun player_id'si p_d6751a2661028e6d33b9. "
                "Hartman, 2025/2026 sezonunda Burnley oyuncusudur.")
        self.assertEqual(chat.fix_terms(text), "Premier League'de en çok asist yapan bek Quilindschy Hartman'dır. "
                                               "Hartman, 2025/2026 sezonunda Burnley oyuncusudur.")
        self.assertEqual(chat.fix_terms("Pedri (p_d1d710b1c7db85c35bea) 23 yaşında."), "Pedri 23 yaşında.")

    def test_comparison_answer_is_written_from_the_tool_result(self):
        from football_dss.assistant.tools import compare_metrics
        cards = [{"oyuncu": "Erling Haaland", "kulup": "Manchester City", "goals": 27, "assists": 8, "gol_asist_90": 1.07,
                  "guncel_piyasa_degeri": {"eur": 200000000, "turu": "tarihli kaynak kaydı (Transfermarkt)", "tarih": "2026-06-03"}},
                 {"oyuncu": "Kylian Mbappé", "kulup": "Real Madrid", "goals": 25, "assists": 5, "gol_asist_90": 1.04}]
        result = {"sezon": "2025/2026", "oyuncular": cards, "karsilastirma": compare_metrics(cards)}
        text = chat.format_comparison_answer(result)
        self.assertIn("- Asist: Erling Haaland 8 > Kylian Mbappé 5", text)
        self.assertIn("Erling Haaland 1,07 > Kylian Mbappé 1,04", text)
        self.assertIn("200,0 mn € (tarihli kaynak kaydı, Transfermarkt, 2026-06-03)", text)
        self.assertEqual(chat.verify_numbers(text, chat.collect_numbers(result))["unverified"], [])
        ambiguous = {"sezon": "2025/2026", "oyuncular": [cards[0], {"aranan": "x", "belirsiz": True}], "karsilastirma": {"gol": "a"}}
        self.assertIsNone(chat.format_comparison_answer(ambiguous))   # the model asks the user instead

    def test_squad_answer_is_written_from_the_tool_result(self):
        result = {"sezon": "2026/2027", "parametreler": {"budget_eur": 120000000, "formation": "4-2-3-1", "league": "Premier League", "gamma": 2},
                  "kadro": [{"pozisyon": "Santrfor", "oyuncu": "Danny Welbeck", "kulup": "Chelsea", "maliyet_eur": 2400000},
                            {"pozisyon": "Kaleci", "oyuncu": "Jordan Pickford", "kulup": "Everton", "maliyet_eur": 10920000},
                            {"pozisyon": "Stoper", "oyuncu": "Michael Keane", "kulup": "Everton", "maliyet_eur": 2310000},
                            {"pozisyon": "Stoper", "oyuncu": "James Tarkowski", "kulup": "Everton", "maliyet_eur": 3830000}],
                  "toplam_tahmini_maliyet_eur": 104440000, "en_kotu_durum_maliyeti_eur": 119994417, "kimya_endeksi": 41.73}
        text = chat.format_squad_answer(result)
        lines = text.splitlines()
        self.assertTrue(lines[1].startswith("- Kaleci: Jordan Pickford"))
        self.assertIn("- Stoper: Michael Keane (Everton, 2,3 mn €), James Tarkowski", text)
        self.assertEqual(chat.verify_squad(text, [result["kadro"]]), [])
        self.assertEqual(chat.verify_numbers(text, chat.collect_numbers(result))["unverified"], [])

        class SquadTools(FakeTools):
            def call(self, name, arguments):
                self.calls.append((name, arguments))
                return result
        replies = iter([{"message": {"content": "", "tool_calls": [{"function": {"name": "build_squad", "arguments": {"formation": "4-2-3-1"}}}]}}])
        sent = []
        out = chat.run_chat(SquadTools(), [{"role": "user", "content": "kadro kur"}], model="t",
                            post=lambda path, payload, timeout: sent.append(payload) or next(replies))
        self.assertEqual(len(sent), 1)          # no second model round to copy the squad
        self.assertEqual(out["answer"], text)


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
                          "similar_players", "build_squad", "research_findings", "sql_query"})

    def test_build_squad_respects_budget(self):
        if self.tools.current_pool is None:
            self.skipTest("current squad pool not built")
        result = self.tools.build_squad(budget_million_eur=100, formation="4-3-3", gamma=2)
        self.assertEqual(len(result["kadro"]), 11)
        self.assertLessEqual(result["en_kotu_durum_maliyeti_eur"], 100_000_000)


if __name__ == "__main__":
    unittest.main()


class SeasonExtrasTests(unittest.TestCase):
    def test_get_player_reports_basic_season_extras(self):
        from football_dss.assistant.store import open_store
        from football_dss.assistant.tools import AssistantTools
        tools = AssistantTools(open_store(ROOT))
        card = tools.get_player(name="Erling Haaland", season="2026/2027")
        extras = card.get("ek_sezon_istatistikleri")
        self.assertIsNotNone(extras)
        self.assertIn("isabetli şut", extras)
        self.assertEqual(extras["artı/eksi"], extras["sahadayken atılan gol"] - extras["sahadayken yenilen gol"])


class FastPathTests(unittest.TestCase):
    def test_question_season_parsing(self):
        self.assertEqual(chat.question_season("Haaland 2024/25 sezonunda"), "2024/2025")
        self.assertEqual(chat.question_season("2025-2026 golleri"), "2025/2026")
        self.assertIsNone(chat.question_season("4-3-3 ile 120 mn"))
        self.assertIsNone(chat.question_season("son sezon"))

    def test_prefetched_profile_allows_single_call_and_keeps_system_prompt_static(self):
        class Linked(FakeTools):
            def link_names(self, question):
                return {"known": [{"player_id": "p_9", "name": "Pedri"}], "unknown": []}

            def fact_card(self, pid):
                return {"oyuncu": "Pedri", "kulup": "Barcelona"}

            def get_player(self, player_id=None, season=None):
                self.asked = (player_id, season)
                return {"oyuncu": "Pedri", "kulup": "Barcelona", "sezon": season or "2026/2027", "gol": 4}
        tools = Linked()
        sent = []
        result = chat.run_chat(tools, [{"role": "user", "content": "Pedri 2025/26'da kaç gol attı?"}], model="t",
                               post=lambda path, payload, timeout: sent.append(payload) or {"message": {"content": "Pedri 4 gol attı."}})
        self.assertEqual(len(sent), 1)                                   # answered without a tool round
        self.assertEqual(tools.asked, ("p_9", "2025/2026"))
        self.assertEqual(result["verification"]["unverified"], [])
        self.assertTrue(result["tools"][0]["prefetched"])
        messages = sent[0]["messages"]
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertNotIn("p_9", messages[0]["content"])                  # cache-friendly: nothing question-specific in system
        self.assertIn("get_player sonucu", messages[1]["content"])


class PrefetchScopeTests(unittest.TestCase):
    def test_multi_season_and_similarity_questions_are_not_prefetched(self):
        class T:
            def get_player(self, **kw):
                return {"oyuncu": "x"}
        known = [{"player_id": "p_1", "name": "Arda Güler"}]
        self.assertEqual(chat.prefetch_profiles(T(), known, "Arda Güler'in sezon sezon gelişimini özetle."), [])
        self.assertEqual(chat.prefetch_profiles(T(), known, "Arda Güler'e benzeyen oyuncular"), [])
        self.assertEqual(len(chat.prefetch_profiles(T(), known, "Arda Güler kaç gol attı?")), 1)
        self.assertEqual(chat.prefetch_profiles(T(), known * 2, "A ile B"), [])


@unittest.skipUnless(WEB_MANIFEST.exists(), "web export not built")
class RelationalStoreAndSqlToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = open_store(ROOT)
        cls.tools = AssistantTools(cls.con, None, {})

    def test_schema_is_normalised_with_foreign_keys(self):
        tables = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"player", "club", "season", "profile", "profile_club", "market_value", "first_half", "season_extra"} <= tables)
        self.assertEqual(self.con.execute("PRAGMA foreign_key_check").fetchall(), [])
        # one player row per person, clubs only once, profiles reference both
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM player").fetchone()[0],
                         self.con.execute("SELECT COUNT(DISTINCT player_id) FROM profile").fetchone()[0])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM club").fetchone()[0],
                         self.con.execute("SELECT COUNT(DISTINCT club_name) FROM club").fetchone()[0])
        view = self.con.execute("SELECT clubs FROM players WHERE player_name = 'Erling Haaland' AND season = '2026/2027'").fetchone()
        self.assertEqual(view[0], "Manchester City")

    def test_sql_tool_answers_aggregate_questions(self):
        result = self.tools.call("sql_query", {"sql": "SELECT league, COUNT(*) AS n FROM players WHERE season = '2025/2026' GROUP BY league ORDER BY league;"})
        self.assertEqual(result["sutunlar"], ["league", "n"])
        self.assertEqual(len(result["satirlar"]), 5)
        expected = self.con.execute("SELECT COUNT(*) FROM players WHERE season = '2025/2026'").fetchone()[0]
        self.assertEqual(sum(row[1] for row in result["satirlar"]), expected)

    def test_sql_tool_refuses_ranking_by_row_count(self):
        # evaluation run 5: "most yellow cards" answered with COUNT(*) per player -> every player "1 card"
        bad = ("SELECT player_name, season, league, COUNT(*) as yellow_cards FROM players WHERE season = '2025/2026' "
               "AND league = 'La Liga' AND ex_yellow_cards > 0 GROUP BY player_name, season, league ORDER BY yellow_cards DESC LIMIT 3")
        with self.assertRaisesRegex(ToolError, "ORDER BY"):
            self.tools.sql_query(bad)
        good = self.tools.sql_query("SELECT player_name, ex_yellow_cards FROM players WHERE season = '2025/2026' "
                                    "AND league = 'La Liga' ORDER BY ex_yellow_cards DESC LIMIT 3")
        self.assertGreater(good["satirlar"][0][1], 1)
        # counting rows per league or nation is still allowed
        self.assertEqual(len(self.tools.sql_query("SELECT nation, COUNT(*) n FROM players WHERE season = '2025/2026' "
                                                  "GROUP BY nation ORDER BY n DESC LIMIT 2")["satirlar"]), 2)

    def test_sql_tool_is_read_only_single_statement_and_bounded(self):
        for bad in ("DELETE FROM profile", "UPDATE player SET player_name = 'x'", "SELECT 1; DROP TABLE player",
                    "PRAGMA table_info(player)", "ATTACH DATABASE 'x.db' AS x", "WITH x AS (SELECT 1) DELETE FROM club"):
            with self.assertRaises(ToolError, msg=bad):
                self.tools.sql_query(bad)
        rows = self.tools.sql_query("SELECT profile_id FROM profile")
        self.assertEqual(rows["satir_sayisi"], 50)
        self.assertTrue(rows["kisaltildi"])
        with self.assertRaises(ToolError):
            self.tools.sql_query("WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT COUNT(*) FROM r")
        self.assertEqual(self.tools.sql_query("SELECT COUNT(*) FROM season")["satirlar"], [[10]])


@unittest.skipUnless(WEB_MANIFEST.exists(), "web export not built")
class NationalityWordTests(unittest.TestCase):
    def test_nationality_adjectives_are_not_unknown_names(self):
        tools = AssistantTools(open_store(ROOT), None, {})
        for question in ("2025/26 sezonunda Premier League'de kaç Brezilyalı oyuncu oynadı?",
                         "Bundesliga'daki Fransız ve Arjantinli oyuncuları say."):
            self.assertEqual(tools.link_names(question)["unknown"], [], question)
        self.assertTrue(tools.link_names("Kerem Zorlubaşoğlu kaç gol attı?")["unknown"])
