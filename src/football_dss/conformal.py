"""Conformal prediction intervals on top of the frozen role-value-v2 point model.

The point forecast f(x) (log1p EUR scale) is never refitted here. Only the
interval construction changes. Every method returns, for each row, a lower and
upper bound on the log1p EUR scale.

Methods
-------
split       Split conformal, one absolute-residual quantile per family (v2 baseline).
mondrian    Mondrian (group-conditional) split conformal; groups are price tiers
            whose cut points are learned from training rows only.
normalized  Locally adaptive split conformal. A scale model sigma(x) is fitted on
            out-of-sample residuals of a training-only refit on the selection
            period; scores are |y - f(x)| / sigma(x).
cqr         Conformalized quantile regression (Romano et al., 2019) with
            histogram gradient boosting quantile models on the 90-day log change.
*_recent    Same as the parent method but the conformal quantile uses only the
            most recent calibration target dates (drift-aware window).
"""
import math

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from .role_value_model import fit_bundle, predict_log


def conformal_quantile(scores, alpha):
    """Finite-sample (1-alpha)(1+1/n) empirical quantile used by split conformal."""
    scores = np.sort(np.asarray(scores, dtype=float))
    if scores.size == 0 or np.any(~np.isfinite(scores)):
        raise ValueError("Invalid conformal scores")
    rank = math.ceil((scores.size + 1) * (1 - alpha))
    if rank > scores.size:
        return float("inf")
    return float(scores[rank - 1])


def log_target(rows):
    return np.log1p(np.asarray([row["target_eur"] for row in rows], dtype=float))


def log_baseline(rows):
    return np.log1p(np.asarray([row["baseline_eur"] for row in rows], dtype=float))


def price_tier(rows, cuts):
    base = np.asarray([row["baseline_eur"] for row in rows], dtype=float)
    return np.digitize(base, cuts)


class FamilyIntervals:
    """All interval methods for one position family (delta mode)."""

    def __init__(self, family, point_bundle, config, alpha, tiers=3, hgb=None):
        self.family, self.point, self.config, self.alpha, self.tiers = family, point_bundle, config, alpha, tiers
        self.hgb = hgb or {"max_iter": 150, "max_leaf_nodes": 7, "min_samples_leaf": 40, "learning_rate": 0.05,
                           "l2_regularization": 10, "early_stopping": False, "random_state": 42}

    # ----- components learned without calibration or test rows -----
    def fit(self, training, selection):
        base = np.asarray([row["baseline_eur"] for row in training], dtype=float)
        self.cuts = np.quantile(base, np.linspace(0, 1, self.tiers + 1)[1:-1]).tolist()
        features = self.point["features"]
        # Honest residuals for the scale model: refit the selected candidate on training only.
        honest = fit_bundle(training, self.family, self.point["candidate"], self.config, "delta")
        residual = np.abs(log_target(selection) - predict_log(honest, selection))
        self.scale_model = HistGradientBoostingRegressor(loss="absolute_error", **self.hgb).fit(features.transform(selection), residual)
        self.scale_floor = float(np.quantile(residual, 0.10)) + 1e-3
        both = training + selection
        delta = log_target(both) - log_baseline(both)
        x = features.transform(both)
        self.q_low = HistGradientBoostingRegressor(loss="quantile", quantile=self.alpha / 2, **self.hgb).fit(x, delta)
        self.q_high = HistGradientBoostingRegressor(loss="quantile", quantile=1 - self.alpha / 2, **self.hgb).fit(x, delta)
        return self

    def sigma(self, rows):
        return np.maximum(self.scale_model.predict(self.point["features"].transform(rows)), self.scale_floor)

    def quantile_band(self, rows):
        x = self.point["features"].transform(rows)
        base = log_baseline(rows)
        low, high = self.q_low.predict(x), self.q_high.predict(x)
        return base + np.minimum(low, high), base + np.maximum(low, high)

    # ----- conformal step: uses calibration rows only -----
    def calibrate(self, calibration):
        y, f = log_target(calibration), predict_log(self.point, calibration)
        residual = np.abs(y - f)
        self.radius = {"split": conformal_quantile(residual, self.alpha)}
        groups = price_tier(calibration, self.cuts)
        self.radius["mondrian"] = {int(g): conformal_quantile(residual[groups == g], self.alpha) for g in np.unique(groups)}
        self.radius["normalized"] = conformal_quantile(residual / self.sigma(calibration), self.alpha)
        low, high = self.quantile_band(calibration)
        self.radius["cqr"] = conformal_quantile(np.maximum(low - y, y - high), self.alpha)
        self.calibration_rows = len(calibration)
        return self

    def interval(self, rows, method):
        f = predict_log(self.point, rows)
        if method == "split":
            low, high = f - self.radius["split"], f + self.radius["split"]
        elif method == "mondrian":
            fallback = self.radius["split"]
            r = np.array([self.radius["mondrian"].get(int(g), fallback) for g in price_tier(rows, self.cuts)])
            low, high = f - r, f + r
        elif method == "normalized":
            r = self.radius["normalized"] * self.sigma(rows)
            low, high = f - r, f + r
        elif method == "cqr":
            low, high = self.quantile_band(rows)
            low, high = low - self.radius["cqr"], high + self.radius["cqr"]
        else:
            raise ValueError(method)
        # Keep the point inside its interval and respect non-negative EUR values.
        return f, np.maximum(0, np.minimum(low, f)), np.maximum(high, f)


def interval_scores(rows, f, low, high, alpha):
    """Coverage, width and Winkler interval score (Gneiting & Raftery, 2007)."""
    y = log_target(rows)
    covered = (y >= low) & (y <= high)
    width = high - low
    winkler = width + (2 / alpha) * np.maximum(0, low - y) + (2 / alpha) * np.maximum(0, y - high)
    eur_low, eur_high = np.expm1(low), np.expm1(high)
    return {"rows": len(rows), "coverage": float(np.mean(covered)), "median_log_width": float(np.median(width)),
            "mean_interval_score_log": float(np.mean(winkler)),
            "median_width_eur": float(np.median(eur_high - eur_low)),
            "median_relative_width": float(np.median((eur_high - eur_low) / np.maximum(1.0, np.expm1(f))))}


METHODS = ("split", "mondrian", "normalized", "cqr")
