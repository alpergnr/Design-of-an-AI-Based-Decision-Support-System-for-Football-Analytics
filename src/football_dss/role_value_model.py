"""Separate role models with lagged prices and point-in-time season history."""
from datetime import date
import math

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score

from .market_values import LEAGUE_ORDER, finite_sample_radius


class RoleFeatures:
    def __init__(self, family, config, price=False, performance=True):
        self.family, self.config, self.price, self.performance = family, config, price, performance
        self.metrics = config["role_metrics"][family]

    def fit(self, rows):
        unique = {(row["player_id"], period["season"]): period for row in rows for period in row["history"]}
        self.priors = {}
        for metric in self.metrics:
            field, denominator = metric["field"], metric["denominator"]
            valid = [row for row in unique.values() if row.get(field) is not None and (not denominator or (row.get(denominator) or 0) > 0)]
            self.priors[field] = sum(row[field] for row in valid) / sum(row[denominator] for row in valid) if valid and denominator else 0.0
        matrix, names = self.raw(rows)
        self.keep = ~np.all(np.isnan(matrix), axis=0)
        self.feature_names = [name for name, keep in zip(names, self.keep, strict=True) if keep]
        self.unavailable_training_features = [name for name, keep in zip(names, self.keep, strict=True) if not keep]
        matrix = matrix[:, self.keep]
        self.medians = np.nanmedian(matrix, axis=0)
        self.lower, self.upper = np.nanquantile(matrix, [.01, .99], axis=0)
        return self

    def metric(self, period, spec):
        if period is None or period.get(spec["field"]) is None:
            return np.nan
        value, denominator = period[spec["field"]], spec["denominator"]
        if denominator is None:
            return value / 100
        exposure = period.get(denominator)
        if not exposure or exposure <= 0:
            return np.nan
        prior_exposure = self.config["rate_prior_minutes"] if denominator == "minutes" else self.config["rate_prior_minutes"] / 90
        rate = (value + prior_exposure * self.priors[spec["field"]]) / (exposure + prior_exposure)
        return math.log1p(rate * (90 if denominator == "minutes" else 1))

    def raw(self, rows):
        names = ["age_at_origin", "age_squared", "origin_year", "history_seasons", "history_gap_years", "last_log_minutes", "last_minutes_per_appearance", "previous_log_minutes"]
        names += ["league_" + league for league in LEAGUE_ORDER]
        if self.price:
            names += ["baseline_log_eur", "baseline_age_days", "annual_price_log_change", "older_price_available"]
        if self.performance:
            for metric in self.metrics:
                names += [prefix + metric["field"] for prefix in ("last_", "previous_", "change_", "mean_observed_")]
        matrix = []
        for row in rows:
            history = row["history"]
            last = history[0] if history else None
            previous = history[1] if len(history) > 1 else None
            age = int(row["origin_date"][:4]) - row["birth_year"] if row.get("birth_year") is not None else row.get("age_reported")
            age = age if age is not None and 14 <= age <= 60 else np.nan
            minutes = last.get("minutes") if last else None
            appearances = last.get("appearances") if last else None
            vector = [age, age ** 2, int(row["origin_date"][:4]), len(history),
                      int(row["origin_date"][:4]) - int(last["season"][:4]) if last else np.nan,
                      math.log1p(minutes) if minutes is not None and minutes >= 0 else np.nan,
                      minutes / appearances if minutes is not None and appearances and appearances > 0 else np.nan,
                      math.log1p(previous["minutes"]) if previous and previous.get("minutes") is not None and previous["minutes"] >= 0 else np.nan]
            vector += [float(row["league"] == league) for league in LEAGUE_ORDER]
            if self.price:
                baseline, older = row.get("baseline_eur"), row.get("older_eur")
                vector += [math.log1p(baseline) if baseline else np.nan, row.get("baseline_age_days") if baseline else np.nan,
                           math.log1p(baseline) - math.log1p(older) if baseline and older else np.nan, float(bool(older))]
            if self.performance:
                for metric in self.metrics:
                    first, second = self.metric(last, metric), self.metric(previous, metric)
                    observed = [value for value in (first, second) if math.isfinite(value)]
                    consecutive = last and previous and int(last["season"][:4]) - int(previous["season"][:4]) == 1
                    vector += [first, second, first - second if consecutive and math.isfinite(first) and math.isfinite(second) else np.nan,
                               sum(observed) / len(observed) if observed else np.nan]
            matrix.append(vector)
        return np.asarray(matrix, dtype=float), names

    def transform(self, rows):
        matrix, _ = self.raw(rows)
        matrix = matrix[:, self.keep]
        missing = np.isnan(matrix)
        clipped = np.clip(np.where(missing, self.medians, matrix), self.lower, self.upper)
        # Standardize Ridge and HGB identically using training-only location/range.
        scale = np.where(self.upper > self.lower, self.upper - self.lower, 1)
        return np.hstack(((clipped - self.medians) / scale, missing.astype(float)))


