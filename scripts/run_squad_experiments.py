"""Record actual nominal, greedy and budget-sensitivity results."""
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.squad import solve_scenario

if __name__ == "__main__":
    pool = json.loads((ROOT / "data/processed/squad_pool_2024_2025.json").read_text(encoding="utf-8"))
    results = [solve_scenario(pool, {"budget_eur": int(budget * 1_000_000)}) for budget in pool["config"]["example_budgets_million_eur"]]
    impossible = solve_scenario(pool, {"budget_eur": 0})
    if impossible["optimized"]["status"] != "infeasible":
        raise AssertionError("Zero budget must be infeasible for strictly positive costs")
    changes = []
    for left, right in zip(results, results[1:]):
        a = {item["transfermarkt_id"] for item in left["optimized"]["selected"]}
        b = {item["transfermarkt_id"] for item in right["optimized"]["selected"]}
        changes.append({"budgets_eur": [left["parameters"]["budget_eur"], right["parameters"]["budget_eur"]], "jaccard": len(a & b) / len(a | b) if a | b else None})
    report = {"pool_version": pool["pool_version"], "solver_code_sha256": hashlib.sha256((ROOT / "src/football_dss/squad.py").read_bytes()).hexdigest(),
              "scenarios": results, "zero_budget_status": impossible["optimized"]["status"], "budget_changes": changes}
    (ROOT / "reports/squad_experiments.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")
    lines = ["# İlk bütçeli kadro deneyi", "", "2024/25 gözlemlerine ve 1 Temmuz 2025 veya öncesindeki tarihli piyasa değerlerine dayalı betimsel senaryodur. Gerçek transfer bedeli/maaş veya gelecek performans tahmini değildir.", "",
             f"Havuz: `{pool['pool_version']}`. Diziliş 1 GK, 4 DF, 3 MF, 3 FW. Puan, insan ağırlıklı eski sezon referans yüzdelikleridir. Aynı oyuncu yerel ve Transfermarkt kimliğinde en fazla bir kez seçilir.", "",
             "| Bütçe (milyon EUR) | Çözücü durumu | Kadro maliyeti (milyon EUR) | Toplam tercih puanı | Açgözlü puan | Fark | Süre (sn) | Bağıl açıklık |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for result in results:
        model, greedy = result["optimized"], result["greedy"]
        lines.append(f"| {result['parameters']['budget_eur']/1e6:g} | {model['status']} | {model.get('total_cost_eur', 0)/1e6:.3f} | {model.get('total_score', 0):.3f} | {greedy.get('total_score', 0):.3f} ({greedy['status']}) | {result['score_gain_over_greedy']} | {model['seconds']:.4f} | {model['mip_gap']} |")
        print({"budget": result["parameters"]["budget_eur"], "status": model["status"], "cost": model.get("total_cost_eur"), "score": model.get("total_score"), "greedy": greedy.get("total_score"), "gap": model["mip_gap"]}, flush=True)
    lines += ["", f"Sıfır bütçe kontrolü: `{report['zero_budget_status']}`. Ardışık bütçelerde seçilen oyuncuların Jaccard değerleri: `{changes}`.", "",
              "Amaç puanının artması gerçek maç başarısının arttığını göstermez. Açgözlü referans GK→DF→MF→FW sırasıyla puan/maliyet oranına göre seçer; aynı bütçe/uygunluk/tek oyuncu kısıtları kontrol edilir. Tam kadro kuramazsa başarısızlık raporlanır. Optimum ifadesi seçilen amaç ve çözücü toleransıyla sınırlıdır; süre sınırında bulunan kadro optimum diye gösterilmez.", "",
              "Küçük örneklerde tam sayımla doğrulama `tests/test_squad.py` içinde, kaynak/maliyet eşlemesi `05_valuation_matching.md` içindedir. Robust senaryolar, yaş/maaş, takım kimyası ve ayrıntılı CB/FB slotları bu ilk deneyde yoktur.", ""]
    (ROOT / "reports/06_squad_optimization.md").write_text("\n".join(lines), encoding="utf-8")
