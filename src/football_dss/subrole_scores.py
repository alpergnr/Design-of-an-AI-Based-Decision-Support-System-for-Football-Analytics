"""Human-weighted sub-role reference scores on fields present in every season source.

Only goals, assists, non-penalty goals, shots, tackles won, interceptions, goalkeeper
fields and minutes exist in the 2025/26 and 2026/27 sources, so the same reduced set is
used for historical backtests and the current pool. Scores are mid-rank percentiles inside
the same season and sub-role reference group; they are not learned quality or forecasts.
"""
from collections import defaultdict
import bisect

SUBROLE_WEIGHTS = {
    "GK": [("clean_sheets", "appearances", 0.35, 1), ("goals_against", "minutes", 0.30, -1), ("saves", "minutes", 0.15, 1), ("minutes", None, 0.20, 1)],
    "CB": [("interceptions", "minutes", 0.35, 1), ("tackles_won", "minutes", 0.30, 1), ("goals", "minutes", 0.15, 1), ("minutes", None, 0.20, 1)],
    "FB": [("tackles_won", "minutes", 0.25, 1), ("interceptions", "minutes", 0.20, 1), ("assists", "minutes", 0.35, 1), ("minutes", None, 0.20, 1)],
    "DM": [("tackles_won", "minutes", 0.35, 1), ("interceptions", "minutes", 0.35, 1), ("assists", "minutes", 0.10, 1), ("minutes", None, 0.20, 1)],
    "CM": [("assists", "minutes", 0.25, 1), ("non_penalty_goals", "minutes", 0.20, 1), ("tackles_won", "minutes", 0.20, 1), ("interceptions", "minutes", 0.15, 1), ("minutes", None, 0.20, 1)],
    "AM": [("assists", "minutes", 0.35, 1), ("non_penalty_goals", "minutes", 0.25, 1), ("shots", "minutes", 0.20, 1), ("minutes", None, 0.20, 1)],
    "W": [("assists", "minutes", 0.30, 1), ("non_penalty_goals", "minutes", 0.30, 1), ("shots", "minutes", 0.20, 1), ("minutes", None, 0.20, 1)],
    "ST": [("non_penalty_goals", "minutes", 0.45, 1), ("shots", "minutes", 0.20, 1), ("assists", "minutes", 0.15, 1), ("minutes", None, 0.20, 1)],
}


def raw_value(profile, field, denominator):
    value = profile.get(field)
    if value is None:
        return None
    if denominator is None:
        return float(value)
    exposure = profile.get(denominator)
    if not exposure:
        return None
    return value / exposure * (90 if denominator == "minutes" else 1)


def mid_percentile(sorted_values, x):
    low = bisect.bisect_left(sorted_values, x)
    high = bisect.bisect_right(sorted_values, x)
    return (low + 0.5 * (high - low)) / len(sorted_values)


class SubroleScorer:
    def __init__(self, weights=None):
        self.weights = weights or SUBROLE_WEIGHTS

    def fit(self, profiles_with_roles):
        """profiles_with_roles: iterable of (profile, subrole) used as the reference group."""
        values = defaultdict(list)
        for profile, role in profiles_with_roles:
            for field, denominator, _, _ in self.weights[role]:
                value = raw_value(profile, field, denominator)
                if value is not None:
                    values[(role, field)].append(value)
        self.reference = {key: sorted(items) for key, items in values.items()}
        return self

    def score(self, profile, role, weights=None):
        weights = weights or self.weights[role]
        total = 0.0
        for field, denominator, weight, direction in weights:
            value = raw_value(profile, field, denominator)
            reference = self.reference.get((role, field))
            if value is None or not reference:
                return None
            p = mid_percentile(reference, value)
            total += weight * (p if direction > 0 else 1 - p)
        return 100 * total


def best_profile(profiles):
    """One completed-season profile per player: the league profile with most minutes."""
    best = {}
    for profile in profiles:
        key = profile["player_id"]
        if key not in best or (profile.get("minutes") or 0) > (best[key].get("minutes") or 0):
            best[key] = profile
    return best
