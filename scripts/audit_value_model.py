"""Audit the frozen v1 against a temporally valid last-price baseline."""
from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3
import sys

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_audit import table_rows
from football_dss.market_values import aggregate_players, history_at, regression_metrics, value_history
from football_dss.valuations import cost_at_date, digest, write_json


def main():
    report = json.loads((ROOT / "reports/market_value_experiment.json").read_text(encoding="utf-8"))
    path = ROOT / "artifacts/market_values/evaluation.joblib"
    assert digest(path) == report["checkpoint_sha256"]["evaluation.joblib"]
    artifact = joblib.load(path)
    database = ROOT / "data/processed/football.sqlite"
    assert digest(database) == report["provenance"]["historical_database_sha256"]
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        profiles = [dict(row) for row in connection.execute("SELECT * FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    player_rows = {(row["player_id"], row["season"]): row for row in aggregate_players(profiles)}
    with (ROOT / "reports/market_value_labels.csv").open(encoding="utf-8-sig", newline="") as handle:
        labels = [row for row in csv.DictReader(handle) if row["season"] == report["config"]["evaluation_season"]]
    inputs = [player_rows[(row["player_id"], row["season"])] for row in labels]
    predictions = artifact["estimator"].predict(artifact["features"].transform(inputs))
    snapshot = json.loads((ROOT / "reports/kaggle_market_snapshot.json").read_text(encoding="utf-8"))
    history = value_history(table_rows(ROOT, snapshot, "player_valuations.csv"))
    targets, model, baseline, exclusions = [], [], [], Counter()
    for label, prediction in zip(labels, predictions, strict=True):
        cutoff = f"{label['season'][:4]}-07-01"
        price, reason = cost_at_date(history_at(history, int(label["transfermarkt_id"]), cutoff), cutoff, 180)
        if price is None:
            exclusions[reason] += 1
            continue
        targets.append(int(label["target_eur"]))
        model.append(float(prediction))
        baseline.append(np.log1p(price["value_eur"]))
    current = json.loads((ROOT / "apps/web/saha-analitik/dist/data/players_2026_2027.json").read_text(encoding="utf-8"))
    raw = json.loads((ROOT / "data/processed/player_display_values.json").read_text(encoding="utf-8"))["by_profile"]
    arda = next(row for row in current if row["player_name"] == "Arda Güler")
    original = raw[arda["profile_id"]]
    unique = {row["player_id"]: raw[row["profile_id"]] for row in current}
    ratios = [value["value_eur"] / value["archive_value_eur"] for value in unique.values() if value.get("archive_value_eur")]
    audit = {"model_id": report["model_id"], "paired_evaluation_rows": len(targets), "all_evaluation_rows": len(labels),
             "paired_v1_model": regression_metrics(targets, np.array(model)), "paired_last_known_price": regression_metrics(targets, np.array(baseline)),
             "baseline_date_rule": "latest_positive_unconflicted_value_as_of_July_1_before_feature_season; maximum_age_180_days; same_paired_subset_for_both_methods",
             "baseline_exclusions": dict(exclusions),
             "current_comparison_to_older_archival_prices_not_current_accuracy": {"players": len(ratios), "median_model_to_archive_ratio": float(np.median(ratios)), "model_below_half_archival_value": sum(ratio < .5 for ratio in ratios), "model_above_twice_archival_value": sum(ratio > 2 for ratio in ratios)},
             "arda": {"input": {key: arda[key] for key in ("player_name", "birth_year", "reported_primary_position", "league", "minutes", "appearances", "goals", "assists", "shots", "tackles_won", "interceptions")},
                      "original_estimate_eur": original["value_eur"], "original_interval_eur": [original["lower_eur"], original["upper_eur"]],
                      "last_recorded_source_eur": original["archive_value_eur"], "last_recorded_source_date": original["archive_valuation_date"],
                      "display_kind": arda["market_value"]["kind"], "display_eur": arda["valuation_eur"], "verified_current": arda["market_value"]["is_verified_current"]},
             "diagnosis": "v1 omits price history, contracts, club and career trajectory; training on completed seasons does not validate early-season deployment; low-exposure shrinkage does not establish current valuation accuracy",
             "decision": "dated source records precede v1 estimates; estimates remain experimental; v1 frozen weights and original temporal experiment preserved",
             "next_model_requirement": "include strictly earlier price/date and multi-season history, benchmark persistence on identical temporal subsets; do not tune to Arda or use target-date value as an input"}
    write_json(ROOT / "reports/value_model_diagnostic.json", audit)
    model_mae, last_mae = audit["paired_v1_model"]["mae_eur"], audit["paired_last_known_price"]["mae_eur"]
    lines = ["# Arda Güler bildirimi: değer modelinin denetimi", "", "24 Ekim 2026. Önceki v1 çıktıları korunarak denetlendi; tek bir oyuncunun tahmini elle yükseltilmedi.", "",
             f"Arda'nın eski model tahmini {original['value_eur']:,} EUR, aralığı {original['lower_eur']:,}–{original['upper_eur']:,} EUR. Aynı kayıtta kaynak değeri {original['archive_value_eur']:,} EUR ve tarihi {original['archive_valuation_date']}. Bu kaynak kaydının Ekim için güncelliği doğrulanmadı.", "",
             "Girdiler: 21 yaş (sezon başlangıç yılı − doğum yılı), MF, La Liga, 499 dakika / 9 maç, 2 gol, 2 asist, 13 şut, 6 kazanılan müdahale, 1 top kesme. Oranlar 450 dakikalık eğitim mevki ortalamasına yaklaştırılıp eğitimdeki medyan/kırpma işlemlerinden geçiyor. İlk model fiyat geçmişi, sözleşme, kulüp ve uzun dönem gelişimi kullanmıyor. Bu bilgi eksikliği ve dönem değişimi nedeniyle oyuncu bazında yüksek sapma üretebiliyor; bu liste özelliklerin nedensel veya tek tek katkı açıklaması değildir.", "",
             "## Daha güçlü basit referans", "", f"2024/25'in {len(labels)} değerlendirme hedefinden sezon başlamadan önce uygun tarihli fiyatı olan {len(targets)} hedefte iki yöntem aynı alt kümede karşılaştırıldı. Referans: 1 Temmuz 2024 veya öncesindeki en son, en fazla 180 günlük fiyat. Gelecek fiyat kullanılmadı.", "",
             "| Yöntem | Aynı alt kümede EUR MAE |", "| --- | ---: |", f"| Dondurulmuş v1 | {model_mae:.0f} |", f"| Önceki fiyatı sabit tut | {last_mae:.0f} |", "",
             "Bu yeni denetim önceki mevki/lig medyanı referansından farklıdır. Sonuç aynı hedefler üzerinde değerlendirilir; referansın fiyatı olmayan oyuncular bu karşılaştırmanın dışında kalır. Yeni ölçümle aynı son değerlendirmeye tekrar bakıldığı için burası geliştirme sonrası denetimdir; yeni modelin bağımsız son testi sayılmaz.", "",
             "## Düzeltme", "", "Güncel sezonda güncelliği kontrol edilmiş kaynak varsa o gösterilir. Yoksa bilinen tarihli kaynak kaydı ana değer olur ve güncel olmadığı açıkça belirtilir. Deneysel model sonucu ayrı ayrıntıda korunur. Kaynak kaydı hiç olmayan oyuncuda yalnız deneysel tahmin gösterilir. Tüm keşif profilleri sayısal karşılığını korur; tarihsel kadro havuzu ve model ağırlıkları değişmedi.", "",
             "Modelin güncel fiyat tahmin doğruluğu düzeltilmiş veya kanıtlanmış sayılmaz. Sonraki değer modeli, karar tarihinden önceki fiyatı ve çok sezonlu geçmişi kullanmalı; aynı dönem/aynı oyuncu alt kümesinde fiyatı sabit tutma referansını geçmesi ölçülmeli. Tek Arda örneğine uyarlama veya hedef tarihteki fiyatın girdiye sızması yapılmamalı.", "",
             "Tekrar üretim: `.\\.venv-models\\Scripts\\python.exe scripts/audit_value_model.py`.", ""]
    (ROOT / "reports/12_value_model_diagnostic.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"paired_rows": len(targets), "model_mae_eur": model_mae, "last_price_mae_eur": last_mae, "arda": audit["arda"]}))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        main()
