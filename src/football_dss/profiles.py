"""Chronological, auditable exploratory player-style models (not performance forecasts)."""

from collections import Counter, defaultdict
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sqlite3
import time
import warnings

import joblib
import numpy as np
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")


def validate_protocol(config):
    training = config["training_seasons"]
    validation, evaluation = config["validation_season"], config["evaluation_season"]
    if not training or len(set(training)) != len(training) or not max(training) < validation < evaluation:
        raise ValueError("Seasons must be unique and chronological: training < validation < evaluation")
    if config["refit_after_validation"]:
        raise ValueError("This frozen experiment does not refit on validation or evaluation")
    forbidden = {"player_name", "player_id", "age_reported", "league", "club", "goals", "assists", "expected_goals", "cost"}
    if forbidden.intersection(feature["key"] for feature in config["features"]):
        raise ValueError("Identity, quality targets and cost cannot enter this style model")


def feature_matrix(rows, features):
    matrix = []
    for row in rows:
        values = []
        for feature in features:
            value = row[feature["key"]]
            if value is None:
                values.append(np.nan)
                continue
            if not np.isfinite(value) or value < 0:
                raise ValueError(f"Invalid {feature['key']} in {row['profile_id']}")
            if feature["per90"]:
                if row["minutes"] <= 0:
                    raise ValueError("Per-90 features require positive minutes")
                value = value * 90 / row["minutes"]
            elif feature["key"].endswith("_pct") and value > 100:
                raise ValueError("Percentage is outside [0, 100]")
            values.append(value)
        matrix.append(values)
    return np.asarray(matrix, dtype=float).reshape(len(rows), len(features))


class StylePreprocessor:
    """All imputations, clipping boundaries and scaling are learned on training rows."""

    def __init__(self, features, quantiles=(0.01, 0.99)):
        self.features = features
        self.quantiles = quantiles
        self.log_columns = np.asarray([feature["per90"] for feature in features])

    def _transform_counts(self, matrix):
        matrix = np.array(matrix, dtype=float, copy=True)
        matrix[:, self.log_columns] = np.log1p(matrix[:, self.log_columns])
        return matrix

    def fit(self, matrix):
        transformed = self._transform_counts(matrix)
        if np.any(np.all(np.isnan(transformed), axis=0)):
            raise ValueError("A training feature is entirely missing")
        self.median = np.nanmedian(transformed, axis=0)
        self.lower, self.upper = np.nanquantile(transformed, self.quantiles, axis=0)
        filled = np.where(np.isnan(transformed), self.median, transformed)
        self.scaler = StandardScaler().fit(np.clip(filled, self.lower, self.upper))
        self.training_rows = len(matrix)
        return self

    def transform(self, matrix):
        transformed = self._transform_counts(matrix)
        filled = np.where(np.isnan(transformed), self.median, transformed)
        return self.scaler.transform(np.clip(filled, self.lower, self.upper))

    def inverse_centers(self, centers):
        values = self.scaler.inverse_transform(centers)
        values[:, self.log_columns] = np.expm1(values[:, self.log_columns])
        return values

    def metadata(self):
        return {"training_rows": self.training_rows, "median_transformed": self.median.tolist(),
                "clip_lower_transformed": self.lower.tolist(), "clip_upper_transformed": self.upper.tolist(),
                "mean_transformed": self.scaler.mean_.tolist(), "scale_transformed": self.scaler.scale_.tolist()}


def eligible_rows(rows, config):
    accepted, exclusions = [], Counter()
    for row in rows:
        if not row["core_quality_ok"]:
            exclusions["quality_review"] += 1
        elif row["minutes"] < config["minimum_minutes"]:
            exclusions["below_minutes"] += 1
        elif row["reported_primary_position"] not in config["families"]:
            exclusions["not_outfield_family"] += 1
        elif sum(row[feature["key"]] is None for feature in config["features"]) > config["preprocessing"]["max_missing_features"]:
            exclusions["too_many_missing_features"] += 1
        else:
            accepted.append(row)
    return accepted, dict(exclusions)


def make_estimator(algorithm, k, config, seed):
    if algorithm == "kmeans":
        return KMeans(n_clusters=k, n_init=config["kmeans_n_init"], random_state=seed, max_iter=300)
    if algorithm == "gmm_diag":
        return GaussianMixture(n_components=k, covariance_type="diag", n_init=config["gmm_n_init"],
                               reg_covar=1e-5, random_state=seed, max_iter=300)
    raise ValueError(f"Unknown algorithm: {algorithm}")


