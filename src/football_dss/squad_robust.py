"""Sub-role squad selection with a Bertsimas-Sim robust budget constraint.

Notation (per candidate profile i and slot type s):
  x_is in {0,1}   candidate i fills one place of slot type s
  q_is            preference score of i in slot s (human-weighted reference score)
  c_i             nominal cost (EUR, scaled to million EUR inside the solver)
  d_i >= 0        cost deviation, e.g. conformal upper bound minus nominal cost
  Gamma           number of selected players whose cost may deviate to c_i + d_i

  max   sum_is q_is x_is
  s.t.  sum_i x_is = n_s                                  for every slot type s
        sum_s x_is <= 1, and <= 1 per local / source identity
        sum_i c_i y_i + Gamma z + sum_i p_i <= B          y_i = sum_s x_is
        p_i + z >= d_i y_i,   p_i >= 0, z >= 0

For integer Gamma this is the exact linear reformulation of
  max_{|S| <= Gamma} sum_i c_i y_i + sum_{i in S} d_i y_i <= B   (Bertsimas & Sim, 2004).
Gamma = 0 is the nominal model; Gamma >= squad size is the box (all-upper) model.
"""
from collections import Counter, defaultdict
import math
import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

# Slot types and which sub-roles may fill them. Side-specific slots accept players whose
# side is known to match or unknown (classifier estimates do not carry a side).
SLOT_ROLES = {
    "GK": ("GK",), "CB": ("CB",), "LB": ("FB",), "RB": ("FB",), "LWB": ("FB", "W"), "RWB": ("FB", "W"),
    "DM": ("DM", "CM"), "CM": ("CM", "DM", "AM"), "AM": ("AM", "CM"), "LW": ("W",), "RW": ("W",),
    "LM": ("W", "CM"), "RM": ("W", "CM"), "ST": ("ST",),
}
SLOT_SIDE = {"LB": "L", "LWB": "L", "LW": "L", "LM": "L", "RB": "R", "RWB": "R", "RW": "R", "RM": "R"}
SLOT_TR = {"GK": "Kaleci", "CB": "Stoper", "LB": "Sol bek", "RB": "Sağ bek", "LWB": "Sol kanat bek", "RWB": "Sağ kanat bek",
           "DM": "Ön libero", "CM": "Merkez orta saha", "AM": "On numara", "LW": "Sol kanat", "RW": "Sağ kanat",
           "LM": "Sol orta saha", "RM": "Sağ orta saha", "ST": "Santrfor"}
FORMATIONS = {
    "4-3-3": {"GK": 1, "CB": 2, "LB": 1, "RB": 1, "DM": 1, "CM": 2, "LW": 1, "RW": 1, "ST": 1},
    "4-2-3-1": {"GK": 1, "CB": 2, "LB": 1, "RB": 1, "DM": 2, "AM": 1, "LW": 1, "RW": 1, "ST": 1},
    "4-4-2": {"GK": 1, "CB": 2, "LB": 1, "RB": 1, "CM": 2, "LM": 1, "RM": 1, "ST": 2},
    "3-5-2": {"GK": 1, "CB": 3, "LWB": 1, "RWB": 1, "DM": 1, "CM": 2, "ST": 2},
}
# A player out of his own sub-role keeps only part of his score in a neighbouring slot.
OFF_ROLE_FACTOR = 0.85


def slot_score(candidate, slot):
    role = candidate["subrole"]
    if role not in SLOT_ROLES[slot]:
        return None
    side = SLOT_SIDE.get(slot)
    if side and candidate.get("side") not in (None, side):
        return None
    native = SLOT_ROLES[slot][0] == role or (slot in ("LM", "RM") and role == "W")
    return candidate["score"] * (1.0 if native else OFF_ROLE_FACTOR)


def worst_case_cost(selected, gamma):
    nominal = sum(item["cost_eur"] for item in selected)
    deviations = sorted((item["deviation_eur"] for item in selected), reverse=True)
    whole = int(math.floor(gamma))
    extra = sum(deviations[:whole])
    if gamma > whole and whole < len(deviations):
        extra += (gamma - whole) * deviations[whole]
    return nominal + extra


