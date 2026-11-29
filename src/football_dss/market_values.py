"""Temporal archival-value regression and explicitly typed display valuations."""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date
import csv
import json
import math
import platform
from pathlib import Path
import sqlite3
from urllib.parse import urlparse

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from threadpoolctl import threadpool_limits

from .market_audit import MATCHED, table_rows
from .player_seasons import POSITION_ORDER, LEAGUES
from .valuations import cost_at_date, digest, match_identity, name_birth_index, write_json

LEAGUE_ORDER = tuple(dict.fromkeys(LEAGUES.values()))
SUM_FIELDS = ("minutes", "appearances", "goals", "assists", "shots", "tackles_won", "interceptions", "saves", "goals_against")


def aggregate_players(profiles):
    groups = defaultdict(list)
    for row in profiles:
        groups[(row["season"], row["player_id"])].append(row)
    output = []
    for (season, identity), group in sorted(groups.items()):
        dominant = sorted(group, key=lambda row: (-(row["minutes"] or 0), row["profile_id"]))[0]
        result = {key: dominant.get(key) for key in ("season", "player_name", "birth_year", "age_reported", "identity_status", "league", "reported_primary_position")}
        result.update(player_id=identity, core_quality_ok=all(row["core_quality_ok"] for row in group), profile_ids=[row["profile_id"] for row in group])
        for field in SUM_FIELDS:
            values = [row.get(field) for row in group]
            result[field] = sum(values) if all(value is not None for value in values) else None
        output.append(result)
    return output


class ValueFeatures:
    """Learn priors, imputation and clipping from the fitting split only."""
    def __init__(self, rate_fields, prior_minutes):
        self.rate_fields = rate_fields
        self.prior_minutes = prior_minutes

    def fit(self, rows):
        self.priors = {}
        for family in POSITION_ORDER:
            self.priors[family] = {}
            for field in self.rate_fields:
                eligible = [row for row in rows if row["reported_primary_position"] == family and row.get(field) is not None and row.get("minutes", 0) > 0]
                self.priors[family][field] = sum(row[field] for row in eligible) / sum(row["minutes"] for row in eligible) if eligible else 0.0
        matrix = self.raw(rows)
        if np.any(np.all(np.isnan(matrix), axis=0)):
            raise ValueError("An entire value-model feature is missing in training")
        self.medians = np.nanmedian(matrix, axis=0)
        self.lower = np.nanquantile(matrix, .01, axis=0)
        self.upper = np.nanquantile(matrix, .99, axis=0)
        return self

    def raw(self, rows):
        values = []
        for row in rows:
            year = int(row["season"][:4])
            age = year - row["birth_year"] if row.get("birth_year") is not None else row.get("age_reported")
            age = age if age is not None and 14 <= age <= 60 else np.nan
            minutes, appearances = row.get("minutes"), row.get("appearances")
            family = row["reported_primary_position"]
            vector = [age, minutes / appearances if minutes is not None and appearances and appearances > 0 else np.nan]
            for field in self.rate_fields:
                count = row.get(field)
                vector.append(90 * (count + self.prior_minutes * self.priors[family][field]) / (minutes + self.prior_minutes) if count is not None and minutes is not None and minutes > 0 else np.nan)
            vector.extend(float(family == item) for item in POSITION_ORDER)
            vector.extend(float(row["league"] == item) for item in LEAGUE_ORDER)
            values.append(vector)
        return np.asarray(values, dtype=float)

    def transform(self, rows):
        matrix = self.raw(rows)
        missing = np.isnan(matrix)
        clipped = np.clip(np.where(missing, self.medians, matrix), self.lower, self.upper)
        return np.hstack((clipped, missing.astype(float)))


def finite_sample_radius(residuals, alpha):
    scores = sorted(float(value) for value in residuals)
    if not scores or not 0 < alpha < 1 or any(not math.isfinite(value) or value < 0 for value in scores):
        raise ValueError("Invalid calibration scores")
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    if rank > len(scores):
        raise ValueError("Too few calibration observations for a finite interval")
    return scores[rank - 1]


