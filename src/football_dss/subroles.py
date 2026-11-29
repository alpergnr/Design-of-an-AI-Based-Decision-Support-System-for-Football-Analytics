"""Detailed sub-roles: source labels where linked, statistical classifier otherwise.

Source label: Transfermarkt `sub_position` from the pinned player-scores snapshot
(v679, latest value date 2026-06-12). It is an undated snapshot attribute, not a
season-by-season tactical role. The classifier is a fallback for unlinked players and
is always labelled as an estimate with its class probability.
"""
import math

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SUBROLE_OF = {
    "Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "FB", "Right-Back": "FB",
    "Defensive Midfield": "DM", "Central Midfield": "CM", "Attacking Midfield": "AM",
    "Left Midfield": "W", "Right Midfield": "W", "Left Winger": "W", "Right Winger": "W",
    "Centre-Forward": "ST", "Second Striker": "ST",
}
SIDE_OF = {"Left-Back": "L", "Right-Back": "R", "Left Midfield": "L", "Right Midfield": "R", "Left Winger": "L", "Right Winger": "R"}
SUBROLE_ORDER = ("GK", "CB", "FB", "DM", "CM", "AM", "W", "ST")
SUBROLE_TR = {"GK": "Kaleci", "CB": "Stoper", "FB": "Bek", "DM": "Ön libero (6)", "CM": "Merkez orta saha (8)",
              "AM": "Hücumcu orta saha (10)", "W": "Kanat", "ST": "Santrfor"}
FAMILY_OF_SUBROLE = {"GK": "GK", "CB": "DF", "FB": "DF", "DM": "MF", "CM": "MF", "AM": "MF", "W": "FW", "ST": "FW"}
OUTFIELD = SUBROLE_ORDER[1:]

FULL_FEATURES = ("goals", "assists", "non_penalty_goals", "shots", "tackles_won", "interceptions",
                 "progressive_passes", "progressive_carries", "passes_attempted", "key_passes",
                 "passes_final_third", "passes_penalty_area", "tackles", "clearances", "non_penalty_xg")
REDUCED_FEATURES = ("goals", "assists", "non_penalty_goals", "shots", "tackles_won", "interceptions")
FAMILIES = ("DF", "MF", "FW")


def feature_vector(profile, fields):
    minutes = profile.get("minutes") or 0
    vector = []
    for field in fields:
        value = profile.get(field)
        vector.append(math.log1p(90 * value / minutes) if value is not None and minutes > 0 else np.nan)
    if "passes_attempted" in fields:
        attempted, completed = profile.get("passes_attempted"), profile.get("passes_completed")
        vector.append(completed / attempted if attempted and completed is not None else np.nan)
    families = set(profile.get("position_families") or [])
    vector += [float(family in families) for family in FAMILIES]
    vector.append(float(len(families) > 1))
    return vector


def feature_names(fields):
    names = [f"{field}_per90_log" for field in fields]
    if "passes_attempted" in fields:
        names.append("pass_completion")
    return names + [f"listed_{family}" for family in FAMILIES] + ["multi_family"]


def matrix(profiles, fields):
    return np.asarray([feature_vector(p, fields) for p in profiles], dtype=float)


def candidates(seed=42):
    return {
        "majority_by_family": None,
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
        "hgb": HistGradientBoostingClassifier(max_iter=200, max_leaf_nodes=15, learning_rate=0.08, l2_regularization=1.0,
                                             class_weight="balanced", random_state=seed),
    }


class MajorityByFamily:
    def fit(self, x, y):
        self.classes_ = np.array(OUTFIELD)
        self.table = {}
        for i, family in enumerate(FAMILIES):
            labels = y[x[:, -4 + i] == 1]
            values, counts = np.unique(labels, return_counts=True) if labels.size else (np.array(["CM"]), np.array([1]))
            self.table[family] = values[np.argmax(counts)]
        return self

    def predict(self, x):
        out = []
        for row in x:
            listed = [family for i, family in enumerate(FAMILIES) if row[-4 + i] == 1]
            out.append(self.table[listed[0]] if listed else "CM")
        return np.array(out)

    def predict_proba(self, x):
        prediction = self.predict(x)
        return np.array([[1.0 if c == p else 0.0 for c in self.classes_] for p in prediction])


def imputed(x, medians):
    return np.where(np.isnan(x), medians, x)


def build(name, seed=42):
    return MajorityByFamily() if name == "majority_by_family" else candidates(seed)[name]


def score(y_true, y_pred):
    return {"rows": int(len(y_true)), "accuracy": float(accuracy_score(y_true, y_pred)),
            "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
            "macro_f1": float(f1_score(y_true, y_pred, average="macro", labels=list(OUTFIELD), zero_division=0))}


def confusion(y_true, y_pred):
    return {"labels": list(OUTFIELD), "matrix": confusion_matrix(y_true, y_pred, labels=list(OUTFIELD)).tolist()}
