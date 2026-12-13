"""Read-only relational SQLite store behind the chat assistant.

The web export (apps/web/saha-analitik/dist/data) is the most complete data set: ten seasons,
typed market values with conformal intervals, sub-roles and the style model. It is loaded once
into data/processed/assistant.sqlite and rebuilt whenever the export's dataset version changes.

Schema (third normal form; every non-key column depends only on its table's key):
  player(player_id)            one row per person: name, birth year, nationality, preferred foot
  club(club_id)                one row per club name
  season(season)               ten seasons, with the start year and an "in progress" flag
  profile(profile_id)          one row per player, season and league: age, position, sub-role, season statistics
  profile_club(profile_id, club_id)   many-to-many: a player can play for two clubs in one league-season
  market_value(profile_id)     the value shown for that profile (dated source record or model estimate, with interval)
  first_half(profile_id)       2025/26 first-half advanced statistics (own minutes)
  season_extra(profile_id)     2025/26-2026/27 basic season-end fields (shots on target, crosses, fouls, cards, goalkeeping)
  style(profile_id)            style-model cluster and standardized vector
The view `players` joins them back into one row per profile; the fixed tools and the read-only SQL tool query it.
The assistant never writes: the database is opened with mode=ro and free SQL also runs under an authorizer.
"""
import json
from pathlib import Path
import sqlite3
import unicodedata

SCHEMA_VERSION = "assistant-store-v4-relational"
WEB_DATA = Path("apps/web/saha-analitik/dist/data")
DB_PATH = Path("data/processed/assistant.sqlite")
LEAGUES = ("Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1")

# Season counting statistics copied as-is; per-90 rates are derived in SQL from minutes.
STATS = ("minutes", "appearances", "goals", "assists", "non_penalty_goals", "expected_goals", "non_penalty_xg",
         "shots", "key_passes", "progressive_passes", "progressive_carries", "passes_completed", "passes_attempted",
         "pass_completion_pct", "tackles", "tackles_won", "interceptions", "clearances", "saves", "goals_against",
         "clean_sheets")
# 2025/26 first-half advanced fields (FBref removed them on 20 January 2026); stored with their own minutes.
FIRST_HALF = ("minutes", "xg", "npxg", "xag", "key_passes", "shot_creating_actions", "progressive_passes", "progressive_carries",
              "progressive_receptions", "passes_penalty_area", "pass_completion_pct", "tackles", "tackles_won", "interceptions",
              "clearances", "blocks", "recoveries", "aerials_won_pct", "takeons_won", "touches")
# 2025/26 and 2026/27 basic season-end fields that survived FBref's Opta removal (same source as season totals).
EXTRAS = ("starts", "shots_on_target", "crosses", "fouls_committed", "fouls_drawn", "offsides", "yellow_cards", "red_cards",
          "on_goals_for", "on_goals_against", "plus_minus", "gk_saves", "gk_shots_on_target_against", "gk_save_pct",
          "gk_goals_against", "gk_clean_sheets", "gk_penalties_saved")
VALUE_COLUMNS = ("value_kind", "value_eur", "value_lower_eur", "value_upper_eur", "value_date", "value_verified_current")

