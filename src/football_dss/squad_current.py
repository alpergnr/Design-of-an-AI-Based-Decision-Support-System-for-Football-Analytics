"""Current-season (2026/27) robust squad scenarios for the local API."""
import hashlib
import json
import math

from .squad_robust import FORMATIONS, SLOT_TR, jaccard, solve

ALLOWED_MINUTES = (900, 1800, 2700)
ALLOWED_GAMMAS = (0, 1, 2, 3, 5, 11)


def validate(payload, pool):
    allowed = {"mode", "budget_eur", "formation", "league", "minimum_minutes", "gamma", "pool_version"}
    if not isinstance(payload, dict) or set(payload) - allowed:
        raise ValueError("Desteklenmeyen istek alanı.")
    budget = payload.get("budget_eur", 100_000_000)
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not math.isfinite(budget) or not 0 <= budget <= 3_000_000_000 or int(budget) != budget:
        raise ValueError("Bütçe 0–3 milyar EUR arasında tam sayı olmalı.")
    formation = payload.get("formation", "4-3-3")
    if formation not in FORMATIONS:
        raise ValueError("Desteklenmeyen diziliş.")
    league = payload.get("league", "")
    if not isinstance(league, str) or league not in ["", *pool["coverage"]["by_league"]]:
        raise ValueError("Desteklenmeyen lig.")
    minutes = payload.get("minimum_minutes", 900)
    if isinstance(minutes, bool) or minutes not in ALLOWED_MINUTES:
        raise ValueError("Dakika eşiği 900, 1.800 veya 2.700 olmalı.")
    gamma = payload.get("gamma", 2)
    if isinstance(gamma, bool) or gamma not in ALLOWED_GAMMAS:
        raise ValueError("Γ değeri 0, 1, 2, 3, 5 veya 11 olmalı.")
    if payload.get("pool_version", pool["pool_version"]) != pool["pool_version"]:
        raise ValueError("Oyuncu havuzu güncellendi. Sayfayı yenileyin.")
    return {"budget_eur": int(budget), "formation": formation, "league": league, "minimum_minutes": int(minutes), "gamma": int(gamma)}


def filtered(pool, params):
    return [c for c in pool["candidates"] if c["stats_minutes"] >= params["minimum_minutes"] and (not params["league"] or c["league"] == params["league"])]


def public(result):
    keep = ("status", "message", "gamma", "budget_eur", "seconds", "mip_gap", "nominal_cost_eur", "worst_case_cost_eur", "upper_cost_eur", "total_score", "binary_variables")
    out = {k: result.get(k) for k in keep}
    out["selected"] = [{**item, "slot_tr": SLOT_TR[item["slot"]]} for item in result.get("selected", [])]
    return out


def scenario(pool, payload):
    params = validate(payload, pool)
    candidates = filtered(pool, params)
    slots = FORMATIONS[params["formation"]]
    robust = solve(candidates, slots, params["budget_eur"], gamma=params["gamma"])
    nominal = solve(candidates, slots, params["budget_eur"], gamma=0) if params["gamma"] else robust
    response = {"scenario_id": "current-" + hashlib.sha256(json.dumps({"pool": pool["pool_version"], **params}, sort_keys=True).encode()).hexdigest()[:16],
                "pool_version": pool["pool_version"], "parameters": params, "slots": slots, "slot_names": {k: SLOT_TR[k] for k in slots},
                "candidate_players": len(candidates), "decision_date": pool["config"]["decision_date"], "season": pool["config"]["season"],
                "cost_type": pool["config"]["cost_type"], "score_type": pool["config"]["score_type"],
                "robust": public(robust), "nominal": public(nominal)}
    if robust.get("selected") and nominal.get("selected"):
        response["comparison"] = {"score_loss": nominal["total_score"] - robust["total_score"],
                                  "score_loss_pct": 100 * (nominal["total_score"] - robust["total_score"]) / nominal["total_score"],
                                  "nominal_worst_case_at_gamma_eur": None, "jaccard": jaccard(nominal["selected"], robust["selected"])}
        from .squad_robust import worst_case_cost
        response["comparison"]["nominal_worst_case_at_gamma_eur"] = int(round(worst_case_cost(nominal["selected"], params["gamma"])))
    return response