def fit_checked(algorithm, k, config, matrix, seed):
    estimator = make_estimator(algorithm, k, config, seed)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ConvergenceWarning)
        estimator.fit(matrix)
    converged = not any(issubclass(item.category, ConvergenceWarning) for item in captured)
    converged = converged and bool(getattr(estimator, "converged_", True))
    return estimator, converged


def cluster_sizes(labels, k):
    return np.bincount(labels, minlength=k).astype(int).tolist()


def silhouette(matrix, labels, config):
    if len(set(labels)) < 2 or len(set(labels)) >= len(labels):
        return None
    return float(silhouette_score(matrix, labels, sample_size=min(config["silhouette_sample_size"], len(matrix)), random_state=config["seed"]))


def candidate_valid(candidate, config):
    for key in ("train_sizes", "validation_sizes"):
        sizes = candidate[key]
        threshold = max(config["minimum_cluster_size"], sum(sizes) * config["minimum_cluster_fraction"])
        if min(sizes) < threshold:
            return False
    return candidate["converged"] and candidate["validation_silhouette"] is not None


def select_candidate(candidates):
    valid = [candidate for candidate in candidates if candidate["eligible"]]
    if not valid:
        raise ValueError("No converged candidate satisfies the frozen selection rules")
    # This function deliberately has no evaluation scores in its input contract.
    return sorted(valid, key=lambda item: (-item["validation_silhouette"], item["algorithm"] != "kmeans", item["k"]))[0]


def bootstrap_indices(player_ids, rng):
    grouped = defaultdict(list)
    for index, player_id in enumerate(player_ids):
        grouped[player_id].append(index)
    identities = sorted(grouped)
    sampled = rng.choice(identities, size=len(identities), replace=True)
    return np.asarray([index for player_id in sampled for index in grouped[player_id]], dtype=int)


def fit_family(train, validation, evaluation, config, family):
    features = config["features"]
    raw_train, raw_validation = feature_matrix(train, features), feature_matrix(validation, features)
    preprocessing = StylePreprocessor(features, config["preprocessing"]["clip_quantiles"]).fit(raw_train)
    z_train, z_validation = preprocessing.transform(raw_train), preprocessing.transform(raw_validation)
    candidates, estimators = [], {}
    for algorithm in config["algorithms"]:
        for k in config["cluster_counts"]:
            estimator, converged = fit_checked(algorithm, k, config, z_train, config["seed"])
            train_labels, val_labels = estimator.predict(z_train), estimator.predict(z_validation)
            candidate = {"family": family, "algorithm": algorithm, "k": k, "converged": converged,
                         "train_sizes": cluster_sizes(train_labels, k), "validation_sizes": cluster_sizes(val_labels, k),
                         "validation_silhouette": silhouette(z_validation, val_labels, config)}
            candidate["eligible"] = candidate_valid(candidate, config)
            candidates.append(candidate)
            estimators[(algorithm, k)] = estimator
    choice = select_candidate(candidates)
    estimator = estimators[(choice["algorithm"], choice["k"])]
    reference = estimator.predict(z_validation)
    bootstrap = []
    for repeat in range(config["bootstrap_repeats"]):
        seed = config["seed"] + 100 + repeat
        indices = bootstrap_indices([row["player_id"] for row in train], np.random.default_rng(seed))
        bootstrap_preprocessing = StylePreprocessor(features, config["preprocessing"]["clip_quantiles"]).fit(raw_train[indices])
        model, converged = fit_checked(choice["algorithm"], choice["k"], config, bootstrap_preprocessing.transform(raw_train[indices]), seed)
        labels = model.predict(bootstrap_preprocessing.transform(raw_validation))
        bootstrap.append({"seed": seed, "training_rows": len(indices), "converged": converged,
                          "validation_ari": float(adjusted_rand_score(reference, labels))})
    # Evaluation is touched only after candidate selection and stability calculations.
    z_evaluation = preprocessing.transform(feature_matrix(evaluation, features))
    eval_labels = estimator.predict(z_evaluation)
    centers = estimator.cluster_centers_ if choice["algorithm"] == "kmeans" else estimator.means_
    inverse = preprocessing.inverse_centers(centers)
    clusters = []
    for cluster, center in enumerate(centers):
        distinctive = np.argsort(-np.abs(center))[:2]
        descriptors = [features[index]["label"] + (" yüksek" if center[index] >= 0 else " düşük") for index in distinctive]
        clusters.append({"id": cluster, "code": f"{family}-{cluster + 1}", "description": " · ".join(descriptors),
                         "center_z": center.tolist(), "center_rates": inverse[cluster].tolist()})
    valid_ari = [item["validation_ari"] for item in bootstrap if item["converged"]]
    summary = {"family": family, "selected_algorithm": choice["algorithm"], "k": choice["k"],
               "train_profiles": len(train), "validation_profiles": len(validation), "evaluation_profiles": len(evaluation),
               "training_unique_player_ids": len(set(row["player_id"] for row in train)),
               "validation_silhouette": choice["validation_silhouette"], "evaluation_silhouette": silhouette(z_evaluation, eval_labels, config),
               "evaluation_sizes": cluster_sizes(eval_labels, choice["k"]), "bootstrap": bootstrap,
               "bootstrap_ari_mean": float(np.mean(valid_ari)) if valid_ari else None,
               "bootstrap_ari_min": float(min(valid_ari)) if valid_ari else None,
               "bootstrap_converged": len(valid_ari), "clusters": clusters, "preprocessing": preprocessing.metadata(),
               "candidates": candidates}
    return preprocessing, estimator, summary