def fit_bundle(rows, family, candidate, config, mode):
    price = mode == "delta"
    performance = "role" in candidate
    features = RoleFeatures(family, config, price=price, performance=performance).fit(rows)
    target = np.log1p([row["target_eur"] for row in rows])
    if price:
        target -= np.log1p([row["baseline_eur"] for row in rows])
    bounds = np.quantile(target, config["training_delta_prediction_clip_quantiles"]) if price else None
    estimator = None
    constant = 0.0 if candidate == "persistence" else float(np.median(target))
    if candidate.startswith("ridge"):
        estimator = Ridge(alpha=config["ridge_alpha"])
    elif candidate.startswith("hgb"):
        estimator = HistGradientBoostingRegressor(**config["hgb"])
    if estimator is not None:
        estimator.fit(features.transform(rows), target)
    return {"family": family, "mode": mode, "candidate": candidate, "features": features, "estimator": estimator, "constant": constant, "bounds": bounds}


def predict_log(bundle, rows):
    estimator = bundle["estimator"]
    prediction = estimator.predict(bundle["features"].transform(rows)) if estimator is not None else np.full(len(rows), bundle["constant"])
    if bundle["mode"] == "delta":
        if bundle["candidate"] != "persistence":
            prediction = np.clip(prediction, *bundle["bounds"])
        prediction += np.log1p([row["baseline_eur"] for row in rows])
    return np.maximum(0, prediction)


def metrics(rows, prediction, radius=None):
    truth = np.asarray([row["target_eur"] for row in rows], dtype=float)
    estimate = np.expm1(prediction)
    result = {"rows": len(rows), "mae_eur": float(mean_absolute_error(truth, estimate)),
              "mae_log1p": float(mean_absolute_error(np.log1p(truth), prediction)),
              "median_absolute_percentage_error": float(np.median(np.abs(truth - estimate) / truth)),
              "bias_eur": float(np.mean(estimate - truth)), "r2_eur": float(r2_score(truth, estimate))}
    if radius is not None:
        result["interval_coverage"] = float(np.mean(np.abs(np.log1p(truth) - prediction) <= radius))
        result["median_interval_width_eur"] = float(np.median(np.expm1(prediction + radius) - np.expm1(np.maximum(0, prediction - radius))))
    return result


def choose_and_fit(training, selection, calibration, evaluation, family, config, mode):
    candidates = config["delta_candidates" if mode == "delta" else "level_candidates"]
    subsets = [[row for row in rows if row["family"] == family and (mode != "delta" or row["baseline_eur"] is not None)] for rows in (training, selection, calibration, evaluation)]
    train, select, calibrate, test = subsets
    if len(train) < config["minimum_training_rows_per_family"] or min(map(len, (select, calibrate, test))) < 30:
        raise ValueError(f"Insufficient {family}/{mode} temporal samples")
    comparisons = []
    for candidate in candidates:
        bundle = fit_bundle(train, family, candidate, config, mode)
        score = metrics(select, predict_log(bundle, select))
        comparisons.append({"candidate": candidate, **score})
    winner = min(enumerate(comparisons), key=lambda item: (item[1]["mae_eur"], item[0]))[1]["candidate"]
    bundle = fit_bundle(train + select, family, winner, config, mode)
    cal_prediction = predict_log(bundle, calibrate)
    bundle["radius"] = finite_sample_radius(np.abs(np.log1p([row["target_eur"] for row in calibrate]) - cal_prediction), config["interval_alpha"])
    test_prediction = predict_log(bundle, test)
    score = metrics(test, test_prediction, bundle["radius"])
    baseline = metrics(test, np.log1p([row["baseline_eur"] for row in test])) if mode == "delta" else None
    result = {"family": family, "mode": mode, "selected_candidate": winner, "selection_candidates": comparisons,
              "training_rows": len(train), "selection_rows": len(select), "calibration_rows": len(calibrate), "evaluation": score,
              "persistence_evaluation": baseline, "beats_persistence_on_evaluation": score["mae_eur"] < baseline["mae_eur"] if baseline else None,
              "feature_names": bundle["features"].feature_names, "unavailable_training_features": bundle["features"].unavailable_training_features,
              "calibration_log_radius": bundle["radius"]}
    return bundle, result, test, test_prediction
