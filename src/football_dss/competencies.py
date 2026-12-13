"""Competency profiles and playing-style scores for the current-season squad pool.

Sources for the completed 2025/26 season (Hubert Sidorowicz / FBref on Kaggle):
  * full season (version 36, June 2026): basic fields plus crosses, shots on target, fouls drawn and on/off-pitch
    goal difference — these survived FBref's removal of Opta data on 20 January 2026;
  * first half (version 25, the last version before the removal): xG, xA, progressive actions, key passes,
    shot-creating actions, tackles, clearances, recoveries, aerials, pass completion, take-ons, ball losses.
Every metric keeps its source; competencies are mid-rank percentiles inside the same sub-role reference group.
"""
from collections import defaultdict
import bisect
import csv
import io
import zipfile

from .player_seasons import normalized_name, stable_id

FULL_ZIP = "data/raw/kaggle/football-players-stats-2025-2026/v36/dataset.zip"
HALF_ZIP = "data/raw/kaggle/football-players-stats-2025-2026/v25/dataset.zip"
LEAGUES = ("Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1")
HALF_MIN_MINUTES = 450

# raw CSV column -> internal field, summed over club stints of the same league season
FULL_FIELDS = {"Min": "minutes", "Gls": "goals", "Ast": "assists", "G-PK": "npg", "Sh": "shots", "SoT": "shots_on_target",
               "Crs": "crosses", "TklW": "tackles_won", "Int": "interceptions", "Fld": "fouls_drawn", "Off": "offsides",
               "onG": "on_goals_for", "onGA": "on_goals_against"}
HALF_FIELDS = {"Min": "minutes", "npxG": "npxg", "xAG": "xag", "PrgP": "prgp", "PrgC": "prgc", "PrgR": "prgr", "KP": "kp",
               "PPA": "ppa", "SCA": "sca", "Tkl": "tkl", "Clr": "clr", "Recov": "recov", "Won": "aerials_won",
               "Lost_stats_misc": "aerials_lost", "Cmp": "passes_completed", "Att": "passes_attempted", "Succ": "takeons_won",
               "Mis": "miscontrols", "Dis": "dispossessed", "Touches": "touches", "CPA": "carries_into_box"}

# Metric: (field, denominator, source, direction). denominator "minutes" -> per 90; tuple -> ratio of two fields.
METRICS = {
    "npg90": ("npg", "minutes", "full", 1), "sot90": ("shots_on_target", "minutes", "full", 1), "ast90": ("assists", "minutes", "full", 1),
    "crs90": ("crosses", "minutes", "full", 1), "tklw90": ("tackles_won", "minutes", "full", 1), "int90": ("interceptions", "minutes", "full", 1),
    "fld90": ("fouls_drawn", "minutes", "full", 1), "onoff90": ("on_goal_diff", "minutes", "full", 1),
    "npxg90": ("npxg", "minutes", "half", 1), "xag90": ("xag", "minutes", "half", 1), "kp90": ("kp", "minutes", "half", 1),
    "sca90": ("sca", "minutes", "half", 1), "ppa90": ("ppa", "minutes", "half", 1), "prgp90": ("prgp", "minutes", "half", 1),
    "prgc90": ("prgc", "minutes", "half", 1), "prgr90": ("prgr", "minutes", "half", 1), "tkl90": ("tkl", "minutes", "half", 1),
    "recov90": ("recov", "minutes", "half", 1), "clr90": ("clr", "minutes", "half", 1), "aerwon90": ("aerials_won", "minutes", "half", 1),
    "aerpct": ("aerials_won", ("aerials_won", "aerials_lost"), "half", 1), "cmppct": ("passes_completed", ("passes_attempted",), "half", 1),
    "loss_per_touch": ("ball_losses", ("touches",), "half", -1), "takeon90": ("takeons_won", "minutes", "half", 1),
    "cpa90": ("carries_into_box", "minutes", "half", 1),
}
COMPETENCIES = {
    "bitiricilik": ("Bitiricilik", ["npg90", "sot90", "npxg90"]),
    "sans_yaratma": ("Şans yaratma", ["ast90", "kp90", "xag90", "sca90", "ppa90"]),
    "ilerletme": ("İlerletme", ["prgp90", "prgc90", "prgr90"]),
    "pas_guvenligi": ("Pas güvenliği", ["cmppct", "loss_per_touch"]),
    "top_kazanma": ("Top kazanma / pres", ["tklw90", "int90", "recov90", "tkl90"]),
    "hava": ("Hava hakimiyeti", ["aerpct", "aerwon90", "clr90"]),
    "orta": ("Orta ve kanat oyunu", ["crs90", "cpa90"]),
    "dripling": ("Dripling", ["takeon90", "fld90"]),
    "takim_etkisi": ("Takım etkisi", ["onoff90"]),
}

