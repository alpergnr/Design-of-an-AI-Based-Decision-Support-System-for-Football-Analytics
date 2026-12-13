"""Squad scenarios for the local API: the current season (robust) and every past season (nominal).

Options on top of the robust model: a playing style (which competency-based score is maximised), a chemistry
weight lambda (multi-objective: (1 - lambda) * mean preference score + lambda * chemistry index) and locked players
that the user has placed in chosen slots (the model fills the remaining slots around them).
"""
import hashlib
import json
import math

from .squad_chemistry import chemistry_index, formation_denominator, pair_terms, prune
from .squad_robust import FORMATIONS, SLOT_TR, jaccard, slot_score, solve, worst_case_cost

ALLOWED_MINUTES = (900, 1800, 2700)
ALLOWED_GAMMAS = (0, 1, 2, 3, 5, 11)
ALLOWED_CHEMISTRY = (0, 0.1, 0.2, 0.3)


def validate(payload, pool):
    allowed = {"mode", "budget_eur", "formation", "league", "minimum_minutes", "gamma", "pool_version", "style", "chemistry", "locked", "season"}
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
    robust = pool["config"].get("robust", True)
    gamma = payload.get("gamma", 2 if robust else 0)
    if isinstance(gamma, bool) or gamma not in ALLOWED_GAMMAS:
        raise ValueError("Γ değeri 0, 1, 2, 3, 5 veya 11 olmalı.")
    if not robust and gamma != 0:
        raise ValueError("Geçmiş sezonlarda öngörü aralığı yoktur; Γ yalnız 0 olabilir.")
    styles = pool["config"].get("styles", {"dengeli": "Dengeli"})
    style = payload.get("style", "dengeli")
    if style not in styles:
        raise ValueError(f"Oyun planı şunlardan biri olmalı: {', '.join(styles)}.")
    chemistry = payload.get("chemistry", 0)
    if isinstance(chemistry, bool) or not isinstance(chemistry, (int, float)) or not any(math.isclose(chemistry, c) for c in ALLOWED_CHEMISTRY):
        raise ValueError("Kimya ağırlığı 0, 0,1, 0,2 veya 0,3 olmalı.")
    if payload.get("pool_version", pool["pool_version"]) != pool["pool_version"]:
        raise ValueError("Oyuncu havuzu güncellendi. Sayfayı yenileyin.")
    season = payload.get("season", pool["config"]["season"])
    if season != pool["config"]["season"]:
        raise ValueError("Sezon ile oyuncu havuzu uyuşmuyor.")
    locked = payload.get("locked", [])
    slots = FORMATIONS[formation]
    if not isinstance(locked, list) or len(locked) > sum(slots.values()):
        raise ValueError("Sabitlenen oyuncu listesi geçersiz.")
    by_id = {c["profile_id"]: c for c in pool["candidates"]}
    clean, used_slots, players = [], {}, set()
    for item in locked:
        if not isinstance(item, dict) or set(item) - {"profile_id", "slot"}:
            raise ValueError("Sabitlenen oyuncu biçimi geçersiz.")
        pid, slot = item.get("profile_id"), item.get("slot")
        if pid not in by_id:
            raise ValueError("Sabitlenen oyuncu bu sezonun havuzunda yok.")
        if slot not in slots:
            raise ValueError(f"{slot} slotu {formation} dizilişinde yok.")
        used_slots[slot] = used_slots.get(slot, 0) + 1
        if used_slots[slot] > slots[slot]:
            raise ValueError(f"{SLOT_TR[slot]} slotuna en fazla {slots[slot]} oyuncu sabitlenebilir.")
        if by_id[pid]["player_id"] in players:
            raise ValueError("Aynı oyuncu iki kez sabitlenemez.")
        if slot_score(by_id[pid], slot) is None:
            raise ValueError(f"{by_id[pid]['player_name']} {SLOT_TR[slot]} slotuna uygun değil.")
        players.add(by_id[pid]["player_id"])
        clean.append({"profile_id": pid, "slot": slot})
    return {"budget_eur": int(budget), "formation": formation, "league": league, "minimum_minutes": int(minutes),
            "gamma": int(gamma), "style": style, "chemistry": float(chemistry), "season": season, "locked": clean}


def filtered(pool, params):
    """Candidates passing the filters (locked players always stay in), scored with the chosen playing style."""
    style = params.get("style", "dengeli")
    locked = {item["profile_id"] for item in params.get("locked", [])}
    out = []
    for c in pool["candidates"]:
        keep = c["profile_id"] in locked or (c["stats_minutes"] >= params["minimum_minutes"] and (not params["league"] or c["league"] == params["league"]))
        if not keep:
            continue
        score = (c.get("style_scores") or {}).get(style, c["score"])
        out.append({**c, "base_score": c["score"], "score": score})
    return out


