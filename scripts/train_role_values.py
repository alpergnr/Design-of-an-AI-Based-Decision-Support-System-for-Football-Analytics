"""Run the predeclared role/lag experiment without overwriting v1 checkpoints."""
from collections import Counter
from datetime import date, timedelta
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

import joblib
import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_audit import MATCHED
from football_dss.market_values import history_at, load_verified_values, rounded_eur
from football_dss.player_seasons import POSITION_ORDER
from football_dss.role_value_data import input_at, load_data, player_seasons, samples_for_dates
from football_dss.role_value_model import choose_and_fit, metrics, predict_log
from football_dss.valuations import cost_at_date, digest, match_identity, write_json


def bootstrap_difference(rows, prediction):
    groups = {}
    for row, point in zip(rows, prediction, strict=True):
        identity = row["transfermarkt_id"]
        difference = abs(math.expm1(float(point)) - row["target_eur"]) - abs(row["baseline_eur"] - row["target_eur"])
        value = groups.setdefault(identity, [0.0, 0])
        value[0] += difference
        value[1] += 1
    array = np.array(list(groups.values()))
    rng = np.random.default_rng(42)
    estimates = []
    for _ in range(200):
        draw = array[rng.integers(0, len(array), len(array))]
        estimates.append(float(np.sum(draw[:, 0]) / np.sum(draw[:, 1])))
    return {"resamples": 200, "unit": "source_player_ID", "model_minus_persistence_mae_eur_ci95": np.quantile(estimates, [.025, .975]).tolist(), "does_not_cover_date_regime_uncertainty": True}


def forecast_value(row, bundles, results, config, model_id, original=None, historical=False):
    mode = "delta" if row["baseline_eur"] is not None else "level"
    bundle = bundles[row["family"]][mode]
    prediction = float(predict_log(bundle, [row])[0])
    selected = bundle["candidate"]
    if not row["history"] and row["baseline_eur"]:
        prediction, selected = math.log1p(row["baseline_eur"]), "persistence_low_information"
    radius = bundle["radius"]
    point = rounded_eur(math.expm1(prediction))
    spec = config["role_metrics"][row["family"]]
    last = row["history"][0] if row["history"] else {}
    observed = [item["field"] for item in spec if last.get(item["field"]) is not None]
    missing = [item["field"] for item in spec if last.get(item["field"]) is None]
    warnings = []
    if not row["history"]:
        warnings.append("no_completed_season_history")
    if row.get("birth_year") is None:
        warnings.append("missing_birth_year")
    if missing:
        warnings.append("missing_role_metrics_in_latest_season")
    if mode == "level":
        warnings.append("no_baseline_price")
    original = original or {}
    return {**original, "kind": "model_estimate", "value_eur": point, "lower_eur": min(point, max(0, int(math.expm1(max(0, prediction - radius))))),
            "upper_eur": max(point, int(math.expm1(prediction + radius))), "model_id": model_id, "method_version": "role-value-v2",
            "context": "retrospective_backcast" if historical else "current_season_archival_trained_estimate",
            "estimate_generated_as_of": config["as_of"], "is_verified_current": False, "valuation_date": None, "source_url": None,
            "forecast_origin": row["origin_date"], "forecast_target": row["target_date"], "horizon_days": config["horizon_days"],
            "family": row["family"], "prediction_method": selected, "prediction_mode": mode,
            "known_price_eur": row["baseline_eur"], "known_price_date": row["baseline_date"],
            "statistics_seasons": [period["season"] for period in row["history"]],
            "statistics_available_at": [period["available_at"] for period in row["history"]],
            "observed_role_metrics": observed, "missing_role_metrics": missing,
            "model_feature_names": bundle["features"].feature_names,
            "beats_persistence_on_evaluation": results[row["family"]][mode]["beats_persistence_on_evaluation"],
            "warnings": warnings, "experimental_only": True}