SCHEMA = [
    """CREATE TABLE player (
        player_id TEXT PRIMARY KEY,
        player_name TEXT NOT NULL,
        name_norm TEXT NOT NULL,
        birth_year INTEGER,
        nation TEXT,
        foot TEXT CHECK (foot IN ('left', 'right', 'both') OR foot IS NULL))""",
    """CREATE TABLE club (
        club_id INTEGER PRIMARY KEY,
        club_name TEXT NOT NULL UNIQUE,
        club_norm TEXT NOT NULL)""",
    """CREATE TABLE season (
        season TEXT PRIMARY KEY,
        season_start INTEGER NOT NULL UNIQUE,
        in_progress INTEGER NOT NULL CHECK (in_progress IN (0, 1)))""",
    f"""CREATE TABLE profile (
        profile_id TEXT PRIMARY KEY,
        player_id TEXT NOT NULL REFERENCES player(player_id),
        season TEXT NOT NULL REFERENCES season(season),
        league TEXT NOT NULL CHECK (league IN ({", ".join("'" + x + "'" for x in LEAGUES)})),
        age INTEGER,
        position TEXT CHECK (position IN ('GK', 'DF', 'MF', 'FW') OR position IS NULL),
        subrole TEXT,
        side TEXT,
        contract_expiration_date TEXT,
        core_quality_ok INTEGER NOT NULL,
        {", ".join(f"{name} REAL" for name in STATS)},
        UNIQUE (player_id, season, league))""",
    """CREATE TABLE profile_club (
        profile_id TEXT NOT NULL REFERENCES profile(profile_id),
        club_id INTEGER NOT NULL REFERENCES club(club_id),
        ord INTEGER NOT NULL,
        PRIMARY KEY (profile_id, club_id))""",
    """CREATE TABLE market_value (
        profile_id TEXT PRIMARY KEY REFERENCES profile(profile_id),
        value_kind TEXT,
        value_eur REAL CHECK (value_eur IS NULL OR value_eur >= 0),
        value_lower_eur REAL,
        value_upper_eur REAL,
        value_date TEXT,
        value_verified_current INTEGER NOT NULL)""",
    f"""CREATE TABLE first_half (
        profile_id TEXT PRIMARY KEY REFERENCES profile(profile_id),
        {", ".join(f"{name} REAL" for name in FIRST_HALF)})""",
    f"""CREATE TABLE season_extra (
        profile_id TEXT PRIMARY KEY REFERENCES profile(profile_id),
        {", ".join(f"{name} REAL" for name in EXTRAS)})""",
    """CREATE TABLE style (
        profile_id TEXT PRIMARY KEY REFERENCES profile(profile_id),
        season TEXT NOT NULL REFERENCES season(season),
        family TEXT, cluster INTEGER, z TEXT)""",
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)",
    "CREATE INDEX i_player_name ON player(name_norm)",
    "CREATE INDEX i_profile_player ON profile(player_id, season)",
    "CREATE INDEX i_profile_season ON profile(season, league, position)",
    "CREATE INDEX i_profile_club_club ON profile_club(club_id)",
    "CREATE INDEX i_value_eur ON market_value(value_eur)",
    # One row per profile with the column names the tools use (same as the former single wide table).
    f"""CREATE VIEW players AS
        SELECT p.profile_id, p.player_id, pl.player_name, pl.name_norm, pl.birth_year, p.age, p.season, s.season_start,
               p.league,
               (SELECT group_concat(club_name, ', ') FROM (SELECT c.club_name FROM profile_club pc JOIN club c ON c.club_id = pc.club_id
                 WHERE pc.profile_id = p.profile_id ORDER BY pc.ord)) AS clubs,
               (SELECT group_concat(club_norm, ' ') FROM (SELECT c.club_norm FROM profile_club pc JOIN club c ON c.club_id = pc.club_id
                 WHERE pc.profile_id = p.profile_id ORDER BY pc.ord)) AS clubs_norm, p.position, p.subrole, p.side, pl.foot, p.contract_expiration_date,
               p.core_quality_ok, {", ".join("p." + name for name in STATS)},
               {", ".join("mv." + name for name in VALUE_COLUMNS)}, pl.nation,
               {", ".join(f"fh.{name} AS fh_{name}" for name in FIRST_HALF)},
               {", ".join(f"ex.{name} AS ex_{name}" for name in EXTRAS)}
        FROM profile p
        JOIN player pl ON pl.player_id = p.player_id
        JOIN season s ON s.season = p.season
        LEFT JOIN market_value mv ON mv.profile_id = p.profile_id
        LEFT JOIN first_half fh ON fh.profile_id = p.profile_id
        LEFT JOIN season_extra ex ON ex.profile_id = p.profile_id""",
]


def normalize(text):
    """Lower-case, accent-free form used for name/club matching ("Güler" -> "guler")."""
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(text.lower().replace("-", " ").replace(".", " ").split())


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _insert(con, table, rows):
    rows = list(rows)
    if rows:
        con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' for _ in rows[0])})", rows)