def verify(selected, slots, budget_eur, gamma):
    if Counter(item["slot"] for item in selected) != Counter(slots):
        raise ValueError("Çözüm slot sayılarını sağlamıyor.")
    for key in ("player_id", "transfermarkt_id"):
        values = [item[key] for item in selected if item.get(key) is not None]
        if len(set(values)) != len(values):
            raise ValueError("Aynı oyuncu birden fazla kez seçildi.")
    for item in selected:
        expected = slot_score(item, item["slot"])
        if expected is None or not math.isclose(expected, item["slot_score"], abs_tol=1e-7):
            raise ValueError("Slot uygunluğu veya puanı tutarsız.")
    worst = worst_case_cost(selected, gamma)
    if budget_eur is not None and worst > budget_eur * (1 + 1e-9) + 1:
        raise ValueError("Çözüm robust bütçeyi aşıyor.")
    return {"nominal_cost_eur": int(sum(item["cost_eur"] for item in selected)), "worst_case_cost_eur": int(round(worst)),
            "upper_cost_eur": int(sum(item["cost_eur"] + item["deviation_eur"] for item in selected)),
            "total_score": float(sum(item["slot_score"] for item in selected))}


def solve(candidates, slots, budget_eur, gamma=0.0, time_limit=20, mip_gap=1e-6, pairs=None, score_weight=1.0, pair_weight=0.0, fixed=None):
    """pairs: optional [(profile_id_a, profile_id_b, coefficient)]; adds pair variables w_ab <= y_a, w_ab <= y_b with
    objective pair_weight * coefficient (chemistry). score_weight scales the slot scores. fixed: optional
    [(profile_id, slot)] the user has placed; their assignment variables are fixed to 1. Defaults keep the original model."""
    started = time.perf_counter()
    candidates = sorted(candidates, key=lambda item: item["profile_id"])
    columns = [(i, slot, score) for i, candidate in enumerate(candidates) for slot in slots
               if (score := slot_score(candidate, slot)) is not None]
    if any(not any(slot == column[1] for column in columns) for slot in slots):
        return {"status": "infeasible", "message": "Bazı slotlar için uygun oyuncu yok.", "selected": [], "seconds": time.perf_counter() - started}
    fixed_columns = []
    for profile_id, fixed_slot in (fixed or []):
        match = [k for k, (i, slot, _) in enumerate(columns) if candidates[i]["profile_id"] == profile_id and slot == fixed_slot]
        if not match:
            name = next((c["player_name"] for c in candidates if c["profile_id"] == profile_id), profile_id)
            return {"status": "infeasible", "message": f"{name} {SLOT_TR.get(fixed_slot, fixed_slot)} slotuna yerleştirilemez.", "selected": [],
                    "seconds": time.perf_counter() - started}
        fixed_columns.append(match[0])
    used = sorted({i for i, _, _ in columns})
    p_index = {i: len(columns) + k for k, i in enumerate(used)}
    z_index = len(columns) + len(used)
    position = {candidate["profile_id"]: i for i, candidate in enumerate(candidates)}
    pair_list = [(position[a], position[b], coef) for a, b, coef in (pairs or []) if a in position and b in position and pair_weight > 0]
    w_index = z_index + 1
    n_vars = w_index + len(pair_list)
    rows, cols, vals, lower, upper = [], [], [], [], []

    def add(entries, low, high):
        r = len(lower)
        for c, v in entries:
            rows.append(r); cols.append(c); vals.append(v)
        lower.append(low); upper.append(high)

    for slot, needed in slots.items():
        add([(k, 1.0) for k, (_, s, _) in enumerate(columns) if s == slot], needed, needed)
    groups = defaultdict(list)
    for k, (i, _, _) in enumerate(columns):
        groups[("profile", i)].append(k)
        groups[("local", candidates[i]["player_id"])].append(k)
        if candidates[i].get("transfermarkt_id") is not None:
            groups[("source", candidates[i]["transfermarkt_id"])].append(k)
    for members in groups.values():
        if len(members) > 1:
            add([(k, 1.0) for k in members], -np.inf, 1)
    scale = 1_000_000
    budget = [(k, candidates[i]["cost_eur"] / scale) for k, (i, _, _) in enumerate(columns)]
    budget += [(p_index[i], 1.0) for i in used] + [(z_index, float(gamma))]
    add(budget, -np.inf, budget_eur / scale)
    if gamma > 0:
        by_candidate = defaultdict(list)
        for k, (i, _, _) in enumerate(columns):
            by_candidate[i].append(k)
        for i, members in by_candidate.items():
            d = candidates[i]["deviation_eur"] / scale
            add([(p_index[i], 1.0), (z_index, 1.0)] + [(k, -d) for k in members], 0, np.inf)
    if pair_list:
        members_of = defaultdict(list)
        for k, (i, _, _) in enumerate(columns):
            members_of[i].append(k)
        pairs_of = defaultdict(list)
        for n, (i, j, _) in enumerate(pair_list):
            for side in (i, j):   # w_ij <= y_side = sum_s x_side,s
                add([(w_index + n, 1.0)] + [(k, -1.0) for k in members_of[side]], -np.inf, 0)
                pairs_of[side].append(n)
        partners = sum(slots.values()) - 1
        for side, ns in pairs_of.items():   # aggregated cut: sum_j w_ij <= (n - 1) * y_i (tightens the LP relaxation)
            if len(ns) > partners:
                add([(w_index + n, 1.0) for n in ns] + [(k, -float(partners)) for k in members_of[side]], -np.inf, 0)
    objective = np.zeros(n_vars)
    for k, (_, _, score) in enumerate(columns):
        objective[k] = -score_weight * score
    for n, (_, _, coef) in enumerate(pair_list):
        objective[w_index + n] = -pair_weight * coef
    integrality = np.zeros(n_vars)
    integrality[:len(columns)] = 1
    lb = np.zeros(n_vars); ub = np.ones(n_vars); ub[len(columns):w_index] = np.inf
    if gamma <= 0:
        ub[len(columns):w_index] = 0
    for k in fixed_columns:
        lb[k] = 1
    matrix = coo_matrix((vals, (rows, cols)), shape=(len(lower), n_vars)).tocsc()
    result = milp(c=objective, integrality=integrality, bounds=Bounds(lb, ub),
                  constraints=LinearConstraint(matrix, np.array(lower), np.array(upper)),
                  options={"time_limit": time_limit, "mip_rel_gap": mip_gap, "presolve": True})
    status = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded", 4: "solver_error"}.get(int(result.status), "solver_error")
    response = {"status": status, "gamma": gamma, "budget_eur": budget_eur, "seconds": time.perf_counter() - started,
                "variables": int(n_vars), "binary_variables": len(columns), "pair_variables": len(pair_list), "selected": [],
                "mip_gap": float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None}
    if result.x is None or int(result.status) not in (0, 1):
        response["message"] = "Bu bütçe ve Γ ile kısıtları sağlayan kadro yok." if status == "infeasible" else "Çözücü sonuç üretemedi."
        return response
    x = result.x[:len(columns)]
    if not np.allclose(x, np.rint(x), atol=1e-6):
        return {**response, "status": "invalid_solution", "message": "Tamsayı kontrolü geçmedi."}
    locked = {(candidates[columns[k][0]]["profile_id"], columns[k][1]) for k in fixed_columns}
    selected = [{**candidates[i], "slot": slot, "slot_score": score, "locked": (candidates[i]["profile_id"], slot) in locked}
                for (i, slot, score), value in zip(columns, x) if value > 0.5]
    response.update(verify(selected, slots, budget_eur, gamma))
    response["selected"] = selected
    if status == "limit":
        response["status"] = "limit_feasible"
    response["message"] = {"optimal": "Çözücü toleransı içinde optimal.", "limit_feasible": "Süre sınırında geçerli kadro; optimum kanıtlanmadı."}[response["status"]]
    return response


def jaccard(first, second):
    a = {item["player_id"] for item in first}
    b = {item["player_id"] for item in second}
    return len(a & b) / len(a | b) if a | b else 1.0
