"""Squad chemistry: pairwise bonds between selected players and the multi-objective squad model.

bond(i, j) in [0, 1]:   1.0 if the players share a current (2026/27) club, else 0.6 if they shared a 2025/26 club,
                        plus 0.3 for the same nationality; capped at 1.
link(r_i, r_j):         1.0 for neighbouring sub-roles on the pitch (e.g. FB-W, CB-CB, DM-CM), else 0.4.
Chemistry index:        K = 100 * sum_{i<j selected} link * bond / D_f, where D_f is the sum of link weights over all
                        slot pairs of the formation (so K = 100 if every pair is fully bonded).
Objective:              max (1 - lam) * (1/n) sum q_is x_is + lam * K, linearised with z_ij <= y_i, z_ij <= y_j.
"""
from itertools import combinations

from .squad_robust import FORMATIONS, SLOT_ROLES

LINKS = {frozenset(pair) for pair in (
    ("GK", "CB"), ("CB", "CB"), ("CB", "FB"), ("CB", "DM"), ("FB", "W"), ("FB", "DM"), ("FB", "CM"), ("DM", "DM"),
    ("DM", "CM"), ("DM", "AM"), ("CM", "CM"), ("CM", "AM"), ("CM", "W"), ("AM", "W"), ("AM", "ST"), ("W", "ST"), ("ST", "ST"))}
NON_LINK_WEIGHT = 0.4
SAME_CLUB, SHARED_PAST_CLUB, SAME_NATION = 1.0, 0.6, 0.3
PRUNE_PER_ROLE = 30


def link_weight(role_a, role_b):
    return 1.0 if frozenset((role_a, role_b)) in LINKS else NON_LINK_WEIGHT


def bond(a, b):
    value = 0.0
    if set(a.get("clubs") or []) & set(b.get("clubs") or []):
        value = SAME_CLUB
    elif set(a.get("previous_clubs") or []) & set(b.get("previous_clubs") or []):
        value = SHARED_PAST_CLUB
    if a.get("nation") and a.get("nation") == b.get("nation"):
        value += SAME_NATION
    return min(1.0, value)


def formation_denominator(slots):
    roles = []
    for slot, count in slots.items():
        roles += [SLOT_ROLES[slot][0]] * count
    return sum(link_weight(a, b) for a, b in combinations(roles, 2))


def pair_terms(candidates):
    """Positive-bond pairs as (profile_id_a, profile_id_b, link * bond). Nationality-only bonds between non-neighbouring
    roles are left out of the optimisation (they are small and numerous); the reported index still counts them."""
    terms = []
    for a, b in combinations(candidates, 2):
        if a["player_id"] == b["player_id"]:
            continue
        value = bond(a, b)
        link = link_weight(a["subrole"], b["subrole"])
        if value <= 0 or (value <= SAME_NATION and link < 1.0):
            continue
        terms.append((a["profile_id"], b["profile_id"], link * value))
    return terms


def chemistry_index(selected, slots):
    """Chemistry index (0-100) of a chosen eleven and its bonded pairs, strongest first."""
    pairs = []
    total = 0.0
    for a, b in combinations(selected, 2):
        value = bond(a, b)
        if value <= 0:
            continue
        weight = link_weight(a["subrole"], b["subrole"])
        total += weight * value
        reasons = []
        if set(a.get("clubs") or []) & set(b.get("clubs") or []):
            reasons.append("aynı kulüp")
        elif set(a.get("previous_clubs") or []) & set(b.get("previous_clubs") or []):
            reasons.append("2025/26'da aynı kulüp")
        if a.get("nation") and a.get("nation") == b.get("nation"):
            reasons.append(f"aynı milliyet ({a['nation']})")
        pairs.append({"a": a["player_name"], "b": b["player_name"], "bond": round(value, 2), "link": weight,
                      "reasons": reasons, "neighbours": weight == 1.0})
    pairs.sort(key=lambda p: (-p["bond"] * p["link"], p["a"]))
    return round(100 * total / formation_denominator(slots), 2), pairs


def prune(candidates, slots, per_role=PRUNE_PER_ROLE, cheapest=10):
    """Keep, for every sub-role a slot can use, the best-scoring and the cheapest candidates, so the pair model stays
    small while low budgets remain feasible."""
    needed = {role for slot in slots for role in SLOT_ROLES[slot]}
    keep = {}
    for role in needed:
        group = [c for c in candidates if c["subrole"] == role]
        for c in sorted(group, key=lambda c: (-c["score"], c["profile_id"]))[:per_role]:
            keep[c["profile_id"]] = c
        for c in sorted(group, key=lambda c: (c["cost_eur"] + c["deviation_eur"], c["profile_id"]))[:cheapest]:
            keep[c["profile_id"]] = c
    return list(keep.values())