def build_store(root, target=None):
    """(Re)build the relational assistant database from the web export. Returns its path."""
    root = Path(root)
    data_dir = root / WEB_DATA
    manifest = _read(data_dir / "manifest.json")
    target = Path(target) if target else root / DB_PATH
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.execute("PRAGMA foreign_keys = ON")
    for statement in SCHEMA:
        con.execute(statement)
    latest = manifest["latest_season"]
    seasons = [s["season"] for s in manifest["seasons"]]
    _insert(con, "season", ((s, int(s[:4]), 1 if s == latest else 0) for s in sorted(seasons)))
    players, clubs = {}, {}
    profiles, links, values, halves, extras = [], [], [], [], []
    for entry in sorted(manifest["seasons"], key=lambda e: e["season"]):
        for item in _read(root / "apps/web/saha-analitik/dist" / entry["path"]):
            pid = item.get("player_id")
            nation = ((item.get("nation_labels") or [""])[0].split(" ")[-1] or None)
            # Later seasons overwrite earlier ones: the player row keeps the most recent name, nationality and foot.
            old = players.get(pid, (None,) * 6)
            players[pid] = (pid, item.get("player_name") or old[1], normalize(item.get("player_name") or old[1]),
                            item.get("birth_year") or old[3], nation or old[4], item.get("foot") or old[5])
            families = item.get("position_families") or []
            profiles.append((item["profile_id"], pid, item["season"], item.get("league"), item.get("age_reported"),
                             families[0] if families else None, item.get("subrole"), item.get("side"),
                             item.get("contract_expiration_date"), 1 if item.get("core_quality_ok") else 0,
                             *(item.get(name) for name in STATS)))
            for order, name in enumerate(item.get("clubs") or []):
                if name not in clubs:
                    clubs[name] = (len(clubs) + 1, name, normalize(name))
                links.append((item["profile_id"], clubs[name][0], order))
            value = item.get("market_value") or {}
            values.append((item["profile_id"], value.get("kind"), value.get("value_eur"), value.get("lower_eur"),
                           value.get("upper_eur"), value.get("valuation_date") or value.get("estimate_generated_as_of"),
                           1 if value.get("is_verified_current") else 0))
            if item.get("first_half_advanced"):
                halves.append((item["profile_id"], *(item["first_half_advanced"].get(name) for name in FIRST_HALF)))
            if item.get("season_extras"):
                extras.append((item["profile_id"], *(item["season_extras"].get(name) for name in EXTRAS)))
    _insert(con, "player", players.values())
    _insert(con, "club", clubs.values())
    _insert(con, "profile", profiles)
    _insert(con, "profile_club", links)
    _insert(con, "market_value", values)
    _insert(con, "first_half", halves)
    _insert(con, "season_extra", extras)
    for path in sorted((data_dir / "models").glob("profiles_*.json")):
        season = path.stem.removeprefix("profiles_").replace("_", "/")
        model = _read(path)
        _insert(con, "style", ((pid, season, item["family"], item["cluster"], json.dumps(item["z"])) for pid, item in model["profiles"].items()))
    meta = {"schema_version": SCHEMA_VERSION, "dataset_version": manifest["dataset_version"],
            "latest_season": latest, "leagues": json.dumps(manifest["leagues"]), "seasons": json.dumps(seasons)}
    _insert(con, "meta", meta.items())
    problems = con.execute("PRAGMA foreign_key_check").fetchall()
    if problems:
        raise ValueError(f"Yabancı anahtar ihlali: {problems[:3]}")
    con.commit()
    con.execute("ANALYZE")
    con.close()
    tmp.replace(target)
    return target


def table_counts(con):
    """Row count of every base table (for the thesis and the data overview)."""
    names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {name: con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in names}


def open_store(root):
    """Open the database read-only, rebuilding it first if the web export changed."""
    root = Path(root)
    path = root / DB_PATH
    expected = _read(root / WEB_DATA / "manifest.json")["dataset_version"]
    current = None
    if path.exists():
        probe = None
        try:
            # sqlite3's context manager only commits; close explicitly so Windows can replace the file afterwards.
            probe = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
            found = dict(probe.execute("SELECT key, value FROM meta").fetchall())
            if found.get("schema_version") == SCHEMA_VERSION:
                current = found.get("dataset_version")
        except sqlite3.Error:
            current = None
        finally:
            if probe is not None:
                probe.close()
    if current != expected:
        build_store(root, path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con