def run():
    config_path = ROOT / "config/role_value_experiment.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    phase_names = ("training", "selection", "calibration", "evaluation")
    dates = [config[name + "_target_dates"] for name in phase_names]
    if not all(max(first) < min(second) for first, second in zip(dates, dates[1:])):
        raise ValueError("Temporal phases overlap")
    frozen_paths = ["data/processed/football.sqlite", "config/squad_experiment.json", "apps/web/saha-analitik/dist/data/squad_pool.json",
                    "artifacts/market_values/production.joblib", "artifacts/market_values/evaluation.joblib", "data/processed/player_display_values.json"]
    protected = {path: digest(ROOT / path) for path in frozen_paths}
    data = load_data(ROOT, config)
    phases, exclusions = {}, {}
    for phase in phase_names:
        phases[phase], exclusions[phase] = samples_for_dates(data, config[phase + "_target_dates"], config)
    print(json.dumps({"phase_rows": {phase: len(rows) for phase, rows in phases.items()}, "additional_season": data["additional_report"]}), flush=True)
    provenance = {"config_sha256": digest(config_path), "data_code_sha256": digest(ROOT / "src/football_dss/role_value_data.py"),
                  "model_code_sha256": digest(ROOT / "src/football_dss/role_value_model.py"), "training_code_sha256": digest(Path(__file__)),
                  "database_sha256": digest(ROOT / "data/processed/football.sqlite"), "source_snapshot_sha256": digest(ROOT / "reports/kaggle_market_snapshot.json"),
                  "additional_archive_sha256": config["additional_season"]["sha256"], "protected_sha256": protected,
                  "verified_source_sha256": digest(ROOT / config["verified_current_values_file"]),
                  "runtime": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__}}
    model_id = "role-value-v2-" + hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
    bundles, results, all_test, all_predictions = {}, {}, [], []
    artifacts = ROOT / "artifacts/role_values_v2"
    artifacts.mkdir(parents=True, exist_ok=True)
    checkpoint_hashes = {}
    for family in POSITION_ORDER:
        bundles[family], results[family] = {}, {}
        for mode in ("delta", "level"):
            bundle, result, test, prediction = choose_and_fit(*(phases[phase] for phase in phase_names), family, config, mode)
            bundles[family][mode], results[family][mode] = bundle, result
            if mode == "delta":
                result["bootstrap"] = bootstrap_difference(test, prediction)
                all_test.extend(test)
                all_predictions.extend(prediction.tolist())
            path = artifacts / f"{family}_{mode}.joblib"
            joblib.dump({"model_id": model_id, "bundle": bundle}, path, compress=3)
            checkpoint_hashes[path.name] = digest(path)
            print(json.dumps({"family": family, "mode": mode, "selected": result["selected_candidate"], "evaluation": result["evaluation"], "baseline": result["persistence_evaluation"]}), flush=True)
    evaluation_prediction = np.array(all_predictions)
    overall = metrics(all_test, evaluation_prediction)
    overall_baseline = metrics(all_test, np.log1p([row["baseline_eur"] for row in all_test]))
    by_date = {}
    for target in config["evaluation_target_dates"]:
        mask = np.array([row["target_date"] == target for row in all_test])
        target_rows = [row for row, keep in zip(all_test, mask, strict=True) if keep]
        by_date[target] = {"model": metrics(target_rows, evaluation_prediction[mask]), "persistence": metrics(target_rows, np.log1p([row["baseline_eur"] for row in target_rows]))}
    current_profiles = json.loads((ROOT / "data/processed/current_player_seasons.json").read_text(encoding="utf-8"))["profiles"]
    legacy = json.loads((ROOT / "data/processed/player_display_values.json").read_text(encoding="utf-8"))["by_profile"]
    verified_sources = load_verified_values(ROOT / config["verified_current_values_file"], config["as_of"], config["maximum_source_observation_age_days"])
    display, current_audit = {}, []
    for historical, profiles in ((False, current_profiles), (True, data["additional"])):
        target = "2026-07-01" if historical else config["as_of"]
        origin = (date.fromisoformat(target) - timedelta(days=config["horizon_days"])).isoformat()
        for row in player_seasons(profiles):
            link = match_identity(row, data["identity_index"])
            sample = input_at(row, origin, target, data["timelines"].get(row["player_id"], []), link, data["histories"], config)
            original = legacy.get(row["profile_ids"][0], {})
            value = forecast_value(sample, bundles, results, config, model_id, original, historical)
            value.update(transfermarkt_id=link["transfermarkt_id"], identity_match_status=link["status"])
            observation = history_at(data["histories"], link["transfermarkt_id"], target)
            value.update(archive_value_eur=None, archive_valuation_date=None, archive_source_url=link.get("source_url"))
            if observation and not observation["conflict"] and observation["value_eur"] and observation["value_eur"] > 0:
                value.update(archive_value_eur=observation["value_eur"], archive_valuation_date=observation["date"])
            if historical:
                cost, _ = cost_at_date(observation, target, 180)
                if cost:
                    value.update(kind="archival_source", context="historical_snapshot", value_eur=cost["value_eur"], valuation_date=cost["valuation_date"],
                                 source_url=link.get("source_url"), lower_eur=None, upper_eur=None, model_id=None, estimate_generated_as_of=None)
            forecast = value
            if not historical and link.get("transfermarkt_id") in verified_sources:
                source = verified_sources[link["transfermarkt_id"]]
                value = {**forecast, **source, "kind": "verified_source", "is_verified_current": True, "lower_eur": None, "upper_eur": None,
                         "model_id": None, "estimate_generated_as_of": None, "experimental_estimate": forecast}
            if not historical:
                current_audit.append({"player_id": row["player_id"], "player_name": row["player_name"], "family": sample["family"],
                                      "origin_date": origin, "target_date": target, "statistics_seasons": forecast["statistics_seasons"],
                                      "prediction_method": forecast["prediction_method"], "baseline_eur": sample["baseline_eur"],
                                      "value_eur": forecast["value_eur"], "missing_role_metrics": forecast["missing_role_metrics"], "warnings": forecast["warnings"], "display_kind_before_evidence_policy": value["kind"]})
            for profile_id in row["profile_ids"]:
                display[profile_id] = value
    summary = {"schema_version": "role-value-report-v2", "model_id": model_id, "as_of": config["as_of"], "horizon_days": config["horizon_days"],
               "config": config, "provenance": provenance, "phase_counts": {phase: {"rows": len(rows), "baseline_available": sum(row["baseline_eur"] is not None for row in rows), "families": dict(Counter(row["family"] for row in rows))} for phase, rows in phases.items()},
               "phase_exclusions": exclusions, "families": results, "overall_paired_evaluation": {"model": overall, "persistence": overall_baseline, "bootstrap": bootstrap_difference(all_test, evaluation_prediction)},
               "evaluation_by_date": by_date, "additional_season": data["additional_report"], "checkpoint_sha256": checkpoint_hashes,
               "current_coverage": {"players": len(current_audit), "profiles": len(current_profiles), "prediction_methods": dict(Counter(row["prediction_method"] for row in current_audit)),
                                    "no_baseline_price": sum("no_baseline_price" in row["warnings"] for row in current_audit),
                                    "no_completed_history": sum("no_completed_season_history" in row["warnings"] for row in current_audit),
                                    "missing_metrics_by_family": {family: dict(Counter(field for row in current_audit if row["family"] == family for field in row["missing_role_metrics"])) for family in POSITION_ORDER}},
               "current_quotes_verified": sum(row["display_kind_before_evidence_policy"] == "verified_source" for row in current_audit), "release": "research_forecast_not_verified_current_quote; dated_source_records_keep_priority"}
    write_json(ROOT / "data/processed/player_values_v2.json", {"model_id": model_id, "as_of": config["as_of"], "by_profile": display})
    write_json(ROOT / "reports/role_value_experiment.json", summary)
    write_json(artifacts / "model_metadata.json", summary)
    write_json(ROOT / "apps/web/saha-analitik/dist/data/role_value_manifest.json", summary)
    write_json(ROOT / "reports/role_value_current_audit.json", current_audit)
    with (ROOT / "reports/role_value_samples.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        fields = ("phase", "player_id", "transfermarkt_id", "family", "origin_date", "target_date", "target_valuation_date", "target_eur", "baseline_eur", "baseline_date", "latest_statistics_available_at", "statistics_seasons")
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for phase, rows in phases.items():
            for row in rows:
                writer.writerow({**{key: row.get(key) for key in fields if key not in ("phase", "latest_statistics_available_at", "statistics_seasons")}, "phase": phase,
                                 "latest_statistics_available_at": row["history"][0]["available_at"], "statistics_seasons": ";".join(period["season"] for period in row["history"])})
    if not all(digest(ROOT / path) == sha for path, sha in protected.items()):
        raise ValueError("A frozen v1/historical artifact changed")
    lines = ["# Mevkiye göre 90 günlük değer modeli", "", f"Model: `{model_id}`. Hazırlama: {config['as_of']}.", "",
             "Dört mevki ayrı özellikler ve ayrı aday seçimiyle çalıştırıldı. Defansta gol/asist/şut kullanılmadı. Fiyat karar tarihinden önceki kayıttır; önceki iki erişilebilir sezon, yaş/lig/kullanım ve eski fiyat değişimi eklenir. Güncel birkaç haftalık istatistik tamamlanmış sezon girdisi olarak kullanılmadı.", "",
             "Hedefte karar tarihinden sonra yeni bir fiyat gözlemi şarttır. Kaydı olmayan dönemlerde fiyat değişmemiş varsayılmadı. Aynı oyuncular yıllar arasında tekrarlanabilir. Sezonların izleyen 1 Temmuz'da erişilebilir olduğu retrospektif varsayımdır; kaynak eski yayın sürümleriyle kanıtlanmış gerçek zamanlı bir kayıt değildir.", "",
             "| Aşama | Fiyat gözlemi | Önceki fiyatı olan |", "| --- | ---: | ---: |"]
    for phase, counts in summary["phase_counts"].items():
        lines.append(f"| {phase} | {counts['rows']} | {counts['baseline_available']} |")
    lines += ["", "## Yeni son değerlendirme", "", "2025 Ekim, 2026 Ocak ve 2026 Nisan hedefleri aday seçimi ve ön işleme uydurmada kullanılmadı. İlk v1'in yıllık sezon sonu deneyiyle farklı hedef/dönem olduğu için v1 MAE ile doğrudan iyileşme yüzdesi hesaplanmaz.", "",
              "| Mevki | Seçilen değişim modeli | Son test n | Model MAE EUR | Fiyatı sabit tut MAE EUR | Aralık kapsamı |", "| --- | --- | ---: | ---: | ---: | ---: |"]
    for family in POSITION_ORDER:
        result = results[family]["delta"]
        lines.append(f"| {family} | {result['selected_candidate']} | {result['evaluation']['rows']} | {result['evaluation']['mae_eur']:.0f} | {result['persistence_evaluation']['mae_eur']:.0f} | %{100 * result['evaluation']['interval_coverage']:.1f} |")
    lines += ["", f"Aynı {overall['rows']} gözlemde toplam MAE: model {overall['mae_eur']:.0f} EUR; fiyatı sabit tutma {overall_baseline['mae_eur']:.0f} EUR. Bu yalnız kaynağın yeni bir fiyat kaydettiği örneklerin sonucudur; güncel 24 Ekim fiyat doğruluğu değildir.", "",
              "Seçimde fiyatı sabit tutma en iyi çıkarsa o mevki için referans korunur. Son testte referansı geçmeyen model son teste bakılarak başka adayla değiştirilmedi; JSON'daki mevki bazlı bayrak sonucu gösterir. Oyuncu bazlı 200 bootstrap, MAE farkının aralığını raporlar; tarih/rejim belirsizliğini kapsadığı iddia edilmez.", "",
              f"2025/26 kaynağı: v36, {data['additional_report']['source_rows']} kulüp kaydı / {data['additional_report']['league_profiles']} lig profili. Kaynak güncellemesi 1 Haziran 2026; her oyuncunun sezonun tüm maçlarını kapsadığı varsayılmaz. Güncel {len(current_audit)} geçici oyuncunun {len(current_profiles)} profilinde v2 tahmini veya referansı hazırdır. Eksik geçmiş: {summary['current_coverage']['no_completed_history']}; başlangıç fiyatı yok: {summary['current_coverage']['no_baseline_price']}.", "",
              "## Sınırlılıklar ve kapsam", "", "Defans yalnız GK/DF/MF/FW ayrımındadır; stoper/bek etiketleri yoktur. Yeni kaynakta yaratıcı pas ve bazı savunma alanları eksiktir; eski sezondan gelenler tarihiyle kullanılır ve eksikler işaretlenir. Sözleşme, hava mücadelesi ve blok verisi icat edilmedi. Fiyatı bulunmayan oyuncu için mevki bazında ayrı düzey modeli kullanılır; kaynağı olmayan gerçek oyuncular üzerindeki hata doğrudan ölçülememiştir. Fiyat kapalı gölge değerlendirme sonuçları JSON'dadır.", "",
              "Tarihli kaynak kaydı ekranda önceliğini korur. Hiçbir tahmin güncel kaynak fiyatı olarak doğrulanmış değildir. Kaynak fiyatı kontrolü ve güncel bütçeli kadro ayrı işlerdir.", "",
              "[Protokol](../docs/15_mevkiye_gore_deger_modeli_v2.md). Yeniden üretim: `.\\.venv-models\\Scripts\\python.exe scripts/train_role_values.py`.", ""]
    (ROOT / "reports/14_role_value_experiment.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"model_id": model_id, "overall": overall, "baseline": overall_baseline, "current_coverage": summary["current_coverage"]}), flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        run()