def run_experiment(root):
    started = time.perf_counter()
    config_path = root / "config/profile_experiment.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_protocol(config)
    audit = json.loads((root / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
    database = root / "data/processed/football.sqlite"
    if sha(database) != audit["output_sha256"]["football.sqlite"]:
        raise ValueError("Database differs from the audited snapshot")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute("SELECT * FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    accepted, exclusions = eligible_rows(rows, config)
    versions = {package: importlib.metadata.version(package) for package in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")}
    provenance = {"database_sha256": sha(database), "config_sha256": sha(config_path), "code_sha256": sha(Path(__file__)), "versions": versions}
    model_id = "style-v1-" + hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
    models, summaries = {}, {}
    with threadpool_limits(limits=1):
        for family in config["families"]:
            family_rows = [row for row in accepted if row["reported_primary_position"] == family]
            train = [row for row in family_rows if row["season"] in config["training_seasons"]]
            validation = [row for row in family_rows if row["season"] == config["validation_season"]]
            evaluation = [row for row in family_rows if row["season"] == config["evaluation_season"]]
            preprocessing, estimator, summary = fit_family(train, validation, evaluation, config, family)
            models[family], summaries[family] = (preprocessing, estimator), summary
            print(f"{family}: {summary['selected_algorithm']} k={summary['k']}; validation silhouette={summary['validation_silhouette']:.4f}; evaluation={summary['evaluation_silhouette']:.4f}; ARI={summary['bootstrap_ari_mean']:.4f}", flush=True)
    artifacts = root / "artifacts/profiles"
    artifacts.mkdir(parents=True, exist_ok=True)
    for family, (preprocessing, estimator) in models.items():
        joblib.dump({"model_id": model_id, "preprocessing": preprocessing, "estimator": estimator, "config": config}, artifacts / f"{family}.joblib")
    web_root = root / "apps/web/saha-analitik/dist"
    base_manifest = json.loads((web_root / "data/manifest.json").read_text(encoding="utf-8"))
    if base_manifest["total_profiles"] != len(rows):
        raise ValueError("Web base-data scope does not match the audited database")
    seasons = sorted({row["season"] for row in rows}, reverse=True)
    season_files, assigned = [], []
    with threadpool_limits(limits=1):
        for season in seasons:
            profiles = {}
            for family, (preprocessing, estimator) in models.items():
                current = [row for row in accepted if row["season"] == season and row["reported_primary_position"] == family]
                z = preprocessing.transform(feature_matrix(current, config["features"]))
                labels = estimator.predict(z)
                for row, vector, cluster in zip(current, z, labels, strict=True):
                    missing = [feature["key"] for feature in config["features"] if row[feature["key"]] is None]
                    profiles[row["profile_id"]] = {"family": family, "cluster": int(cluster), "z": np.round(vector, 7).tolist(), "imputed_features": missing}
                    assigned.append({"profile_id": row["profile_id"], "season": season, "family": family, "cluster": int(cluster)})
            relative = f"data/models/profiles_{season.replace('/', '_')}.json"
            file = web_root / relative
            json_write(file, {"model_id": model_id, "source_dataset_version": base_manifest["dataset_version"], "profiles": profiles})
            season_files.append({"season": season, "profiles": len(profiles), "path": relative, "sha256": sha(file)})
    report = {"model_id": model_id, "kind": "exploratory_style_clustering", "config": config, "provenance": provenance,
              "python": platform.python_version(), "total_source_profiles": len(rows), "accepted_profiles": len(accepted),
              "excluded_profiles": exclusions, "feature_missing_counts": {feature["key"]: sum(row[feature["key"]] is None for row in accepted) for feature in config["features"]},
              "families": summaries, "seconds": time.perf_counter() - started, "web_seasons": season_files}
    json_write(root / "reports/profile_experiment.json", report)
    json_write(artifacts / "model_metadata.json", report)
    manifest = {"schema_version": "style-model-web-v1", "model_id": model_id, "source_dataset_version": base_manifest["dataset_version"],
                "status": "trained_exploratory", "minimum_minutes": config["minimum_minutes"], "training_seasons": config["training_seasons"],
                "validation_season": config["validation_season"], "evaluation_season": config["evaluation_season"],
                "features": config["features"], "similarity": config["similarity"], "seasons": season_files,
                "families": {family: {key: value for key, value in summary.items() if key not in ("candidates", "bootstrap", "preprocessing")} for family, summary in summaries.items()}}
    json_write(web_root / "data/model_manifest.json", manifest)
    with (root / "reports/profile_candidates.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("family", "algorithm", "k", "converged", "eligible", "validation_silhouette", "train_sizes", "validation_sizes"))
        writer.writeheader()
        for summary in summaries.values():
            writer.writerows(summary["candidates"])
    json_write(artifacts / "assignments.json", assigned)
    lines = ["# İlk oyuncu profili ve benzerlik deneyi", "", f"Model: `{model_id}`. Çıktılar gerçek çalıştırmadan üretilmiştir.", "",
             "Eğitim 2017/18–2022/23, model seçimi 2023/24, son değerlendirme 2024/25. Ön işleme ve modeller yalnız eğitim sezonlarına uyduruldu; son değerlendirme seçimde kullanılmadı.", "",
             f"{len(rows):,} profilden {len(accepted):,} saha oyuncusu profili kapsamda. Hariç tutma nedenleri: `{exclusions}`.", "",
             "| Ana mevki | Seçilen model | k | Eğitim / doğrulama / son değerlendirme | Doğrulama silhouette | Son dönem silhouette | Bootstrap ARI ort. / en az |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for family, summary in summaries.items():
        lines.append(f"| {family} | {summary['selected_algorithm']} | {summary['k']} | {summary['train_profiles']} / {summary['validation_profiles']} / {summary['evaluation_profiles']} | {summary['validation_silhouette']:.4f} | {summary['evaluation_silhouette']:.4f} | {summary['bootstrap_ari_mean']:.4f} / {summary['bootstrap_ari_min']:.4f} |")
    lines += ["", "## Yorum ve sınırlar", "",
              "Silhouette ayrışmayı, oyuncu bazında beş bootstrap tekrarının ARI değeri atama kararlılığını ölçer. Bunlar doğruluk, başarı yüzdesi veya gerçek taktik rol etiketi değildir. K-means ve GMM adaylarının tümü `profile_candidates.csv` dosyasındadır. Yakınsama ve minimum küme boyutu kontrol edilir; son değerlendirme zayıfsa gizlenmez.", "",
              "Dokuz özellik içinde ad, yaş, maliyet, gol/asist veya xG yoktur. Oranlar toplam dakikadan hesaplanır; medyan, kırpma ve ölçek eğitimden gelir. Kaynakların tarihsel sıfırları ve ölçüm tanımlarının eşdeğerliği bağımsız doğrulanmamıştır. Aynı oyuncunun sezonlar arasında tekrar gözlenmesi nedeniyle bu, görülmemiş oyuncuya genelleme deneyi değildir.", "",
              "Aile içindeki yüksek/düşük etiketler standartlaştırılmış küme merkezinin betimlemesidir. Benzer adaylar aynı sezon ve ana mevki içinde Öklid uzaklığıyla bulunur; aynı kimlik çıkarılır ve adaylar oyuncuda tekilleştirilir. Mesafe transfer uygunluğu veya performans puanı değildir.", "",
              "Geçmiş sezonların web atamaları eğitim döneminin bitiminde kurulan sabit modelle yapılmıştır. Bu atamalar geriye dönük betimseldir; o eski sezonun sonunda bilinenlerle verilmiş karar gibi kullanılamaz. İlk bağımsız ileri atama dönemi 2023/24'tür.", "",
              "## Tekrar çalıştırma", "", "Python 3.12 proje ortamında `scripts/train_profiles.py` çalıştırılır. Kurulan sürümler `requirements-models.lock.txt`, ayarlar `config/profile_experiment.json` içindedir. Veri/yapılandırma/kod hash'leri JSON raporunda bulunur. Model dosyaları `artifacts/profiles`, web vektörleri `apps/web/saha-analitik/dist/data/models` içindedir. Tahmin ve kadro optimizasyonu henüz bu deneye dahil değildir.", ""]
    (root / "reports/04_profile_experiment.md").write_text("\n".join(lines), encoding="utf-8")
    return report
