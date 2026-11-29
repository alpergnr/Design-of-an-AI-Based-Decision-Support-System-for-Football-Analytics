"""Binary player-role assignment with independently checked solutions."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def validate_parameters(payload, pool):
    allowed = {"budget_eur", "formation", "league", "minimum_minutes", "pool_version"}
    if not isinstance(payload, dict) or set(payload) - allowed:
        raise ValueError("Desteklenmeyen istek alanı.")
    budget = payload.get("budget_eur", 50_000_000)
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not math.isfinite(budget) or budget < 0 or budget > 2_000_000_000 or int(budget) != budget:
        raise ValueError("Bütçe 0–2 milyar EUR arasında tam sayı olmalı.")
    formation = payload.get("formation", pool["config"]["default_formation"])
    if not isinstance(formation, str) or formation not in pool["config"]["formations"]:
        raise ValueError("Desteklenmeyen diziliş.")
    league = payload.get("league", "")
    if not isinstance(league, str) or league not in ["", *pool["coverage"]["by_league"]]:
        raise ValueError("Desteklenmeyen lig.")
    minutes = payload.get("minimum_minutes", 600)
    if isinstance(minutes, bool) or minutes not in (600, 900, 1800, 2700):
        raise ValueError("Dakika eşiği 600, 900, 1800 veya 2700 olmalı.")
    if payload.get("pool_version", pool["pool_version"]) != pool["pool_version"]:
        raise ValueError("Oyuncu havuzu güncellendi. Sayfayı yenileyin.")
    return {"budget_eur": int(budget), "formation": formation, "league": league, "minimum_minutes": int(minutes)}


def filter_candidates(pool, params):
    return [candidate for candidate in pool["candidates"] if candidate["minutes"] >= params["minimum_minutes"]
            and (not params["league"] or candidate["league"] == params["league"])]


def verify_selection(selected, slots, budget_eur=None):
    if len(selected) != sum(slots.values()) or Counter(item["assigned_role"] for item in selected) != Counter(slots):
        raise ValueError("Çözüm mevki sayılarını sağlamıyor.")
    for key in ("player_id", "transfermarkt_id"):
        if len({item[key] for item in selected}) != len(selected):
            raise ValueError("Aynı oyuncu birden fazla kez seçildi.")
    for item in selected:
        if item["assigned_role"] not in item["scores"] or item["assigned_role"] not in item["position_families"]:
            raise ValueError("Çözümde mevki uygunluğu ihlali var.")
        if item["cost_eur"] <= 0 or not math.isfinite(item["score"]):
            raise ValueError("Çözüm girdisi geçersiz.")
        if not math.isclose(item["score"], item["scores"][item["assigned_role"]], abs_tol=1e-7):
            raise ValueError("Çözüm puanı model girdisiyle uyuşmuyor.")
    total = sum(item["cost_eur"] for item in selected)
    if budget_eur is not None and total > budget_eur:
        raise ValueError("Çözüm bütçeyi aşıyor.")
    return {"total_cost_eur": total, "total_score": sum(item["score"] for item in selected), "role_counts": dict(Counter(item["assigned_role"] for item in selected))}


def solve_assignment(candidates, slots, budget_eur=None, objective="score", time_limit=10, mip_gap=1e-6):
    started = time.perf_counter()
    variables = [(candidate, role) for candidate in sorted(candidates, key=lambda item: item["profile_id"])
                 for role in slots if role in candidate["scores"] and role in candidate["position_families"]]
    if not variables or any(not any(role == required for _, role in variables) for required in slots):
        return {"status": "infeasible", "solver_status": 2, "message": "Gerekli mevkiler için yeterli uygun oyuncu yok.", "selected": [], "seconds": time.perf_counter() - started, "mip_gap": None}
    groups = defaultdict(list)
    for column, (candidate, _) in enumerate(variables):
        groups[("local", candidate["player_id"])].append(column)
        groups[("source", candidate["transfermarkt_id"])].append(column)
    rr, cc, vv, lower, upper = [], [], [], [], []

    def constraint(columns, values, low, high):
        row = len(lower)
        rr.extend([row] * len(columns)); cc.extend(columns); vv.extend(values)
        lower.append(low); upper.append(high)

    for role, needed in slots.items():
        columns = [index for index, (_, assigned) in enumerate(variables) if assigned == role]
        constraint(columns, [1] * len(columns), needed, needed)
    if budget_eur is not None:
        constraint(list(range(len(variables))), [candidate["cost_eur"] / 1_000_000 for candidate, _ in variables], -np.inf, budget_eur / 1_000_000)
    for columns in groups.values():
        constraint(columns, [1] * len(columns), -np.inf, 1)
    matrix = coo_matrix((vv, (rr, cc)), shape=(len(lower), len(variables))).tocsc()
    coefficients = [-candidate["scores"][role] if objective == "score" else candidate["cost_eur"] / 1_000_000 for candidate, role in variables]
    result = milp(c=np.asarray(coefficients), integrality=np.ones(len(variables)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, np.asarray(lower), np.asarray(upper)),
                  options={"time_limit": time_limit, "mip_rel_gap": mip_gap, "presolve": True})
    labels = {0: "optimal", 1: "limit_no_solution", 2: "infeasible", 3: "unbounded", 4: "solver_error"}
    response = {"status": labels.get(int(result.status), "solver_error"), "solver_status": int(result.status),
                "selected": [], "seconds": time.perf_counter() - started,
                "mip_gap": float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None}
    if result.x is not None and int(result.status) in (0, 1):
        if not np.all(np.isfinite(result.x)) or not np.allclose(result.x, np.rint(result.x), atol=1e-6, rtol=0):
            return {**response, "status": "invalid_solution", "message": "Çözücü sonucu tamsayı kontrolünü geçemedi."}
        selected = [{**candidate, "assigned_role": role, "score": candidate["scores"][role]} for (candidate, role), value in zip(variables, result.x, strict=True) if value > .5]
        try:
            checked = verify_selection(selected, slots, budget_eur)
        except ValueError as error:
            return {**response, "status": "invalid_solution", "message": str(error)}
        response.update(checked)
        response["selected"] = selected
        if int(result.status) == 1:
            response["status"] = "limit_feasible"
    response["message"] = {"optimal": "Çözücü toleransı içinde optimal çözüm.", "limit_feasible": "Süre sınırında geçerli kadro bulundu; optimum kanıtlanmadı.",
                           "limit_no_solution": "Süre sınırında geçerli çözüm bulunamadı; çözümsüzlük kanıtlanmadı.", "infeasible": "Bu bütçe ve filtrelerle kısıtları sağlayan kadro yok."}.get(response["status"], "Çözücü işlemi tamamlayamadı.")
    return response


def greedy_assignment(candidates, slots, budget_eur, role_order):
    selected, spent, local_ids, source_ids = [], 0, set(), set()
    for role in role_order:
        eligible = [candidate for candidate in candidates if role in candidate["scores"] and role in candidate["position_families"]]
        eligible.sort(key=lambda item: (-item["scores"][role] / item["cost_eur"], -item["scores"][role], item["cost_eur"], item["profile_id"]))
        for _ in range(slots.get(role, 0)):
            chosen = next((item for item in eligible if item["player_id"] not in local_ids and item["transfermarkt_id"] not in source_ids and spent + item["cost_eur"] <= budget_eur), None)
            if chosen is None:
                return {"status": "incomplete", "selected": [], "selected_count_before_failure": len(selected), "message": "Açgözlü referans tam kadro oluşturamadı; bu, problemin çözümsüz olduğunu göstermez."}
            selected.append({**chosen, "assigned_role": role, "score": chosen["scores"][role]})
            spent += chosen["cost_eur"]; local_ids.add(chosen["player_id"]); source_ids.add(chosen["transfermarkt_id"])
    checked = verify_selection(selected, slots, budget_eur)
    return {"status": "feasible", "selected": selected, **checked}


def solve_scenario(pool, parameters, minimum_result=None):
    params = validate_parameters(parameters, pool)
    candidates = filter_candidates(pool, params)
    config = pool["config"]
    slots = config["formations"][params["formation"]]
    solver = config["solver"]
    minimum = minimum_result if minimum_result is not None else solve_assignment(candidates, slots, objective="cost", time_limit=solver["time_limit_seconds"], mip_gap=solver["mip_rel_gap"])
    optimized = solve_assignment(candidates, slots, params["budget_eur"], time_limit=solver["time_limit_seconds"], mip_gap=solver["mip_rel_gap"])
    greedy = greedy_assignment(candidates, slots, params["budget_eur"], config["greedy_role_order"])
    scenario_id = "scenario-" + hashlib.sha256(json.dumps({"pool": pool["pool_version"], "params": params}, sort_keys=True).encode()).hexdigest()[:16]
    return {"scenario_id": scenario_id, "pool_version": pool["pool_version"], "parameters": params, "decision_date": config["decision_date"],
            "season": config["season"], "cost_type": config["cost_type"], "score_type": config["score_type"], "slots": slots,
            "candidate_profiles": len(candidates), "candidate_players": len({item["transfermarkt_id"] for item in candidates}),
            "minimum_cost": {key: value for key, value in minimum.items() if key != "selected"},
            "optimized": optimized, "greedy": {key: value for key, value in greedy.items() if key != "selected"},
            "score_gain_over_greedy": optimized.get("total_score", 0) - greedy["total_score"] if optimized["selected"] and greedy["status"] == "feasible" else None}