def run(candidates, slots, budget_eur, gamma, chemistry, time_limit=25, locked=()):
    """Solve the squad model; with chemistry > 0 the pool is pruned (locked players kept) and bonded pairs enter the
    objective. If the chemistry model stops at the time limit with a worse objective than the score-only squad, the
    latter is kept."""
    fixed = [(item["profile_id"], item["slot"]) for item in locked]
    baseline = solve(candidates, slots, budget_eur, gamma=gamma, fixed=fixed)
    if chemistry <= 0 or not baseline.get("selected"):
        return baseline
    keep = {pid for pid, _ in fixed}
    pool = prune(candidates, slots)
    pool += [c for c in candidates if c["profile_id"] in keep and c["profile_id"] not in {p["profile_id"] for p in pool}]
    n_players = sum(slots.values())
    result = solve(pool, slots, budget_eur, gamma=gamma, pairs=pair_terms(pool), time_limit=time_limit, fixed=fixed,
                   score_weight=(1 - chemistry) / n_players, pair_weight=chemistry * 100 / formation_denominator(slots))
    if objective_value(result, slots, chemistry) < objective_value(baseline, slots, chemistry):
        return {**baseline, "message": baseline["message"] + " Kimya modeli süre sınırında daha iyi bir kadro bulamadı; puan odaklı kadro gösteriliyor."}
    return result


def objective_value(result, slots, chemistry):
    """(1 - lambda) * mean slot score + lambda * chemistry index of a solved squad."""
    if not result.get("selected"):
        return float("-inf")
    index, _ = chemistry_index(result["selected"], slots)
    return (1 - chemistry) * result["total_score"] / len(result["selected"]) + chemistry * index


def public(result, slots):
    keep = ("status", "message", "gamma", "budget_eur", "seconds", "mip_gap", "nominal_cost_eur", "worst_case_cost_eur",
            "upper_cost_eur", "total_score", "binary_variables", "pair_variables")
    out = {k: result.get(k) for k in keep}
    out["selected"] = [{**item, "slot_tr": SLOT_TR[item["slot"]]} for item in result.get("selected", [])]
    if out["selected"]:
        out["chemistry_index"], out["chemistry_pairs"] = chemistry_index(out["selected"], slots)
        out["mean_score"] = round(out["total_score"] / len(out["selected"]), 2)
    return out


def scenario(pool, payload):
    params = validate(payload, pool)
    candidates = filtered(pool, params)
    slots = FORMATIONS[params["formation"]]
    robust = run(candidates, slots, params["budget_eur"], params["gamma"], params["chemistry"], locked=params["locked"])
    if not robust.get("selected") and params["locked"]:
        chosen = [c for c in candidates if c["profile_id"] in {item["profile_id"] for item in params["locked"]}]
        worst = worst_case_cost(chosen, params["gamma"])
        free = sum(slots.values()) - len(chosen)
        robust = {**robust, "message": f"Sabitlenen {len(chosen)} oyuncunun maliyeti {'Γ=' + str(params['gamma']) + ' en kötü durumda ' if params['gamma'] else ''}"
                  f"{worst / 1e6:.1f} mn EUR; bütçe {params['budget_eur'] / 1e6:.1f} mn EUR. Kalan {free} slot için yeterli bütçe yok — bütçeyi artırın, "
                  f"Γ'yı düşürün veya bir sabitlemeyi kaldırın.".replace(".", ",", 2) if worst > params["budget_eur"] * 0.5 else robust.get("message")}
    nominal = run(candidates, slots, params["budget_eur"], 0, params["chemistry"], locked=params["locked"]) if params["gamma"] else robust
    response = {"scenario_id": "current-" + hashlib.sha256(json.dumps({"pool": pool["pool_version"], **params}, sort_keys=True).encode()).hexdigest()[:16],
                "pool_version": pool["pool_version"], "parameters": params, "slots": slots, "slot_names": {k: SLOT_TR[k] for k in slots},
                "candidate_players": len(candidates), "decision_date": pool["config"]["decision_date"], "season": pool["config"]["season"],
                "robust_available": pool["config"].get("robust", True),
                "cost_type": pool["config"]["cost_type"], "score_type": pool["config"]["score_type"],
                "style_label": pool["config"].get("styles", {}).get(params["style"], params["style"]),
                "robust": public(robust, slots), "nominal": public(nominal, slots)}
    if robust.get("selected") and nominal.get("selected"):
        response["comparison"] = {"score_loss": nominal["total_score"] - robust["total_score"],
                                  "score_loss_pct": 100 * (nominal["total_score"] - robust["total_score"]) / nominal["total_score"],
                                  "nominal_worst_case_at_gamma_eur": int(round(worst_case_cost(nominal["selected"], params["gamma"]))),
                                  "jaccard": jaccard(nominal["selected"], robust["selected"])}
    return response
