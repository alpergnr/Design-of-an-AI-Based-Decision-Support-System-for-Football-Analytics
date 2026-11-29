"""Record current-season (2026/27) robust squad examples used in the thesis text."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.squad_current import scenario
from football_dss.valuations import write_json


def run():
    pool = json.loads((ROOT / "data/processed/squad_pool_current.json").read_text(encoding="utf-8"))
    examples = []
    for budget in (100_000_000, 150_000_000):
        for gamma in (0, 2, 5):
            result = scenario(pool, {"budget_eur": budget, "formation": "4-3-3", "gamma": gamma})
            r = result["robust"]
            examples.append({"budget_eur": budget, "gamma": gamma, "status": r["status"], "nominal_cost_eur": r.get("nominal_cost_eur"),
                             "worst_case_cost_eur": r.get("worst_case_cost_eur"), "upper_cost_eur": r.get("upper_cost_eur"), "total_score": r.get("total_score"),
                             "seconds": r["seconds"], "comparison": result.get("comparison"),
                             "selected": [{k: p[k] for k in ("slot_tr", "player_name", "clubs", "league", "subrole_tr", "subrole_basis", "cost_eur", "lower_eur", "upper_eur", "slot_score")} for p in r["selected"]]})
    write_json(ROOT / "reports/current_squad_examples.json", {"pool_version": pool["pool_version"], "decision_date": pool["config"]["decision_date"], "examples": examples})
    for e in examples:
        print(e["budget_eur"] // 10**6, e["gamma"], e["status"], e["nominal_cost_eur"], e["worst_case_cost_eur"], round(e["total_score"], 1), e["comparison"] and round(e["comparison"]["score_loss_pct"], 2), e["comparison"] and e["comparison"]["nominal_worst_case_at_gamma_eur"])


if __name__ == "__main__":
    run()
