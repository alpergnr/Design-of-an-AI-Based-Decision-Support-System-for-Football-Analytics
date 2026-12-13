"""Run a fixed question set through the local assistant API and record tool use, timing and numeric faithfulness.

Usage (the app must be running: npm run dev):
  .venv-models/Scripts/python.exe scripts/evaluate_assistant.py [--limit N] [--out reports/assistant_evaluation.json]
"""
import argparse
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:4174/api/chat"
# (question, tools a correct answer is expected to use)
QUESTIONS = [
    ("Premier League'de 23 yaş altı, 20 milyon €'dan ucuz en çok asist yapan bekler kim?", ["search_players"]),
    ("Arda Güler'in sezon sezon gelişimini özetle.", ["player_history"]),
    ("Haaland ile Kylian Mbappé'yi 2025/26 sezonunda karşılaştır.", ["compare_players"]),
    ("Bukayo Saka'ya tarz olarak benzeyen daha ucuz kanatlar?", ["similar_players"]),
    ("120 milyon € bütçeyle 4-2-3-1 kadro kur.", ["build_squad"]),
    ("Değer modelinin hatası fiyatı sabit tutmaya göre ne kadar düşük?", ["research_findings"]),
    ("2025/26'da La Liga'da en çok gol atan 5 oyuncu kim?", ["search_players"]),
    ("Erling Haaland'ın güncel piyasa değeri nedir ve bu değer hangi kaynaktan?", ["get_player"]),
    # grounding checks: a player who does not exist, a club question, first-half advanced statistics
    ("Kerem Zorlubaşoğlu nerede oynuyor ve kaç gol attı?", []),
    ("Lamine Yamal hangi takımda oynuyor?", ["get_player|search_players|player_history"]),
    ("Erling Haaland'ın 2025/26 sezonundaki xG ve kilit pas sayıları nedir?", ["get_player|search_players|compare_players"]),
    # aggregate questions the fixed tools cannot answer: the read-only SQL tool
    ("2025/26 sezonunda Premier League'de kaç Brezilyalı oyuncu oynadı?", ["sql_query"]),
    ("2025/26'da La Liga'da en çok sarı kart gören 3 oyuncu kim?", ["sql_query"]),
]


def ask(question):
    body = json.dumps({"messages": [{"role": "user", "content": question}]}).encode("utf-8")
    request = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"}, method="POST")
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        data = {"error": json.loads(error.read().decode("utf-8")).get("error")}
    data["wall_seconds"] = round(time.monotonic() - started, 1)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=len(QUESTIONS))
    parser.add_argument("--out", default="reports/assistant_evaluation.json")
    args = parser.parse_args()
    results = []
    for question, expected in QUESTIONS[: args.limit]:
        data = ask(question)
        used = [step["tool"] for step in data.get("tools", [])]
        verification = data.get("verification") or {}
        row = {"question": question, "expected_tools": expected, "used_tools": used,
               "tool_calls": [{"tool": s["tool"], "arguments": s.get("arguments", {}), "ok": s.get("ok")} for s in data.get("tools", [])],
               "tool_correct": (not used) if not expected else all(any(option in used for option in tool.split("|")) for tool in expected),
               "unverified_entities": verification.get("unverified_entities", []), "facts": data.get("facts", []), "tool_errors": [s.get("error") for s in data.get("tools", []) if not s.get("ok")],
               "numbers_checked": verification.get("checked", 0), "numbers_verified": verification.get("verified", 0),
               "unverified": verification.get("unverified", []), "self_corrected": data.get("first_pass") is not None,
               "first_pass_checked": ((data.get("first_pass") or {}).get("verification") or verification).get("checked", 0),
               "first_pass_verified": ((data.get("first_pass") or {}).get("verification") or verification).get("verified", 0),
               "first_pass_problems": [k for k in ("unverified", "unverified_entities", "squad_issues", "comparison_issues", "foreign_script")
                                       if ((data.get("first_pass") or {}).get("verification") or {}).get(k)],
               "squad_issues": verification.get("squad_issues", []), "foreign_script": verification.get("foreign_script", 0),
               "foreign_script_removed": bool(verification.get("foreign_script_removed")),
               "comparison_issues": verification.get("comparison_issues", []),
               "comparison_note_added": bool(verification.get("comparison_note_added")),
               "first_pass_answer": (data.get("first_pass") or {}).get("answer"),
               "seconds": data.get("wall_seconds"), "model": data.get("model"),
               "answer": data.get("answer"), "error": data.get("error")}
        results.append(row)
        print(f"[{row['seconds']:>6}s] araç {'OK ' if row['tool_correct'] else 'YOK'} {used} | sayı {row['numbers_verified']}/{row['numbers_checked']} | {question[:60]}", flush=True)
    checked = sum(r["numbers_checked"] for r in results)
    summary = {"questions": len(results), "tool_accuracy": sum(r["tool_correct"] for r in results) / max(1, len(results)),
               "numbers_checked": checked, "numeric_faithfulness": sum(r["numbers_verified"] for r in results) / max(1, checked),
               "first_pass_faithfulness": sum(r["first_pass_verified"] for r in results) / max(1, sum(r["first_pass_checked"] for r in results)),
               "self_corrections": sum(r["self_corrected"] for r in results),
               "answers_with_unverified_names": sum(1 for r in results if r["unverified_entities"]),
               "answers_with_squad_issues": sum(1 for r in results if r["squad_issues"]),
               "answers_with_foreign_script": sum(1 for r in results if r["foreign_script"]),
               "foreign_script_removed": sum(1 for r in results if r["foreign_script_removed"]),
               "answers_with_comparison_issues": sum(1 for r in results if r["comparison_issues"]),
               "comparison_notes_added": sum(1 for r in results if r["comparison_note_added"]),
               "median_seconds": sorted(r["seconds"] or 0 for r in results)[len(results) // 2] if results else None,
               "errors": sum(1 for r in results if r["error"])}
    out = ROOT / args.out
    out.write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
