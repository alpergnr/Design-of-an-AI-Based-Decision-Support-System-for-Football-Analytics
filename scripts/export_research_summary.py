"""Export a compact, read-only summary of the thesis experiments for the web 'Bulgular' page."""
from collections import defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "apps/web/saha-analitik/dist/data/research_summary.json"


def load(name):
    return json.loads((ROOT / "reports" / name).read_text(encoding="utf-8"))


def main():
    value = load("role_value_experiment.json")
    conformal = load("conformal_experiment.json")
    subroles = load("subrole_experiment.json")
    robust = load("robust_squad_backtest.json")
    by_budget = defaultdict(lambda: defaultdict(list))
    for record in robust["records"]:
        if "score" in record:
            by_budget[record["budget_m"]][record["strategy"]].append(record)
    curve = {}
    for budget, strategies in sorted(by_budget.items()):
        curve[str(budget)] = {name: {"scenarios": len(items), "overrun_rate": sum(r["overrun"] for r in items) / len(items),
                                     "mean_score": sum(r["score"] for r in items) / len(items)} for name, items in strategies.items()}
    summary = {
        "schema_version": "research-summary-v1",
        "value_model": {"model_id": value["model_id"], "rows": value["overall_paired_evaluation"]["model"]["rows"],
                        "model_mae_eur": value["overall_paired_evaluation"]["model"]["mae_eur"],
                        "persistence_mae_eur": value["overall_paired_evaluation"]["persistence"]["mae_eur"],
                        "bootstrap_ci95": value["overall_paired_evaluation"]["bootstrap"]["model_minus_persistence_mae_eur_ci95"],
                        "by_date": {k: {"model": v["model"]["mae_eur"], "persistence": v["persistence"]["mae_eur"], "rows": v["model"]["rows"]} for k, v in value["evaluation_by_date"].items()}},
        "conformal": {"interval_id": conformal["interval_id"], "chosen": conformal["chosen"], "nominal": conformal["nominal_coverage"],
                      "backtest": {k: v["pooled"] for k, v in conformal["backtest"]["results"].items()},
                      "final": {k: v["pooled"] for k, v in conformal["final_test"].items()},
                      "conditional": conformal["conditional"], "bootstrap": conformal["chosen_minus_split_bootstrap"],
                      "backtest_dates": [conformal["backtest"]["calibrate_dates"], conformal["backtest"]["score_dates"]]},
        "subroles": {"labelled_rows": subroles["labelled_rows"], "labelled_players": subroles["labelled_players"],
                     "class_counts": subroles["class_counts"], "holdout_players": subroles["holdout_players"],
                     "feature_sets": {k: {"chosen": v["chosen"], "holdout": v["holdout"], "baseline": v["holdout_majority_baseline"],
                                          "cv": v["cv_macro_f1_by_candidate"], "confusion": v["holdout_confusion"]} for k, v in subroles["feature_sets"].items()},
                     "current": subroles["assignment_coverage_by_season"].get("2026/2027", {})},
        "robust": {"formation": robust["formation"], "budgets": robust["budgets_million_eur"], "gammas": robust["gammas"],
                   "pool_sizes": robust["pool_sizes"], "summary": robust["summary"], "paired": robust["paired_common_scenarios"], "by_budget": curve},
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
