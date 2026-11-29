"""Assign detailed sub-roles (stoper, bek, 6, 8, 10, kanat, santrfor).

Protocol
1. Labels: Transfermarkt sub_position from the pinned v679 players file; undated snapshot.
2. Training rows: 2021/22-2024/25 outfield league profiles with >= 600 minutes and a
   unique exact identity link. Older seasons are excluded to limit label drift.
3. Player-grouped hold-out: 20% of source player IDs (deterministic hash) never enter
   model selection. Selection: 5-fold GroupKFold macro-F1 on the remaining players.
4. Two feature sets are evaluated separately: full (2017/18-2024/25 sources) and reduced
   (fields present in the 2025/26 and 2026/27 sources).
5. Assignment priority per profile: linked source label > full classifier on the same or
   the latest earlier full-stat season > reduced classifier. Estimates keep probability.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import joblib
import numpy as np
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.subroles import (FULL_FEATURES, OUTFIELD, REDUCED_FEATURES, SIDE_OF, SUBROLE_OF, SUBROLE_TR,
                                   build, confusion, feature_names, imputed, matrix, score)
from football_dss.valuations import digest, write_json

TRAIN_SEASONS = ("2021/2022", "2022/2023", "2023/2024", "2024/2025")
FULL_SEASONS = {"2017/2018", "2018/2019", "2019/2020", "2020/2021", "2021/2022", "2022/2023", "2023/2024", "2024/2025"}
MIN_MINUTES = 600
CANDIDATES = ("majority_by_family", "logistic", "hgb")


def load_source_players():
    path = ROOT / "data/raw/kaggle/davidcariboo_player-scores/v679/players.csv.download"
    out = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            out[int(row["player_id"])] = {"sub_position": row["sub_position"] or None, "foot": row["foot"] or None,
                                          "height_cm": int(float(row["height_in_cm"])) if row["height_in_cm"] else None,
                                          "contract_expiration_date": (row["contract_expiration_date"] or "")[:10] or None,
                                          "international_caps": int(row["international_caps"]) if row["international_caps"] else None}
    return out, digest(path)


def load_profiles():
    connection = sqlite3.connect((ROOT / "data/processed/football.sqlite").as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    profiles = []
    for row in connection.execute("select * from player_seasons"):
        item = dict(row)
        item["position_families"] = json.loads(item["position_families"])
        profiles.append(item)
    for name in ("additional_player_seasons.json", "current_player_seasons.json"):
        profiles += json.loads((ROOT / "data/processed" / name).read_text(encoding="utf-8"))["profiles"]
    return profiles


def load_links():
    links = {}
    for key, value in json.loads((ROOT / "data/processed/identity_links.json").read_text(encoding="utf-8")).items():
        if value.get("status") == "unique_exact_name_birth_year":
            links[key] = value["transfermarkt_id"]
    current = json.loads((ROOT / "data/processed/current_player_identity_map.json").read_text(encoding="utf-8"))["players"]
    for value in current:
        if value.get("status") == "unique_exact_name_birth_year":
            links.setdefault(value["player_id"], value["transfermarkt_id"])
    return links


def held_out(identity):
    return int(hashlib.sha256(str(identity).encode()).hexdigest(), 16) % 5 == 0


def fit_set(fields, x_dev, y_dev, groups_dev):
    medians = np.nanmedian(x_dev, axis=0)
    medians = np.where(np.isnan(medians), 0, medians)
    folds = GroupKFold(n_splits=5)
    results = {}
    for name in CANDIDATES:
        truth, predicted = [], []
        for train, valid in folds.split(x_dev, y_dev, groups_dev):
            fold_medians = np.nanmedian(x_dev[train], axis=0)
            fold_medians = np.where(np.isnan(fold_medians), 0, fold_medians)
            model = build(name).fit(imputed(x_dev[train], fold_medians), y_dev[train])
            predicted += list(model.predict(imputed(x_dev[valid], fold_medians)))
            truth += list(y_dev[valid])
        results[name] = score(np.array(truth), np.array(predicted))
    chosen = max(CANDIDATES, key=lambda n: (round(results[n]["macro_f1"], 4), -CANDIDATES.index(n)))
    return chosen, results, medians


def run():
    source, source_sha = load_source_players()
    profiles = load_profiles()
    links = load_links()
    labelled = []
    for profile in profiles:
        identity = links.get(profile["player_id"])
        sub = source.get(identity, {}).get("sub_position") if identity else None
        if (profile["season"] in TRAIN_SEASONS and (profile.get("minutes") or 0) >= MIN_MINUTES and sub in SUBROLE_OF
                and SUBROLE_OF[sub] in OUTFIELD and "GK" not in profile["position_families"]):
            labelled.append((profile, SUBROLE_OF[sub], identity))
    y = np.array([label for _, label, _ in labelled])
    groups = np.array([identity for _, _, identity in labelled])
    test_mask = np.array([held_out(identity) for identity in groups])
    report = {"schema_version": "subroles-v1", "protocol": __doc__.strip(), "source_sha256": source_sha,
              "training_seasons": TRAIN_SEASONS, "minimum_minutes": MIN_MINUTES, "labelled_rows": int(len(y)),
              "labelled_players": int(len(set(groups))), "class_counts": dict(Counter(y.tolist())),
              "holdout_players": int(len(set(groups[test_mask]))), "feature_sets": {}}
    deployed = {}
    for set_name, fields in (("full", FULL_FEATURES), ("reduced", REDUCED_FEATURES)):
        x = matrix([p for p, _, _ in labelled], fields)
        chosen, cv, medians = fit_set(fields, x[~test_mask], y[~test_mask], groups[~test_mask])
        model = build(chosen).fit(imputed(x[~test_mask], medians), y[~test_mask])
        prediction = model.predict(imputed(x[test_mask], medians))
        baseline = build("majority_by_family").fit(imputed(x[~test_mask], medians), y[~test_mask]).predict(imputed(x[test_mask], medians))
        all_medians = np.where(np.isnan(np.nanmedian(x, axis=0)), 0, np.nanmedian(x, axis=0))
        final = build(chosen).fit(imputed(x, all_medians), y)
        deployed[set_name] = {"model": final, "medians": all_medians, "fields": fields, "candidate": chosen}
        report["feature_sets"][set_name] = {"features": feature_names(fields), "cv_macro_f1_by_candidate": cv, "chosen": chosen,
                                            "holdout": score(y[test_mask], prediction), "holdout_majority_baseline": score(y[test_mask], baseline),
                                            "holdout_confusion": confusion(y[test_mask], prediction)}
    # ---- assignment for every profile ----
    by_player = defaultdict(list)
    for profile in profiles:
        by_player[profile["player_id"]].append(profile)
    for items in by_player.values():
        items.sort(key=lambda p: p["season"])

    def predict(set_name, profile):
        item = deployed[set_name]
        x = imputed(matrix([profile], item["fields"]), item["medians"])
        proba = item["model"].predict_proba(x)[0]
        best = int(np.argmax(proba))
        return str(item["model"].classes_[best]), float(proba[best])

    assignments, sources = {}, Counter()
    for profile in profiles:
        identity = links.get(profile["player_id"])
        meta = source.get(identity, {}) if identity else {}
        sub = meta.get("sub_position")
        entry = {"family_listed": profile["position_families"], "transfermarkt_id": identity}
        if "GK" in profile["position_families"] and len(profile["position_families"]) == 1:
            entry.update(subrole="GK", basis="listed_goalkeeper", probability=None)
        elif sub in SUBROLE_OF and SUBROLE_OF[sub] != "GK":
            entry.update(subrole=SUBROLE_OF[sub], side=SIDE_OF.get(sub), basis="transfermarkt_snapshot", source_label=sub, probability=None)
        else:
            full_source = profile if profile["season"] in FULL_SEASONS else None
            if full_source is None:
                earlier = [p for p in by_player[profile["player_id"]] if p["season"] in FULL_SEASONS and (p.get("minutes") or 0) >= 300]
                full_source = earlier[-1] if earlier else None
            if full_source is not None:
                role, probability = predict("full", full_source)
                entry.update(subrole=role, basis="classifier_full", probability=probability, statistics_season=full_source["season"])
            else:
                role, probability = predict("reduced", profile)
                entry.update(subrole=role, basis="classifier_reduced", probability=probability, statistics_season=profile["season"])
        entry["subrole_tr"] = SUBROLE_TR[entry["subrole"]]
        for key in ("foot", "height_cm", "contract_expiration_date", "international_caps"):
            entry[key] = meta.get(key)
        assignments[profile["profile_id"]] = entry
        sources[(profile["season"], entry["basis"])] += 1
    coverage = defaultdict(dict)
    for (season, basis), count in sorted(sources.items()):
        coverage[season][basis] = count
    report["assignment_coverage_by_season"] = coverage
    report["current_season_subrole_counts"] = dict(Counter(assignments[p["profile_id"]]["subrole"] for p in profiles if p["season"] == "2026/2027"))
    artifacts = ROOT / "artifacts/subroles_v1"
    artifacts.mkdir(parents=True, exist_ok=True)
    joblib.dump(deployed, artifacts / "classifiers.joblib", compress=3)
    write_json(ROOT / "data/processed/player_subroles.json", {"schema_version": "subroles-v1", "source_snapshot": "player-scores v679 players.csv (latest value date 2026-06-12)",
                                                            "labels_are_undated_snapshot": True, "by_profile": assignments})
    write_json(ROOT / "reports/subrole_experiment.json", report)
    print(json.dumps({k: report["feature_sets"][k]["holdout"] | {"baseline_macro_f1": report["feature_sets"][k]["holdout_majority_baseline"]["macro_f1"], "chosen": report["feature_sets"][k]["chosen"]} for k in report["feature_sets"]}, indent=1))
    print(json.dumps({"labelled": report["labelled_rows"], "players": report["labelled_players"], "classes": report["class_counts"], "current": report["current_season_subrole_counts"], "coverage_2026": coverage["2026/2027"]}, indent=1))


if __name__ == "__main__":
    run()