# Playing styles: competency weights per sub-role (each row sums to 0.85; 0.15 goes to playing-time reliability).
# These are design choices (expert-style weights), not learned; the thesis reports their sensitivity.
STYLES = {
    "pres": ("Yüksek pres", {
        "CB": {"top_kazanma": .35, "ilerletme": .15, "hava": .15, "takim_etkisi": .20},
        "FB": {"top_kazanma": .35, "ilerletme": .20, "sans_yaratma": .10, "takim_etkisi": .20},
        "DM": {"top_kazanma": .45, "ilerletme": .15, "pas_guvenligi": .10, "takim_etkisi": .15},
        "CM": {"top_kazanma": .35, "ilerletme": .20, "sans_yaratma": .15, "takim_etkisi": .15},
        "AM": {"top_kazanma": .25, "sans_yaratma": .25, "bitiricilik": .15, "ilerletme": .05, "takim_etkisi": .15},
        "W": {"top_kazanma": .25, "dripling": .15, "bitiricilik": .20, "sans_yaratma": .10, "takim_etkisi": .15},
        "ST": {"top_kazanma": .25, "bitiricilik": .40, "takim_etkisi": .20}}),
    "sahiplik": ("Topa sahip olma", {
        "CB": {"pas_guvenligi": .35, "ilerletme": .30, "top_kazanma": .10, "takim_etkisi": .10},
        "FB": {"pas_guvenligi": .25, "ilerletme": .25, "sans_yaratma": .15, "takim_etkisi": .20},
        "DM": {"pas_guvenligi": .40, "ilerletme": .25, "top_kazanma": .10, "takim_etkisi": .10},
        "CM": {"pas_guvenligi": .30, "ilerletme": .25, "sans_yaratma": .20, "takim_etkisi": .10},
        "AM": {"sans_yaratma": .35, "pas_guvenligi": .20, "ilerletme": .15, "bitiricilik": .15},
        "W": {"sans_yaratma": .25, "dripling": .25, "pas_guvenligi": .15, "bitiricilik": .20},
        "ST": {"bitiricilik": .35, "sans_yaratma": .20, "pas_guvenligi": .15, "takim_etkisi": .15}}),
    "kontra": ("Hızlı hücum / kontra", {
        "CB": {"top_kazanma": .30, "ilerletme": .25, "hava": .15, "takim_etkisi": .15},
        "FB": {"ilerletme": .35, "dripling": .15, "sans_yaratma": .15, "top_kazanma": .20},
        "DM": {"top_kazanma": .35, "ilerletme": .30, "pas_guvenligi": .10, "takim_etkisi": .10},
        "CM": {"ilerletme": .35, "sans_yaratma": .20, "top_kazanma": .20, "takim_etkisi": .10},
        "AM": {"ilerletme": .25, "sans_yaratma": .30, "bitiricilik": .20, "dripling": .10},
        "W": {"dripling": .30, "ilerletme": .25, "bitiricilik": .20, "sans_yaratma": .10},
        "ST": {"bitiricilik": .45, "ilerletme": .20, "dripling": .10, "takim_etkisi": .10}}),
    "kanat": ("Kanat oyunu ve orta", {
        "CB": {"hava": .45, "top_kazanma": .20, "ilerletme": .10, "takim_etkisi": .10},
        "FB": {"orta": .40, "sans_yaratma": .20, "ilerletme": .15, "top_kazanma": .10},
        "DM": {"top_kazanma": .30, "pas_guvenligi": .25, "ilerletme": .20, "takim_etkisi": .10},
        "CM": {"sans_yaratma": .25, "ilerletme": .25, "top_kazanma": .20, "takim_etkisi": .15},
        "AM": {"sans_yaratma": .35, "orta": .15, "bitiricilik": .20, "ilerletme": .15},
        "W": {"orta": .40, "sans_yaratma": .20, "dripling": .15, "bitiricilik": .10},
        "ST": {"hava": .35, "bitiricilik": .40, "takim_etkisi": .10}}),
    "blok": ("Savunma bloğu / direkt oyun", {
        "CB": {"hava": .40, "top_kazanma": .30, "takim_etkisi": .15},
        "FB": {"top_kazanma": .45, "hava": .10, "ilerletme": .10, "takim_etkisi": .20},
        "DM": {"top_kazanma": .45, "hava": .15, "pas_guvenligi": .10, "takim_etkisi": .15},
        "CM": {"top_kazanma": .35, "ilerletme": .15, "pas_guvenligi": .15, "takim_etkisi": .20},
        "AM": {"sans_yaratma": .30, "bitiricilik": .25, "ilerletme": .15, "top_kazanma": .15},
        "W": {"bitiricilik": .25, "dripling": .25, "top_kazanma": .20, "ilerletme": .15},
        "ST": {"bitiricilik": .40, "hava": .30, "takim_etkisi": .15}}),
}
STYLE_RELIABILITY = 0.15