def value_history(rows):
    histories = defaultdict(dict)
    for row in rows:
        identity, when = int(row["player_id"]), date.fromisoformat(row["date"][:10]).isoformat()
        raw = row.get("market_value_in_eur")
        value = float(raw) if raw else None
        if value is not None and (not math.isfinite(value) or value < 0 or not value.is_integer()):
            raise ValueError("Invalid source price")
        value = int(value) if value is not None else None
        prior = histories[identity].get(when)
        if prior is None:
            histories[identity][when] = {"date": when, "value_eur": value, "conflict": False}
        elif prior["value_eur"] != value:
            prior["conflict"] = True
    return {identity: (sorted(rows), rows) for identity, rows in histories.items()}


def history_at(histories, identity, when):
    if identity not in histories:
        return None
    dates, values = histories[identity]
    position = bisect_right(dates, when) - 1
    return values[dates[position]] if position >= 0 else None


def load_verified_values(path, as_of, maximum_observation_age):
    cutoff = date.fromisoformat(as_of)
    values = {}
    if not path.exists():
        return values
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["transfermarkt_id", "value_eur", "valuation_date", "observed_at", "source_url"]:
            raise ValueError("Verified value CSV schema changed")
        for row in reader:
            identity = int(row["transfermarkt_id"])
            value = int(row["value_eur"])
            valued, observed = date.fromisoformat(row["valuation_date"]), date.fromisoformat(row["observed_at"][:10])
            parsed = urlparse(row["source_url"])
            if identity <= 0 or value <= 0 or not parsed.hostname or parsed.scheme != "https" or valued > observed or observed > cutoff:
                raise ValueError("Invalid verified source value or date")
            if (cutoff - observed).days > maximum_observation_age:
                continue
            new = {"value_eur": value, "valuation_date": valued.isoformat(), "observed_at": observed.isoformat(), "source_url": row["source_url"]}
            previous = values.get(identity)
            if previous and previous["observed_at"] == new["observed_at"] and previous != new:
                raise ValueError("Conflicting verified source values")
            if previous is None or new["observed_at"] > previous["observed_at"]:
                values[identity] = new
    return values


def rounded_eur(value):
    if not math.isfinite(value):
        raise ValueError("Nonfinite predicted value")
    step = 10_000 if value >= 1_000_000 else 1000 if value >= 100_000 else 100
    return max(100, int(round(max(0, value) / step) * step))


def estimate_display(log_prediction, radius, row, model_id, as_of, historical=False):
    if not math.isfinite(log_prediction) or not math.isfinite(radius) or radius < 0:
        raise ValueError("Invalid prediction interval")
    point = rounded_eur(math.expm1(max(0, log_prediction)))
    lower = max(0, int(math.expm1(max(0, log_prediction - radius))))
    upper = max(point, int(math.expm1(max(0, log_prediction + radius))))
    warnings = []
    if (row.get("minutes") or 0) < 600:
        warnings.append("low_minutes")
    if row.get("birth_year") is None:
        warnings.append("missing_birth_year")
    if not row["core_quality_ok"]:
        warnings.append("source_quality_review")
    return {"kind": "model_estimate", "value_eur": point, "lower_eur": min(lower, point), "upper_eur": upper,
            "model_id": model_id, "estimate_generated_as_of": as_of, "is_verified_current": False,
            "context": "retrospective_backcast" if historical else "current_season_archival_trained_estimate",
            "warnings": warnings, "valuation_date": None, "source_url": None}


def train_model(rows, config):
    features = ValueFeatures(config["rate_fields"], config["rate_prior_minutes"]).fit(rows)
    parameters = {key: value for key, value in config["model"].items() if key != "algorithm"}
    estimator = HistGradientBoostingRegressor(**parameters)
    estimator.fit(features.transform(rows), np.log1p([row["target_eur"] for row in rows]))
    return features, estimator


def regression_metrics(truth, prediction, radius=None):
    y = np.asarray(truth, dtype=float)
    estimate = np.expm1(np.maximum(0, prediction))
    result = {"rows": len(y), "mae_eur": float(mean_absolute_error(y, estimate)),
              "mae_log1p": float(mean_absolute_error(np.log1p(y), prediction)),
              "median_absolute_percentage_error": float(np.median(np.abs(estimate - y) / y)),
              "r2_eur": float(r2_score(y, estimate))}
    if radius is not None:
        result["interval_empirical_coverage"] = float(np.mean(np.abs(np.log1p(y) - prediction) <= radius))
        result["median_interval_width_eur"] = float(np.median(np.expm1(np.maximum(0, prediction + radius)) - np.expm1(np.maximum(0, prediction - radius))))
    return result


