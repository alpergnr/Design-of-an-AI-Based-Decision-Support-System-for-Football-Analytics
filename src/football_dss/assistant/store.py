"""Read-only SQLite store behind the chat assistant.

The web export (apps/web/saha-analitik/dist/data) is the most complete data set: ten seasons,
typed market values with conformal intervals, sub-roles and the style model. It is loaded once
into data/processed/assistant.sqlite and rebuilt whenever the export's dataset version changes.
The assistant never writes to it and never runs free-form SQL against it.
"""
import json
from pathlib import Path
import sqlite3
import unicodedata

SCHEMA_VERSION = "assistant-store-v1"
WEB_DATA = Path("apps/web/saha-analitik/dist/data")
DB_PATH = Path("data/processed/assistant.sqlite")

# Season counting statistics copied as-is; per-90 rates are derived in SQL from minutes.
STATS = ("minutes", "appearances", "goals", "assists", "non_penalty_goals", "expected_goals", "non_penalty_xg",
         "shots", "key_passes", "progressive_passes", "progressive_carries", "passes_completed", "passes_attempted",
         "pass_completion_pct", "tackles", "tackles_won", "interceptions", "clearances", "saves", "goals_against",
         "clean_sheets")
VALUE_FIELDS = ("kind", "value_eur", "lower_eur", "upper_eur", "valuation_date", "estimate_generated_as_of", "is_verified_current")


def normalize(text):
    """Lower-case, accent-free form used for name/club matching ("Güler" -> "guler")."""
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(text.lower().replace("-", " ").replace(".", " ").split())


def _columns():
    base = ["profile_id TEXT PRIMARY KEY", "player_id TEXT", "player_name TEXT", "name_norm TEXT", "birth_year INTEGER",
            "age INTEGER", "season TEXT", "season_start INTEGER", "league TEXT", "clubs TEXT", "clubs_norm TEXT",
            "position TEXT", "subrole TEXT", "side TEXT", "foot TEXT", "contract_expiration_date TEXT", "core_quality_ok INTEGER"]
    base += [f"{name} REAL" for name in STATS]
    base += ["value_kind TEXT", "value_eur REAL", "value_lower_eur REAL", "value_upper_eur REAL", "value_date TEXT",
             "value_verified_current INTEGER"]
    return base


def _row(player):
    value = player.get("market_value") or {}
    families = player.get("position_families") or []
    clubs = player.get("clubs") or []
    return [player["profile_id"], player.get("player_id"), player.get("player_name"), normalize(player.get("player_name")),
            player.get("birth_year"), player.get("age_reported"), player.get("season"), int(player["season"][:4]),
            player.get("league"), ", ".join(clubs), normalize(" ".join(clubs)), families[0] if families else None,
            player.get("subrole"), player.get("side"), player.get("foot"), player.get("contract_expiration_date"),
            1 if player.get("core_quality_ok") else 0] + [player.get(name) for name in STATS] + [
            value.get("kind"), value.get("value_eur"), value.get("lower_eur"), value.get("upper_eur"),
            value.get("valuation_date") or value.get("estimate_generated_as_of"), 1 if value.get("is_verified_current") else 0]


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_store(root, target=None):
    """(Re)build the assistant database from the web export. Returns its path."""
    root = Path(root)
    data_dir = root / WEB_DATA
    manifest = _read(data_dir / "manifest.json")
    target = Path(target) if target else root / DB_PATH
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    columns = _columns()
    con.execute(f"CREATE TABLE players ({', '.join(columns)})")
    marks = ", ".join("?" for _ in columns)
    for season in manifest["seasons"]:
        con.executemany(f"INSERT INTO players VALUES ({marks})", (_row(p) for p in _read(root / "apps/web/saha-analitik/dist" / season["path"])))
    con.execute("CREATE TABLE style (profile_id TEXT PRIMARY KEY, season TEXT, family TEXT, cluster INTEGER, z TEXT)")
    for path in sorted((data_dir / "models").glob("profiles_*.json")):
        season = path.stem.removeprefix("profiles_").replace("_", "/")
        model = _read(path)
        con.executemany("INSERT INTO style VALUES (?, ?, ?, ?, ?)",
                        ((pid, season, item["family"], item["cluster"], json.dumps(item["z"])) for pid, item in model["profiles"].items()))
    con.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    meta = {"schema_version": SCHEMA_VERSION, "dataset_version": manifest["dataset_version"],
            "latest_season": manifest["latest_season"], "leagues": json.dumps(manifest["leagues"]),
            "seasons": json.dumps([s["season"] for s in manifest["seasons"]])}
    con.executemany("INSERT INTO meta VALUES (?, ?)", meta.items())
    for statement in ("CREATE INDEX i_name ON players(name_norm)", "CREATE INDEX i_player ON players(player_id, season)",
                      "CREATE INDEX i_season ON players(season, league, position)"):
        con.execute(statement)
    con.commit()
    con.close()
    tmp.replace(target)
    return target


def open_store(root):
    """Open the database read-only, rebuilding it first if the web export changed."""
    root = Path(root)
    path = root / DB_PATH
    expected = _read(root / WEB_DATA / "manifest.json")["dataset_version"]
    current = None
    if path.exists():
        try:
            with sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True) as probe:
                found = dict(probe.execute("SELECT key, value FROM meta").fetchall())
                if found.get("schema_version") == SCHEMA_VERSION:
                    current = found.get("dataset_version")
        except sqlite3.Error:
            current = None
    if current != expected:
        build_store(root, path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con