def _league(comp):
    for name in LEAGUES:
        if name in (comp or ""):
            return name
    return None


def _number(text):
    text = (text or "").strip().replace(",", "")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def read_source(root, relative, fields):
    """Aggregate one Kaggle CSV by (player_id, league). Returns {(player_id, league): {field: total}}."""
    with zipfile.ZipFile(root / relative) as archive:
        name = next(n for n in archive.namelist() if n.startswith("players_data-") and n.endswith(".csv"))
        with archive.open(name) as handle:
            rows = list(csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8")))
    totals = defaultdict(lambda: defaultdict(float))
    for row in rows:
        born = row.get("Born", "").strip()
        league = _league(row.get("Comp"))
        if not born or not league:
            continue
        key = (stable_id("p_", [normalized_name(row["Player"]), int(float(born))]), league)
        for column, field in fields.items():
            if column in row:
                totals[key][field] += _number(row[column])
        totals[key]["_nation"] = row.get("Nation", "").split(" ")[-1]
    return {key: dict(value) for key, value in totals.items()}


def derive(full, half):
    """Raw metric values for one player-league season; None when the source or minutes are missing."""
    out = {}
    record = dict(full or {})
    if full:
        record["on_goal_diff"] = record.get("on_goals_for", 0) - record.get("on_goals_against", 0)
    half_record = dict(half or {})
    if half:
        half_record["ball_losses"] = half_record.get("miscontrols", 0) + half_record.get("dispossessed", 0)
    for name, (field, denominator, source, _) in METRICS.items():
        data = record if source == "full" else half_record
        minutes = data.get("minutes", 0)
        if not data or (source == "half" and minutes < HALF_MIN_MINUTES) or (source == "full" and minutes <= 0):
            out[name] = None
            continue
        if denominator == "minutes":
            out[name] = 90 * data.get(field, 0) / minutes
        else:
            total = sum(data.get(part, 0) for part in denominator)
            out[name] = (data.get(field, 0) / total) if total > 0 else None
    return out


# Historical seasons (2017/18–2024/25): FBref archive fields stored on the season profile itself.
PROFILE_METRICS = {"npg90": "non_penalty_goals", "ast90": "assists", "tklw90": "tackles_won", "int90": "interceptions",
                   "npxg90": "non_penalty_xg", "kp90": "key_passes", "ppa90": "passes_penalty_area", "prgp90": "progressive_passes",
                   "prgc90": "progressive_carries", "tkl90": "tackles", "clr90": "clearances"}


def derive_profile(profile):
    """Metric values from a stored season profile; metrics the archive does not carry stay None (neutral later)."""
    minutes = profile.get("minutes") or 0
    out = {name: None for name in METRICS}
    if minutes <= 0:
        return out
    for name, field in PROFILE_METRICS.items():
        value = profile.get(field)
        if value is not None:
            out[name] = 90 * value / minutes
    if profile.get("passes_attempted"):
        out["cmppct"] = (profile.get("passes_completed") or 0) / profile["passes_attempted"]
    return out


def _percentile(sorted_values, x):
    low = bisect.bisect_left(sorted_values, x)
    high = bisect.bisect_right(sorted_values, x)
    return (low + 0.5 * (high - low)) / len(sorted_values)


class CompetencyModel:
    """Fit metric distributions per sub-role, then score competencies (0-100) and playing styles."""

    def fit(self, rows):
        """rows: iterable of (subrole, metrics dict)."""
        values = defaultdict(list)
        for role, metrics in rows:
            for name, value in metrics.items():
                if value is not None:
                    values[(role, name)].append(value)
        self.reference = {key: sorted(items) for key, items in values.items() if len(items) >= 20}
        return self

    def competencies(self, role, metrics):
        result, coverage = {}, {}
        for comp, (_, names) in COMPETENCIES.items():
            parts = []
            for name in names:
                value, reference = metrics.get(name), self.reference.get((role, name))
                if value is None or reference is None:
                    continue
                p = _percentile(reference, value)
                parts.append(p if METRICS[name][3] > 0 else 1 - p)
            result[comp] = round(100 * sum(parts) / len(parts), 2) if parts else None
            coverage[comp] = len(parts) / len(names)
        return result, coverage

    @staticmethod
    def style_score(role, competencies, reliability, style):
        """0-100 style score. Missing competencies count as neutral (50); GK keeps the base score (None here)."""
        weights = STYLES[style][1].get(role)
        if weights is None:
            return None
        total = STYLE_RELIABILITY * reliability
        for comp, weight in weights.items():
            value = competencies.get(comp)
            total += weight * (value if value is not None else 50.0)
        return round(total, 4)