def build_market_values(root):
    config_path = root / "config/market_value_experiment.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert max(config["training_seasons"]) < config["calibration_season"] < config["evaluation_season"]
    assert max(config["production_training_seasons"]) < config["production_calibration_season"] < config["current_season"]
    quality = json.loads((root / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
    database = root / "data/processed/football.sqlite"
    if digest(database) != quality["output_sha256"]["football.sqlite"]:
        raise ValueError("Historical statistics differ from audited data")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        profiles = [dict(row) for row in connection.execute("SELECT * FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    current_path = root / "data/processed/current_player_seasons.json"
    current = json.loads(current_path.read_text(encoding="utf-8"))
    historical_players = aggregate_players(profiles)
    current_players = aggregate_players(current["profiles"])
    snapshot_path = root / "reports/kaggle_market_snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    index = name_birth_index(table_rows(root, snapshot, "players.csv"))
    histories = value_history(table_rows(root, snapshot, "player_valuations.csv"))
    labelled, excluded, labels_seen = [], Counter(), set()
    for row in historical_players:
        link = match_identity(row, index)
        if not row["core_quality_ok"] or (row["minutes"] or 0) < config["minimum_training_minutes"]:
            excluded["quality_or_minutes"] += 1
            continue
        if link["status"] != MATCHED:
            excluded[link["status"]] += 1
            continue
        cutoff = f"{int(row['season'][:4]) + 1}-07-01"
        price, reason = cost_at_date(history_at(histories, link["transfermarkt_id"], cutoff), cutoff, config["maximum_label_age_days"])
        if price is None:
            excluded[reason] += 1
            continue
        label_key = (link["transfermarkt_id"], row["season"])
        if label_key in labels_seen:
            raise ValueError("Duplicate source player/season target")
        labels_seen.add(label_key)
        labelled.append({**row, "target_eur": price["value_eur"], "target_date": price["valuation_date"], "target_as_of": cutoff, "transfermarkt_id": link["transfermarkt_id"]})
    training = [row for row in labelled if row["season"] in config["training_seasons"]]
    calibration = [row for row in labelled if row["season"] == config["calibration_season"]]
    evaluation = [row for row in labelled if row["season"] == config["evaluation_season"]]
    if min(map(len, (training, calibration, evaluation))) < 100:
        raise ValueError("Insufficient temporal split for valuation experiment")
    features, estimator = train_model(training, config)
    cal_prediction = estimator.predict(features.transform(calibration))
    radius = finite_sample_radius(np.abs(np.log1p([row["target_eur"] for row in calibration]) - cal_prediction), config["interval_alpha"])
    test_prediction = estimator.predict(features.transform(evaluation))
    reference = defaultdict(list)
    for row in training:
        reference[(row["reported_primary_position"], row["league"])].append(math.log1p(row["target_eur"]))
    global_median = float(np.median(np.log1p([row["target_eur"] for row in training])))
    baseline_prediction = np.array([float(np.median(reference[(row["reported_primary_position"], row["league"])])) if reference[(row["reported_primary_position"], row["league"])] else global_median for row in evaluation])
    targets = [row["target_eur"] for row in evaluation]
    experiment = {"training_rows": len(training), "calibration_rows": len(calibration), "evaluation_rows": len(evaluation),
                  "model_evaluation": regression_metrics(targets, test_prediction, radius),
                  "baseline_evaluation": regression_metrics(targets, baseline_prediction), "calibration_log_radius": radius,
                  "evaluation_by_minutes": {}}
    for label, mask in (("under_600", np.array([row["minutes"] < 600 for row in evaluation])), ("at_least_600", np.array([row["minutes"] >= 600 for row in evaluation]))):
        if np.sum(mask) > 1:
            experiment["evaluation_by_minutes"][label] = regression_metrics(np.array(targets)[mask], test_prediction[mask], radius)
    provenance = {"config_sha256": digest(config_path), "code_sha256": digest(Path(__file__)), "historical_database_sha256": digest(database),
                  "current_data_sha256": digest(current_path), "snapshot_sha256": digest(snapshot_path),
                  "verified_source_csv_sha256": digest(root / config["verified_current_values_file"])}
    model_id = "value-v1-" + __import__("hashlib").sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
    artifacts = root / "artifacts/market_values"
    artifacts.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model_id": model_id + "-evaluation", "features": features, "estimator": estimator, "radius": radius}, artifacts / "evaluation.joblib", compress=3)
    production_training = [row for row in labelled if row["season"] in config["production_training_seasons"]]
    production_calibration = [row for row in labelled if row["season"] == config["production_calibration_season"]]
    deployed_features, deployed_estimator = train_model(production_training, config)
    production_cal_prediction = deployed_estimator.predict(deployed_features.transform(production_calibration))
    production_radius = finite_sample_radius(np.abs(np.log1p([row["target_eur"] for row in production_calibration]) - production_cal_prediction), config["interval_alpha"])
    joblib.dump({"model_id": model_id, "features": deployed_features, "estimator": deployed_estimator, "radius": production_radius}, artifacts / "production.joblib", compress=3)
    verified = load_verified_values(root / config["verified_current_values_file"], config["as_of"], config["maximum_current_source_observation_age_days"])
    all_rows = historical_players + current_players
    predictions = deployed_estimator.predict(deployed_features.transform(all_rows))
    display = {}
    for row, prediction in zip(all_rows, predictions, strict=True):
        historical = row["season"] != config["current_season"]
        value = estimate_display(float(prediction), production_radius, row, model_id, config["as_of"], historical)
        link = match_identity(row, index)
        value.update(transfermarkt_id=link["transfermarkt_id"], identity_match_status=link["status"], archive_value_eur=None, archive_valuation_date=None)
        if link["status"] == MATCHED:
            cutoff = f"{int(row['season'][:4]) + 1}-07-01" if historical else config["as_of"]
            archive = history_at(histories, link["transfermarkt_id"], cutoff)
            if archive and not archive["conflict"] and archive["value_eur"] and archive["value_eur"] > 0:
                value.update(archive_value_eur=archive["value_eur"], archive_valuation_date=archive["date"], archive_source_url=link["source_url"])
            if historical:
                cost, _ = cost_at_date(archive, cutoff, config["maximum_label_age_days"])
                if cost:
                    value = {**value, "kind": "archival_source", "value_eur": cost["value_eur"], "lower_eur": None, "upper_eur": None,
                             "valuation_date": cost["valuation_date"], "source_url": link["source_url"], "model_id": None, "estimate_generated_as_of": None, "context": "historical_snapshot"}
            elif link["transfermarkt_id"] in verified:
                source = verified[link["transfermarkt_id"]]
                value = {**value, **source, "kind": "verified_source", "lower_eur": None, "upper_eur": None,
                         "is_verified_current": True, "model_id": None, "estimate_generated_as_of": None, "context": "source_checked_current"}
        for profile_id in row["profile_ids"]:
            display[profile_id] = value
    current_values = [display[row["profile_id"]] for row in current["profiles"]]
    current_unique_values = [display[row["profile_ids"][0]] for row in current_players]
    report = {"schema_version": "market-value-report-v1", "model_id": model_id, "as_of": config["as_of"], "config": config,
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__, "joblib": joblib.__version__},
              "provenance": provenance, "experiment": experiment, "labelled_rows": len(labelled), "label_exclusions": dict(excluded),
              "labels_by_season": dict(Counter(row["season"] for row in labelled)),
              "production": {"training_rows": len(production_training), "calibration_rows": len(production_calibration), "log_radius": production_radius},
              "coverage": {"all_profiles": len(display), "current_profiles": len(current_values), "current_provisional_players": len(current_players),
                           "current_profile_kinds": dict(Counter(row["kind"] for row in current_values)),
                           "current_player_kinds": dict(Counter(row["kind"] for row in current_unique_values)),
                           "current_profiles_with_numeric_value": sum(row["value_eur"] > 0 for row in current_values),
                           "current_low_minute_player_estimates": sum("low_minutes" in row["warnings"] for row in current_unique_values)},
              "checkpoint_sha256": {name: digest(artifacts / name) for name in ("production.joblib", "evaluation.joblib")}}
    write_json(root / "data/processed/player_display_values.json", {"model_id": model_id, "as_of": config["as_of"], "by_profile": display})
    write_json(root / "reports/market_value_experiment.json", report)
    write_json(artifacts / "model_metadata.json", report)
    write_json(root / "apps/web/saha-analitik/dist/data/market_value_manifest.json", report)
    with (root / "reports/market_value_labels.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("player_id", "season", "transfermarkt_id", "target_eur", "target_date", "target_as_of"), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(labelled)
    metric = experiment["model_evaluation"]
    lines = ["# Piyasa değeri modeli: zaman ayrımlı ilk deney", "", f"Model: `{model_id}`. Hazırlama tarihi: {config['as_of']}.", "",
             f"Eğitim {len(training)}, kalibrasyon {len(calibration)}, son değerlendirme {len(evaluation)} oyuncu-sezon hedefi. Tekrar eden oyuncular farklı yıllarda bulunabilir. Fiyatlar kaynakta son tarih 12 Haziran 2026 olan arşivden gelir; bu model Ekim fiyatını doğrulamaz.", "",
             "| Son değerlendirme 2024/25 | Değer modeli | Mevki/lig medyanı |", "| --- | ---: | ---: |",
             f"| EUR MAE | {metric['mae_eur']:.0f} | {experiment['baseline_evaluation']['mae_eur']:.0f} |",
             f"| log(1+EUR) MAE | {metric['mae_log1p']:.4f} | {experiment['baseline_evaluation']['mae_log1p']:.4f} |",
             f"| Medyan mutlak yüzde hata | %{100 * metric['median_absolute_percentage_error']:.1f} | %{100 * experiment['baseline_evaluation']['median_absolute_percentage_error']:.1f} |",
             f"| EUR R² | {metric['r2_eur']:.4f} | {experiment['baseline_evaluation']['r2_eur']:.4f} |", "",
             f"Hedef %90 aralığın son değerlendirme kapsamı %{100 * metric['interval_empirical_coverage']:.1f}; medyan genişliği {metric['median_interval_width_eur']:.0f} EUR. Bu güncel sezon için kapsama garantisi değildir. Fiyat/performans dönemi ve tekrarlayan oyuncular nedeniyle bağımsız/değiştirilebilir örnekler varsayılmadı.", "",
             f"Üretim ayrı yeniden eğitim: {len(production_training)} hedef; kalibrasyon {len(production_calibration)} hedef. Güncel {len(current_values)} lig profili / {len(current_players)} geçici oyuncu için pozitif sayısal karşılık var. Türler: `{report['coverage']['current_player_kinds']}`. Kaynak değeri dosyası boşsa tüm güncel karşılıklar model tahminidir; Haziran fiyatı güncel diye gösterilmez.", "",
             "Düşük dakika, eksik doğum yılı ve kaynak kalite işaretleri saklanır. Güncel erken sezon başarısı gözlenmiş gerçek güncel fiyatlarla henüz ölçülmedi. Kalibrasyon aralığı geniş olabilir. Bu tahminler transfer bedeli, kaynak teklifi veya garanti fiyat değildir.", "",
             "Eski sezonlarda uygun arşiv değeri gösterilir; yoksa üretim modelinin geriye dönük tahminidir. Bu tahminler zaman ayrımlı deney sonucu olarak değerlendirilmez ve dondurulmuş tarihsel bütçeli kadro havuzunu değiştirmez.", "",
             "[Sözleşme](../docs/14_oyuncu_degeri_sozlesmesi.md). Tekrar çalıştırma: `.\\.venv-models\\Scripts\\python.exe scripts/train_market_values.py`.", ""]
    (root / "reports/10_market_value_experiment.md").write_text("\n".join(lines), encoding="utf-8")
    return report


def run_market_values(root):
    with threadpool_limits(limits=2):
        return build_market_values(root)
