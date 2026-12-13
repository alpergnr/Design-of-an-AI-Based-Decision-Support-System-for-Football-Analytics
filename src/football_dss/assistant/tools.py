"""Fixed, parameterised tools the chat assistant may call.

Every number the assistant reports must come from one of these functions. The language model
chooses a tool and its arguments; validation happens here. The fixed tools never compose SQL from model
text except through whitelisted column names and bound parameters. The one exception is sql_query: a single
read-only SELECT written by the model, run on a separate read-only connection under an SQLite authorizer
that allows only reads, with a time limit and a row limit.
"""
import difflib
import json
import math
import re
import sqlite3
import time

from .store import normalize

POSITIONS = {"GK": "Kaleci", "DF": "Defans", "MF": "Orta saha", "FW": "Forvet"}
SUBROLES = {"GK": "Kaleci", "CB": "Stoper", "FB": "Bek", "DM": "Ön libero (6)", "CM": "Merkez orta saha (8)",
            "AM": "On numara (10)", "W": "Kanat", "ST": "Santrfor"}
VALUE_KIND_TR = {"dated_source_reference": "tarihli kaynak kaydı (Transfermarkt)", "verified_current_source": "doğrulanmış güncel kaynak",
                 "model_estimate": "model tahmini (CQR aralıklı)", "archival_source": "arşiv kaynak kaydı"}
# Whitelisted sort keys -> SQL expression. Per-90 rates require at least 450 minutes to avoid tiny samples.
SORTS = {
    "value_eur": "COALESCE(cv.value_eur, p.value_eur)", "age": "p.age", "minutes": "p.minutes",
    "goals": "p.goals", "assists": "p.assists", "expected_goals": "p.expected_goals", "shots": "p.shots",
    "key_passes": "p.key_passes", "progressive_passes": "p.progressive_passes", "progressive_carries": "p.progressive_carries",
    "tackles_won": "p.tackles_won", "interceptions": "p.interceptions", "clearances": "p.clearances",
    "saves": "p.saves", "clean_sheets": "p.clean_sheets", "pass_completion_pct": "p.pass_completion_pct",
    "goals_per90": "p.goals * 90.0 / p.minutes", "assists_per90": "p.assists * 90.0 / p.minutes",
    "goal_contributions": "(p.goals + p.assists)", "goal_contributions_per90": "(p.goals + p.assists) * 90.0 / p.minutes",
    "expected_goals_per90": "p.expected_goals * 90.0 / p.minutes", "key_passes_per90": "p.key_passes * 90.0 / p.minutes",
    "tackles_won_per90": "p.tackles_won * 90.0 / p.minutes", "interceptions_per90": "p.interceptions * 90.0 / p.minutes",
}
STYLE_FEATURES_NOTE = "dokuz boyutlu standartlaştırılmış tarz vektörü (K-means profil modeli, style-v1)"
MAX_LIMIT = 10
FIRST_HALF_TR = {"xg": "xG", "npxg": "penaltısız xG", "xag": "xA", "key_passes": "kilit pas", "shot_creating_actions": "şut yaratan aksiyon",
                 "progressive_passes": "ilerletici pas", "progressive_carries": "ilerletici taşıma", "progressive_receptions": "ilerletici pas alma",
                 "passes_penalty_area": "ceza sahasına pas", "pass_completion_pct": "pas isabeti %", "tackles": "müdahale", "tackles_won": "kazanılan müdahale",
                 "interceptions": "pas arası", "clearances": "uzaklaştırma", "blocks": "blok", "recoveries": "top kazanma",
                 "aerials_won_pct": "hava topu %", "takeons_won": "başarılı dripling", "touches": "topla buluşma"}
EXTRAS_TR = {"starts": "ilk 11", "shots_on_target": "isabetli şut", "crosses": "orta", "fouls_committed": "yapılan faul",
             "fouls_drawn": "kazanılan faul", "offsides": "ofsayt", "yellow_cards": "sarı kart", "red_cards": "kırmızı kart",
             "on_goals_for": "sahadayken atılan gol", "on_goals_against": "sahadayken yenilen gol", "plus_minus": "artı/eksi",
             "gk_saves": "kurtarış", "gk_shots_on_target_against": "kaleye isabetli şut", "gk_save_pct": "kurtarış oranı %",
             "gk_goals_against": "yenilen gol", "gk_clean_sheets": "gol yememe", "gk_penalties_saved": "kurtarılan penaltı"}
# Capitalised words that are not player names (question starters, competitions, units).
NAME_STOPWORDS = {"premier", "league", "la", "liga", "serie", "bundesliga", "ligue", "eur", "euro", "mn", "milyon", "en", "hangi", "kim",
                  "kimdir", "nedir", "ne", "nasil", "bana", "bir", "ve", "ile", "icin", "sezon", "sezonu", "sezonunda", "takim", "kadro",
                  "gol", "asist", "xg", "xa", "fc", "cf", "ac", "sc", "as", "real", "the", "de", "da", "di", "del", "van", "von",
                  "sql", "avrupa", "ingiltere", "ispanya", "italya", "almanya", "fransa", "turkiye"}
# Countries and nationality adjectives ("Brezilyalı", "Fransız") are capitalised in Turkish but are not names.
COUNTRY_WORDS = {"brezilya", "arjantin", "fransiz", "ispanyol", "alman", "ingiliz", "italyan", "portekiz", "hollanda", "belcika",
                 "turk", "senegal", "fas", "nijerya", "kolombiya", "uruguay", "hirvat", "sirp", "norvec", "danimarka", "isvec",
                 "isvicre", "avusturya", "polonya", "japon", "kore", "amerika", "abd", "meksika", "gana", "kamerun", "fildisi",
                 "cezayir", "misir", "ekvador", "sili", "peru", "paraguay", "iskocya", "galler", "irlanda", "cek", "slovak",
                 "macar", "yunan", "ukrayna", "rus", "gurcu", "mali", "gine", "tunus", "kanada", "avustralya", "isvecli"}


def is_country_word(word):
    """'Brezilyalı', 'Fransız', 'Arjantinliler' -> True. The dotless ı is mapped to i first (normalize() would drop it)."""
    token = normalize(word.replace("ı", "i"))
    for suffix in ("liler", "lular", "lilar", "lular", "li", "lu", "lar", "ler", ""):
        if token.endswith(suffix) and token[: len(token) - len(suffix) or None] in COUNTRY_WORDS:
            return True
    return False


# Turkish / English role words and sub-role codes a model may put in either field.
ROLE_WORDS = {
    "kaleci": ("GK", None), "goalkeeper": ("GK", None), "gk": ("GK", None),
    "defans": ("DF", None), "defender": ("DF", None), "df": ("DF", None), "savunma": ("DF", None),
    "orta saha": ("MF", None), "ortasaha": ("MF", None), "midfielder": ("MF", None), "mf": ("MF", None),
    "forvet": ("FW", None), "forward": ("FW", None), "fw": ("FW", None), "hucumcu": ("FW", None),
    "stoper": (None, "CB"), "cb": (None, "CB"), "centre back": (None, "CB"), "center back": (None, "CB"),
    "bek": (None, "FB"), "fb": (None, "FB"), "sag bek": (None, "FB"), "sol bek": (None, "FB"), "full back": (None, "FB"), "fullback": (None, "FB"),
    "lb": (None, "FB"), "rb": (None, "FB"), "wing back": (None, "FB"),
    "on libero": (None, "DM"), "dm": (None, "DM"), "cdm": (None, "DM"), "defansif orta saha": (None, "DM"), "6": (None, "DM"),
    "merkez orta saha": (None, "CM"), "cm": (None, "CM"), "8": (None, "CM"),
    "on numara": (None, "AM"), "am": (None, "AM"), "cam": (None, "AM"), "10": (None, "AM"),
    "kanat": (None, "W"), "w": (None, "W"), "winger": (None, "W"), "lw": (None, "W"), "rw": (None, "W"), "kanat oyuncusu": (None, "W"),
    "santrfor": (None, "ST"), "st": (None, "ST"), "striker": (None, "ST"), "cf": (None, "ST"), "golcu": (None, "ST"),
}


def _role_arguments(position, subrole):
    """Map whatever the model put in position/subrole onto (family code, sub-role code)."""
    out_position, out_subrole = None, None
    for value in (position, subrole):
        if value in (None, ""):
            continue
        key = normalize(value)
        if key not in ROLE_WORDS:
            raise ToolError(f"Tanınmayan mevki: {value}. position: GK/DF/MF/FW, subrole: {', '.join(SUBROLES)}.")
        fam, sub = ROLE_WORDS[key]
        out_position = out_position or fam
        out_subrole = out_subrole or sub
    if out_subrole:  # a sub-role already implies its family; keep both only when consistent
        out_position = None
    return out_position, out_subrole


SQL_MAX_ROWS = 50
SQL_TIME_LIMIT_S = 3.0
SQL_MAX_CHARS = 2000
# Authorizer actions a read-only query needs; everything else (writes, PRAGMA, ATTACH, ...) is denied.
SQL_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
SQL_SCHEMA_NOTE = (
    "Görünüm players: her satır bir oyuncunun bir sezon ve ligdeki profilidir ve istatistik sütunları o sezonun TOPLAMIDIR; "
    "en çok/en az soruları için sütuna göre ORDER BY ... DESC LIMIT n kullan, COUNT(*) yalnız oyuncu (satır) sayar. Sütunlar: player_id, player_name, birth_year, age, "
    "season ('2025/2026' biçimi), league ('Premier League','La Liga','Serie A','Bundesliga','Ligue 1'), clubs, position (GK, DF, MF, FW), "
    "subrole (GK, CB, FB, DM, CM, AM, W, ST), foot ('left','right','both'), nation (FBref ülke kodu: BRA, TUR, ENG, FRA...; eski sezonlarda boş olabilir), "
    "minutes, appearances, goals, assists, expected_goals, shots, key_passes, progressive_passes, tackles_won, interceptions, "
    "saves, clean_sheets, value_eur, value_kind, ex_shots_on_target, ex_crosses, ex_fouls_committed, ex_fouls_drawn, "
    "ex_yellow_cards, ex_red_cards, ex_plus_minus (ex_ alanları yalnız 2025/26 ve 2026/27). "
    "Normalize tablolar: player, club(club_id, club_name), profile, profile_club(profile_id, club_id), market_value, season(season, in_progress). "
    "Örnek: SELECT player_name, clubs, goals FROM players WHERE season = '2024/2025' AND league = 'Serie A' ORDER BY goals DESC LIMIT 5")


def _reject_row_count_ranking(text, columns, rows):
    """Each players row is already a season total, so COUNT(*) grouped by player is always 1.

    A small model sometimes answers "most yellow cards" by counting rows; the result passes the number
    check because every value is in the tool output. Such a query is refused with a hint so the model rewrites it.
    """
    if not rows or not re.search(r"(?is)\bgroup\s+by\b[^()]*\bplayer_(name|id)\b", text):
        return
    aliases = {m.group(1).lower() for m in re.finditer(r"(?is)\bcount\s*\([^)]*\)\s*(?:as\s+)?(\w+)", text)
               if m.group(1).lower() not in {"from", "over", "filter"}}
    for index, name in enumerate(columns):
        if (name.lower() in aliases or name.lower().startswith("count(")) and all(row[index] == 1 for row in rows):
            raise ToolError("Bu sorgu oyuncu başına satır saydı ve her oyuncu için 1 verdi: players tablosunda her satır zaten "
                            "bir oyuncunun sezon toplamıdır. COUNT yerine ilgili sütunu seç ve ORDER BY sütun DESC LIMIT n ile sırala "
                            "(ör. SELECT player_name, clubs, ex_yellow_cards FROM players WHERE ... ORDER BY ex_yellow_cards DESC LIMIT 3).")


class ToolError(ValueError):
    """Invalid tool arguments; the message is shown to the model so it can correct itself."""


def _round(value, digits=2):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return int(value) if float(value).is_integer() else round(float(value), digits)


def _value(row, prefix=""):
    eur = row[prefix + "value_eur"]
    if eur is None:
        return None
    out = {"eur": int(eur), "turu": VALUE_KIND_TR.get(row[prefix + "value_kind"], row[prefix + "value_kind"]),
           "tarih": row[prefix + "value_date"], "guncel_dogrulanmis": bool(row[prefix + "value_verified_current"])}
    if row[prefix + "value_lower_eur"] is not None:
        out["aralik_alt_eur"] = int(row[prefix + "value_lower_eur"])
        out["aralik_ust_eur"] = int(row[prefix + "value_upper_eur"])
    return out


def _first_half(row):
    """2025/26 first-half advanced block (own minutes), or None."""
    if "fh_minutes" not in row.keys() or not row["fh_minutes"]:
        return None
    out = {"kapsam": "2025/26 ilk yarı (20 Ocak 2026 öncesi son FBref kaydı)", "dakika": _round(row["fh_minutes"])}
    for key, label in FIRST_HALF_TR.items():
        value = row["fh_" + key]
        if value is not None:
            out[label] = _round(value)
    return out


def _extras(row):
    """2025/26-2026/27 basic season-end fields (shots on target, crosses, fouls, cards, on-pitch goals, goalkeeping), or None."""
    if "ex_starts" not in row.keys():
        return None
    out = {label: _round(row["ex_" + key]) for key, label in EXTRAS_TR.items() if row["ex_" + key] is not None}
    return out or None


def _card(row, stats=("minutes", "goals", "assists")):
    card = {"oyuncu": row["player_name"], "player_id": row["player_id"], "sezon": row["season"], "lig": row["league"],
            "kulup": row["clubs"], "yas": row["age"], "mevki": POSITIONS.get(row["position"], row["position"]),
            "alt_rol": SUBROLES.get(row["subrole"], row["subrole"])}
    for name in stats:
        card[name] = _round(row[name])
    return card


COMPARE_LABELS = {"minutes": "dakika", "appearances": "maç", "goals": "gol", "assists": "asist", "expected_goals": "xG",
                  "key_passes": "kilit pas", "progressive_passes": "ilerletici pas", "tackles_won": "kazanılan müdahale",
                  "interceptions": "pas arası", "gol_asist_90": "90 dakikada gol+asist"}


def compare_metrics(cards):
    """For each metric, the players ordered from highest to lowest, e.g. {"asist": "Haaland 8 > Mbappé 5"}."""
    cards = [card for card in cards if card.get("oyuncu")]
    out = {}
    for key, label in COMPARE_LABELS.items():
        values = [(card["oyuncu"], card[key]) for card in cards if isinstance(card.get(key), (int, float))]
        if len(values) < 2:
            continue
        values.sort(key=lambda item: -item[1])
        if values[0][1] == values[-1][1]:
            out[label] = "eşit: " + ", ".join(f"{name} {value:g}" for name, value in values)
        else:
            out[label] = " > ".join(f"{name} {value:g}" for name, value in values)
    return out


class AssistantTools:
    def __init__(self, con, current_pool=None, research=None):
        self.con = con
        self.current_pool = current_pool
        self.research = research or {}
        meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        self.latest = meta["latest_season"]
        self.seasons = json.loads(meta["seasons"])
        self.leagues = json.loads(meta["leagues"])
        self.dataset_version = meta["dataset_version"]
        # Latest completed season = the one before the in-progress latest season.
        self.completed = sorted(self.seasons)[-2]
        self._build_entity_index()

    # ------------------------------------------------------------------ entity grounding
    def _build_entity_index(self):
        """Indexes of player names and clubs used to ground questions and to check answers."""
        self.name_index, self.surname_index, self.display = {}, {}, {}
        minutes = {}
        for row in self.con.execute("SELECT player_id, player_name, name_norm, SUM(minutes) AS m FROM players GROUP BY player_id"):
            self.name_index.setdefault(row["name_norm"], set()).add(row["player_id"])
            self.surname_index.setdefault(row["name_norm"].split()[-1], set()).add(row["player_id"])
            self.display[row["player_id"]] = row["player_name"]
            minutes[row["player_id"]] = row["m"] or 0
        self.career_minutes = minutes
        clubs = set()
        for (text,) in self.con.execute("SELECT DISTINCT clubs FROM players"):
            for club in (text or "").split(", "):
                if len(normalize(club)) >= 4:
                    clubs.add(normalize(club))
        self.club_names = clubs
        self.all_names = sorted(self.name_index)

    @staticmethod
    def _clean_question(text):
        # "Güler'in", "Haaland’ı" -> "Güler", "Haaland"
        return re.sub(r"(\w)['’]\w+", r"\1", text or "")

    def link_names(self, question):
        """Players named in a question: known (in the database) and unknown capitalised names with suggestions."""
        text = self._clean_question(question)
        words = re.findall(r"[\wÇĞİÖŞÜçğıöşüÀ-ÿ\-\.]+", text)
        norm = [normalize(w) for w in words]
        used, known = set(), {}
        for n in (4, 3, 2):
            for i in range(len(norm) - n + 1):
                if any(j in used for j in range(i, i + n)):
                    continue
                span = " ".join(norm[i:i + n])
                ids = self.name_index.get(span)
                if ids:
                    pid = max(ids, key=lambda x: self.career_minutes.get(x, 0))
                    known[pid] = self.display[pid]
                    used.update(range(i, i + n))
        for i, word in enumerate(words):   # single capitalised surname such as "Haaland"
            token = norm[i]
            if i in used or not word[:1].isupper() or len(token) < 4 or token in NAME_STOPWORDS or token in self.club_names:
                continue
            ids = self.surname_index.get(token)
            if ids:
                best = sorted(ids, key=lambda x: -self.career_minutes.get(x, 0))
                if len(best) == 1 or self.career_minutes.get(best[0], 0) >= 3 * max(self.career_minutes.get(best[1], 0), 1):
                    known[best[0]] = self.display[best[0]]
                    used.add(i)
        unknown, i = [], 0
        while i < len(words):   # runs of capitalised words that matched nothing
            if i in used or not words[i][:1].isupper() or norm[i] in NAME_STOPWORDS or is_country_word(words[i]):
                i += 1; continue
            j = i
            while j < len(words) and j not in used and words[j][:1].isupper() and norm[j] not in NAME_STOPWORDS and not is_country_word(words[j]):
                j += 1
            span = " ".join(words[i:j]); key = " ".join(norm[i:j])
            is_club = any(key == c or key in c.split() for c in self.club_names)
            if not is_club and (j - i >= 2 or (len(key) >= 5 and i > 0)):
                suggestions = [self.display[max(self.name_index[m], key=lambda x: self.career_minutes.get(x, 0))]
                               for m in difflib.get_close_matches(key, self.all_names, n=3, cutoff=0.72)]
                unknown.append({"name": span, "suggestions": suggestions})
            i = max(j, i + 1)
        return {"known": [{"player_id": k, "name": v} for k, v in known.items()], "unknown": unknown}

    def find_entities(self, text):
        """Club names and full player names that occur in an answer (normalised)."""
        body = " " + normalize(re.sub(r"[^\w\s-]", " ", self._clean_question(text))) + " "
        clubs = sorted(c for c in self.club_names if f" {c} " in body)
        players = sorted({name for name in self.all_names if len(name.split()) >= 2 and f" {name} " in body})
        return clubs, players

    def fact_card(self, player_id):
        """Deterministic database card for a player (latest season profile), shown under the answer."""
        row = self._profile(player_id)
        if row is None:
            return None
        value = self._current_value(player_id) or _value(row)
        return {"oyuncu": row["player_name"], "sezon": row["season"], "kulup": row["clubs"], "lig": row["league"],
                "mevki": SUBROLES.get(row["subrole"], POSITIONS.get(row["position"], row["position"])), "yas": row["age"],
                "dakika": _round(row["minutes"]), "gol": _round(row["goals"]), "asist": _round(row["assists"]),
                "deger": value, "sezonlar": self._seasons_of(player_id)}

    # ------------------------------------------------------------------ helpers
    def _season(self, season, default=None):
        if season in (None, ""):
            return default or self.completed
        text = str(season).replace("-", "/").strip()
        if len(text) == 7 and text[4] == "/":  # 2025/26
            text = text[:5] + text[:2] + text[5:]
        if text.isdigit() and len(text) == 4:
            text = f"{text}/{int(text) + 1}"
        if text not in self.seasons:
            raise ToolError(f"Sezon bulunamadı: {season}. Kullanılabilir sezonlar: {', '.join(sorted(self.seasons))}.")
        return text

    def _league(self, league):
        if not league:
            return None
        wanted = normalize(league)
        aliases = {"premier": "Premier League", "epl": "Premier League", "ingiltere": "Premier League", "laliga": "La Liga",
                   "la liga": "La Liga", "ispanya": "La Liga", "serie a": "Serie A", "italya": "Serie A", "bundesliga": "Bundesliga",
                   "almanya": "Bundesliga", "ligue 1": "Ligue 1", "fransa": "Ligue 1"}
        for key, name in aliases.items():
            if key in wanted:
                return name
        for name in self.leagues:
            if normalize(name) == wanted:
                return name
        raise ToolError(f"Lig bulunamadı: {league}. Kapsamdaki ligler: {', '.join(self.leagues)}.")

    def _players_by_name(self, name):
        tokens = normalize(name).split()
        if not tokens:
            raise ToolError("Oyuncu adı boş.")
        clause = " AND ".join("(' ' || name_norm || ' ') LIKE ?" for _ in tokens)
        rows = self.con.execute(f"SELECT player_id, player_name, birth_year, MAX(season) AS last_season, SUM(minutes) AS total_minutes "
                                f"FROM players WHERE {clause} GROUP BY player_id ORDER BY total_minutes DESC LIMIT 8",
                                [f"% {t}%" for t in tokens]).fetchall()
        if not rows:
            raise ToolError(f"'{name}' adında oyuncu bulunamadı. Adı farklı yazmayı veya search_players aracını dene.")
        return rows

    def _resolve(self, name, player_id=None):
        if player_id:
            row = self.con.execute("SELECT player_id, player_name FROM players WHERE player_id = ? LIMIT 1", [str(player_id)]).fetchone()
            if row:
                return row["player_id"], None
            if not name:  # small models sometimes invent ids; fall back to the name when one is given
                raise ToolError(f"player_id bulunamadı: {player_id}. Oyuncu adıyla (name) tekrar çağır.")
        rows = self._players_by_name(name)
        exact = [r for r in rows if normalize(r["player_name"]) == normalize(name)]
        if len(exact) == 1 or len(rows) == 1:
            return (exact or rows)[0]["player_id"], None
        # A clearly dominant namesake (3x the career minutes of the next) is the intended player.
        first, second = (rows[0]["total_minutes"] or 0), (rows[1]["total_minutes"] or 0)
        if not exact and first >= 3 * max(second, 1):
            return rows[0]["player_id"], None
        return None, [{"oyuncu": r["player_name"], "player_id": r["player_id"], "dogum_yili": r["birth_year"], "son_sezon": r["last_season"]} for r in rows]

    def _profile(self, player_id, season=None):
        if season:
            row = self.con.execute("SELECT * FROM players WHERE player_id = ? AND season = ? ORDER BY minutes DESC LIMIT 1", [player_id, season]).fetchone()
        else:
            row = self.con.execute("SELECT * FROM players WHERE player_id = ? ORDER BY season DESC, minutes DESC LIMIT 1", [player_id]).fetchone()
        return row

    def _current_value(self, player_id):
        row = self.con.execute("SELECT * FROM players WHERE player_id = ? AND season = ? ORDER BY minutes DESC LIMIT 1", [player_id, self.latest]).fetchone()
        return _value(row) if row else None

    # ------------------------------------------------------------------ tools
    def _sql_connection(self):
        """Separate read-only connection for model-written SQL, so its authorizer never affects the fixed tools."""
        if getattr(self, "_sql_con", None) is None:
            path = next((row[2] for row in self.con.execute("PRAGMA database_list") if row[1] == "main"), "")
            if not path:
                raise ToolError("SQL sorgusu bu veritabanında kullanılamıyor.")
            self._sql_con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        return self._sql_con

    def sql_query(self, sql=None):
        text = str(sql or "").strip().rstrip(";").strip()
        if not text:
            raise ToolError("sql boş. Tek bir SELECT sorgusu yaz.")
        if len(text) > SQL_MAX_CHARS:
            raise ToolError(f"Sorgu çok uzun (en fazla {SQL_MAX_CHARS} karakter).")
        if not re.match(r"(?is)^(select|with)\b", text):
            raise ToolError("Yalnız SELECT (veya WITH ... SELECT) sorgusu çalıştırılabilir; veri değiştirilemez.")
        if ";" in text:
            raise ToolError("Tek bir sorgu yaz; noktalı virgül kullanma.")
        con = self._sql_connection()
        deadline = time.monotonic() + SQL_TIME_LIMIT_S
        con.set_authorizer(lambda action, *args: sqlite3.SQLITE_OK if action in SQL_ALLOWED_ACTIONS else sqlite3.SQLITE_DENY)
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 20000)
        try:
            cursor = con.execute(text)
            columns = [d[0] for d in cursor.description or []]
            rows = cursor.fetchmany(SQL_MAX_ROWS + 1)
        except sqlite3.Error as error:
            message = str(error)
            if "interrupted" in message:
                message = f"sorgu {SQL_TIME_LIMIT_S:g} saniyede bitmedi; filtre ekle veya sorguyu sadeleştir"
            elif "not authorized" in message:
                message = "yalnız okuma izni var"
            raise ToolError(f"SQL hatası: {message}. Şemadaki tablo ve sütun adlarını kullan: {SQL_SCHEMA_NOTE}") from None
        finally:
            con.set_authorizer(None)
            con.set_progress_handler(None, 0)
        _reject_row_count_ranking(text, columns, rows)
        shown = rows[:SQL_MAX_ROWS]
        out = [[_round(v) if isinstance(v, float) else (v[:200] if isinstance(v, str) else v) for v in row] for row in shown]
        return {"sql": text, "sutunlar": columns, "satirlar": out, "satir_sayisi": len(shown),
                "kisaltildi": len(rows) > SQL_MAX_ROWS,
                "not": "Sonuç doğrudan veritabanından okunmuştur; sezon ve lig filtrelerini yanıtta belirt."}

    def dataset_overview(self):
        counts = self.con.execute("SELECT season, COUNT(*) AS n FROM players GROUP BY season ORDER BY season").fetchall()
        return {"veri_surumu": self.dataset_version, "ligler": self.leagues, "guncel_sezon": self.latest,
                "son_tamamlanan_sezon": self.completed, "sezon_profil_sayilari": {r["season"]: r["n"] for r in counts},
                "toplam_profil": sum(r["n"] for r in counts),
                "notlar": ["Güncel sezon devam ediyor; performans sıralamaları için son tamamlanan sezon kullanılır.",
                           "Piyasa değerleri Transfermarkt tarihli kaynak kaydı veya model tahminidir; güncel doğrulanmış fiyat değildir.",
                           "2025/26 için xG, kilit pas, ilerletici pas ve savunma istatistikleri yalnız sezonun ilk yarısından (20 Ocak 2026 öncesi) vardır; 2026/27 için yoktur.",
                           "2025/26 ve 2026/27 için isabetli şut, orta, faul, ofsayt, kart, sahadayken gol ve kaleci alanları tüm sezon kaynağından ek_sezon_istatistikleri içinde verilir.",
                           "Piyasa değeri transfer bedeli veya maaş değildir."]}

    def search_players(self, name=None, club=None, league=None, season=None, position=None, subrole=None, max_age=None,
                       min_age=None, min_minutes=None, max_value_eur=None, min_value_eur=None, foot=None, sort_by="value_eur",
                       order="desc", limit=5):
        season = self._season(season)
        where, params = ["p.season = ?"], [season]
        if name:
            for token in normalize(name).split():
                where.append("(' ' || p.name_norm || ' ') LIKE ?"); params.append(f"% {token}%")
        if club:
            where.append("p.clubs_norm LIKE ?"); params.append(f"%{normalize(club)}%")
        if league:
            where.append("p.league = ?"); params.append(self._league(league))
        position, subrole = _role_arguments(position, subrole)
        if position:
            where.append("p.position = ?"); params.append(position)
        if subrole:
            if subrole not in SUBROLES:
                raise ToolError(f"subrole şunlardan biri olmalı: {', '.join(SUBROLES)}.")
            where.append("p.subrole = ?"); params.append(subrole)
        if foot:
            where.append("p.foot = ?"); params.append({"sol": "left", "sag": "right", "sağ": "right"}.get(str(foot).lower(), str(foot).lower()))
        for value, clause in ((max_age, "p.age <= ?"), (min_age, "p.age >= ?"), (min_minutes, "p.minutes >= ?"),
                              (max_value_eur, "COALESCE(cv.value_eur, p.value_eur) <= ?"), (min_value_eur, "COALESCE(cv.value_eur, p.value_eur) >= ?")):
            if value is not None:
                where.append(clause); params.append(float(value))
        sort_by = sort_by or "value_eur"
        if sort_by not in SORTS:
            raise ToolError(f"sort_by şunlardan biri olmalı: {', '.join(SORTS)}.")
        if sort_by.endswith("per90") and min_minutes is None:
            where.append("p.minutes >= 450")
        direction = "ASC" if str(order).lower() == "asc" else "DESC"
        limit = max(1, min(MAX_LIMIT, int(limit or 5)))
        sql = (f"SELECT p.*, cv.value_eur AS cv_value_eur, cv.value_kind AS cv_value_kind, cv.value_lower_eur AS cv_value_lower_eur, "
               f"cv.value_upper_eur AS cv_value_upper_eur, cv.value_date AS cv_value_date, cv.value_verified_current AS cv_value_verified_current, "
               f"{SORTS[sort_by]} AS sort_value FROM players p LEFT JOIN players cv ON cv.player_id = p.player_id AND cv.season = ? "
               f"WHERE {' AND '.join(where)} AND {SORTS[sort_by]} IS NOT NULL "
               f"GROUP BY p.profile_id ORDER BY sort_value {direction}, p.minutes DESC LIMIT ?")
        rows = self.con.execute(sql, [self.latest, *params, limit]).fetchall()
        total = self.con.execute(f"SELECT COUNT(DISTINCT p.profile_id) FROM players p LEFT JOIN players cv ON cv.player_id = p.player_id AND cv.season = ? "
                                 f"WHERE {' AND '.join(where)}", [self.latest, *params]).fetchone()[0]
        stats = ["minutes", "goals", "assists"]
        if sort_by not in ("value_eur", "age", "minutes", "goals", "assists"):
            stats.append(sort_by)
        results = []
        for row in rows:
            card = _card(row, [s for s in stats if s in row.keys()])
            if sort_by not in card:
                card[sort_by] = _round(row["sort_value"], 3)
            card["piyasa_degeri"] = _value(row, "cv_") if row["cv_value_eur"] is not None else _value(row)
            results.append(card)
        out = {"istatistik_sezonu": season, "filtreye_uyan_profil": total, "siralama": f"{sort_by} {direction.lower()}",
               "sonuclar": results, "not": "piyasa_degeri, varsa güncel sezon (" + self.latest + ") kaydıdır."}
        if name and not results:
            try:
                rows = self._players_by_name(name)
            except ToolError:
                suggestions = [self.display[max(self.name_index[m], key=lambda x: self.career_minutes.get(x, 0))]
                               for m in difflib.get_close_matches(normalize(name), self.all_names, n=3, cutoff=0.72)]
                return {**out, "veritabaninda_yok": True, "mesaj": f"'{name}' adında oyuncu veritabanında yok. Bu oyuncu hakkında bilgi verme.",
                        "benzer_adlar": suggestions}
            out["mesaj"] = "Filtrelerle sonuç çıkmadı; aynı adı taşıyan oyuncuların son kayıtları aşağıdadır. Filtreleri sen eklediysen kaldır."
            out["ad_ile_bulunanlar"] = [self.fact_card(r["player_id"]) for r in rows[:3]]
        return out

    def get_player(self, name=None, player_id=None, season=None):
        pid, candidates = self._resolve(name, player_id)
        if candidates:
            return {"belirsiz": True, "mesaj": "Birden fazla oyuncu eşleşti; player_id ile tekrar çağır.", "adaylar": candidates}
        season = self._season(season, default=None) if season else None
        row = self._profile(pid, season)
        if row is None:
            return {"mesaj": f"Bu oyuncunun {season} sezonunda kaydı yok.", "sezonlar": self._seasons_of(pid)}
        card = _card(row, [s for s in ("minutes", "appearances", "goals", "assists", "expected_goals", "shots", "key_passes",
                                       "progressive_passes", "progressive_carries", "pass_completion_pct", "tackles_won",
                                       "interceptions", "clearances", "saves", "clean_sheets", "goals_against")])
        card = {k: v for k, v in card.items() if v is not None}
        card.update({"dogum_yili": row["birth_year"], "ayak": row["foot"], "sozlesme_bitis": row["contract_expiration_date"],
                     "sezon_piyasa_degeri": _value(row), "guncel_piyasa_degeri": self._current_value(pid),
                     "kayitli_sezonlar": self._seasons_of(pid)})
        if row["minutes"]:
            card["90_dk_basina"] = {k: round(row[k] * 90 / row["minutes"], 2) for k in ("goals", "assists", "expected_goals", "key_passes", "tackles_won", "interceptions")
                                     if row[k] is not None and row["minutes"] >= 450}
        half = _first_half(row)
        if half:
            card["ilk_yari_gelismis_istatistikler"] = half
        extras = _extras(row)
        if extras:
            card["ek_sezon_istatistikleri"] = extras
        return card

    def _seasons_of(self, pid):
        return [r[0] for r in self.con.execute("SELECT DISTINCT season FROM players WHERE player_id = ? ORDER BY season", [pid])]

    def player_history(self, name=None, player_id=None):
        pid, candidates = self._resolve(name, player_id)
        if candidates:
            return {"belirsiz": True, "mesaj": "Birden fazla oyuncu eşleşti; player_id ile tekrar çağır.", "adaylar": candidates}
        rows = self.con.execute("SELECT * FROM players WHERE player_id = ? ORDER BY season", [pid]).fetchall()
        history = []
        for row in rows:
            item = {"sezon": row["season"], "lig": row["league"], "kulup": row["clubs"], "dakika": _round(row["minutes"]),
                    "mac": _round(row["appearances"]), "gol": _round(row["goals"]), "asist": _round(row["assists"])}
            if row["expected_goals"] is not None:
                item["xg"] = _round(row["expected_goals"])
            value = _value(row)
            if value:
                item["piyasa_degeri_eur"] = value["eur"]
                item["deger_turu"] = value["turu"]
            history.append(item)
        return {"oyuncu": rows[0]["player_name"], "player_id": pid, "dogum_yili": rows[0]["birth_year"], "sezonlar": history,
                "not": f"{self.latest} sezonu devam ediyor; değerleri kısmi sezondur."}

    def compare_players(self, names, season=None):
        if not isinstance(names, list) or not 2 <= len(names) <= 3:
            raise ToolError("names 2 veya 3 oyuncu adından oluşan bir liste olmalı.")
        season = self._season(season)
        out = []
        for name in names:
            pid, candidates = self._resolve(name)
            if candidates:
                out.append({"aranan": name, "belirsiz": True, "adaylar": candidates[:4]}); continue
            row = self._profile(pid, season)
            if row is None:
                out.append({"aranan": name, "mesaj": f"{season} sezonunda kaydı yok.", "kayitli_sezonlar": self._seasons_of(pid)}); continue
            card = _card(row, ("minutes", "appearances", "goals", "assists", "expected_goals", "key_passes", "progressive_passes", "tackles_won", "interceptions"))
            if row["minutes"] and row["minutes"] >= 450:
                card["gol_asist_90"] = round((row["goals"] + row["assists"]) * 90 / row["minutes"], 2)
            card["guncel_piyasa_degeri"] = self._current_value(pid)
            half = _first_half(row)
            if half:
                card["ilk_yari_gelismis_istatistikler"] = half
            extras = _extras(row)
            if extras:
                card["ek_sezon_istatistikleri"] = extras
            out.append({k: v for k, v in card.items() if v is not None})
        result = {"sezon": season, "oyuncular": out}
        comparison = compare_metrics(out)
        if comparison:
            # Ready-made ordering per metric: small models misread which of two numbers is larger.
            result["karsilastirma"] = comparison
        return result

    def similar_players(self, name=None, player_id=None, season=None, same_league=False, max_value_eur=None, limit=5):
        style_seasons = [r[0] for r in self.con.execute("SELECT DISTINCT season FROM style ORDER BY season")]
        pid, candidates = self._resolve(name, player_id)
        if candidates:
            return {"belirsiz": True, "mesaj": "Birden fazla oyuncu eşleşti; player_id ile tekrar çağır.", "adaylar": candidates}
        requested = self._season(season) if season else None
        note = None
        if requested and requested not in style_seasons:
            note = (f"Tarz modeli {requested} sezonunu kapsamıyor ({style_seasons[0]}–{style_seasons[-1]}); "
                    "oyuncunun model kapsamındaki en son sezonu kullanıldı.")
            requested = None
        if requested:
            season = requested
        else:  # most recent season of this player covered by the style model
            row = self.con.execute("SELECT p.season FROM players p JOIN style s ON s.profile_id = p.profile_id WHERE p.player_id = ? "
                                   "ORDER BY p.season DESC LIMIT 1", [pid]).fetchone()
            if row is None:
                return {"mesaj": "Bu oyuncu için tarz modeli profili yok (model en az dakika eşiğini geçen saha oyuncularını "
                                 f"ve {style_seasons[0]}–{style_seasons[-1]} sezonlarını kapsar)."}
            season = row[0]
        if season not in style_seasons:
            return {"mesaj": f"Tarz/benzerlik modeli yalnız {style_seasons[0]}–{style_seasons[-1]} sezonlarını kapsar; {season} için henüz yok."}
        target = self.con.execute("SELECT p.*, s.family, s.cluster, s.z FROM players p JOIN style s ON s.profile_id = p.profile_id "
                                  "WHERE p.player_id = ? AND p.season = ? ORDER BY p.minutes DESC LIMIT 1", [pid, season]).fetchone()
        if target is None:
            return {"mesaj": f"Oyuncunun {season} sezonunda tarz profili yok (dakika eşiği veya kaleci olabilir)."}
        z = json.loads(target["z"])
        pool = self.con.execute("SELECT p.*, s.cluster, s.z FROM players p JOIN style s ON s.profile_id = p.profile_id "
                                "WHERE s.season = ? AND s.family = ? AND p.player_id != ?", [season, target["family"], pid]).fetchall()
        ranked = []
        for row in pool:
            if same_league and row["league"] != target["league"]:
                continue
            if max_value_eur is not None and (row["value_eur"] is None or row["value_eur"] > float(max_value_eur)):
                continue
            distance = math.dist(z, json.loads(row["z"]))
            ranked.append((distance, row))
        ranked.sort(key=lambda item: item[0])
        limit = max(1, min(MAX_LIMIT, int(limit or 5)))
        return {"not": note, "hedef": _card(target), "sezon": season, "yontem": f"Aynı sezon ve mevki ailesinde Öklid mesafesi; {STYLE_FEATURES_NOTE}.",
                "benzerler": [{**_card(row), "mesafe": round(d, 3), "ayni_profil_kumesi": row["cluster"] == target["cluster"],
                               "sezon_piyasa_degeri": _value(row)} for d, row in ranked[:limit]],
                "uyari": "Benzerlik istatistiksel tarz yakınlığıdır; transfer başarısı veya taktik uyum garantisi değildir."}

    def build_squad(self, budget_million_eur=100, formation="4-3-3", gamma=2, league=None, minimum_minutes=900, style="dengeli", chemistry=0):
        if self.current_pool is None:
            raise ToolError("Güncel kadro havuzu yok. scripts/build_current_squad_pool.py çalıştırılmalı.")
        from football_dss import squad_current
        try:
            budget = float(budget_million_eur)
        except (TypeError, ValueError):
            raise ToolError("budget_million_eur sayı olmalı (milyon EUR).") from None
        payload = {"mode": "current", "budget_eur": int(round(budget * 1_000_000)), "formation": formation or "4-3-3",
                   "gamma": int(gamma if gamma is not None else 2), "league": self._league(league) or "", "minimum_minutes": int(minimum_minutes or 900),
                   "style": style or "dengeli", "chemistry": float(chemistry or 0)}
        try:
            result = squad_current.scenario(self.current_pool, payload)
        except ValueError as error:
            raise ToolError(str(error)) from None
        robust = result["robust"]
        if not robust.get("selected"):
            return {"durum": robust.get("status"), "mesaj": robust.get("message"), "parametreler": result["parameters"]}
        squad = [{"pozisyon": item["slot_tr"], "oyuncu": item["player_name"], "kulup": ", ".join(item.get("clubs") or []), "lig": item.get("league"),
                  "yas": item.get("age"), "tercih_puani": round(item.get("score", 0), 1), "maliyet_eur": item.get("cost_eur"),
                  "ust_sinir_eur": item.get("upper_eur")} for item in robust["selected"]]
        out = {"sezon": result["season"], "karar_tarihi": result["decision_date"], "parametreler": result["parameters"],
               "aday_oyuncu": result["candidate_players"], "kadro": squad,
               "toplam_tahmini_maliyet_eur": robust.get("nominal_cost_eur"), "en_kotu_durum_maliyeti_eur": robust.get("worst_case_cost_eur"),
               "toplam_tercih_puani": round(robust.get("total_score") or 0, 1), "cozucu_durumu": robust.get("message"),
               "oyun_plani": result.get("style_label"), "kimya_endeksi": robust.get("chemistry_index"),
               "kimya_baglari": [{"oyuncular": x["a"] + " – " + x["b"], "neden": ", ".join(x["reasons"])} for x in (robust.get("chemistry_pairs") or [])[:6]],
               "aciklama": "Robust (Bertsimas–Sim) model: en fazla Γ oyuncunun maliyeti konformal üst sınıra çıksa da kadro bütçe içinde kalır. "
                           "Tercih puanı aynı alt roldeki 2025/26 yüzdeliklerinden insan ağırlıklı bir referanstır."}
        if result.get("comparison"):
            out["nominal_kiyas"] = {"puan_kaybi_yuzde": round(result["comparison"]["score_loss_pct"], 2),
                                    "ortak_oyuncu_orani_jaccard": round(result["comparison"]["jaccard"], 3)}
        return out

    def research_findings(self, topic="value_model"):
        topics = {"value_model": "değer modeli", "conformal": "konformal aralıklar", "subroles": "alt rol sınıflandırması", "robust": "robust kadro"}
        if topic not in topics:
            raise ToolError(f"topic şunlardan biri olmalı: {', '.join(topics)}.")
        data = self.research.get(topic)
        if data is None:
            return {"mesaj": "Bu konu için kayıtlı deney özeti yok."}
        out = {"konu": topics[topic], "ozet": _shrink(data)}
        if topic == "value_model" and data.get("model_mae_eur") and data.get("persistence_mae_eur"):
            model, reference = data["model_mae_eur"], data["persistence_mae_eur"]
            out["hazir_hesap"] = {"model_mae_mn_eur": round(model / 1e6, 2), "fiyati_sabit_tutma_mae_mn_eur": round(reference / 1e6, 2),
                                  "hata_azalmasi_yuzde": round(100 * (reference - model) / reference, 1),
                                  "fark_mn_eur": round((reference - model) / 1e6, 2), "gozlem": data.get("rows")}
        return out

    # ------------------------------------------------------------------ dispatch
    def call(self, name, arguments):
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            raise ToolError(f"Bilinmeyen araç: {name}")
        if not isinstance(arguments, dict):
            raise ToolError("Araç argümanları bir nesne olmalı.")
        allowed = set(TOOL_PARAMS[name])
        clean = {k: v for k, v in arguments.items() if k in allowed and v not in (None, "")}
        return getattr(self, handler)(**clean)


def _shrink(value, depth=0):
    """Trim long lists/dicts of an experiment summary so it fits a small model's context."""
    if isinstance(value, dict):
        items = list(value.items())[:14]
        return {k: _shrink(v, depth + 1) for k, v in items}
    if isinstance(value, list):
        return [_shrink(v, depth + 1) for v in value[:6]]
    if isinstance(value, float):
        return round(value, 4)
    return value


def _fn(name, description, properties, required=()):
    return {"type": "function", "function": {"name": name, "description": description,
                                             "parameters": {"type": "object", "properties": properties, "required": list(required)}}}


_SEASON = {"type": "string", "description": "Sezon, ör. '2025/2026'. Boş bırakılırsa son tamamlanan sezon."}
TOOL_SCHEMAS = [
    _fn("dataset_overview", "Veri kapsamı: sezonlar, ligler, profil sayıları ve değerlerin anlamı.", {}),
    _fn("search_players", "Filtrelere göre oyuncu arar ve sıralar (ör. 'Premier League'de 23 yaş altı en çok gol atan forvetler', "
        "'20 milyon EUR altı stoperler').",
        {"name": {"type": "string"}, "club": {"type": "string"}, "league": {"type": "string", "description": "Premier League, La Liga, Serie A, Bundesliga veya Ligue 1"},
         "season": _SEASON, "position": {"type": "string", "enum": list(POSITIONS), "description": "GK kaleci, DF defans, MF orta saha, FW forvet"},
         "subrole": {"type": "string", "enum": list(SUBROLES), "description": "CB stoper, FB bek, DM 6, CM 8, AM 10, W kanat, ST santrfor"},
         "max_age": {"type": "integer"}, "min_age": {"type": "integer"}, "min_minutes": {"type": "integer"},
         "max_value_eur": {"type": "number", "description": "Güncel piyasa değeri üst sınırı, EUR (20 milyon = 20000000)"},
         "min_value_eur": {"type": "number"}, "foot": {"type": "string", "enum": ["left", "right", "both"]},
         "sort_by": {"type": "string", "enum": list(SORTS)}, "order": {"type": "string", "enum": ["desc", "asc"]},
         "limit": {"type": "integer", "description": "En fazla 10"}}),
    _fn("get_player", "Tek oyuncunun sezon profili: istatistikler, 90 dk başına oranlar, isabetli şut/orta/faul/kart/kaleci gibi ek sezon istatistikleri, sezon ve güncel piyasa değeri, sözleşme.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}, "season": {"type": "string", "description": "Boşsa oyuncunun en son sezonu"}}),
    _fn("player_history", "Oyuncunun tüm sezonlardaki gelişimi: kulüp, dakika, gol, asist, xG, piyasa değeri.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}}),
    _fn("compare_players", "2 veya 3 oyuncuyu aynı sezonda yan yana karşılaştırır.",
        {"names": {"type": "array", "items": {"type": "string"}}, "season": _SEASON}, required=("names",)),
    _fn("similar_players", "Tarz modeline göre bir oyuncuya en çok benzeyen oyuncular (alternatif aday bulma). 2017/18–2024/25 sezonlarını kapsar.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}, "season": {"type": "string"},
         "same_league": {"type": "boolean"}, "max_value_eur": {"type": "number"}, "limit": {"type": "integer"}}),
    _fn("build_squad", "Güncel sezon (2026/27) için bütçe ve dizilişe göre en iyi ilk 11'i robust optimizasyonla kurar. Oyun planı (style) ve takım kimyası ağırlığı (chemistry) seçilebilir.",
        {"budget_million_eur": {"type": "number", "description": "Bütçe, milyon EUR"},
         "formation": {"type": "string", "enum": ["4-3-3", "4-2-3-1", "4-4-2", "3-5-2"]},
         "gamma": {"type": "integer", "enum": [0, 1, 2, 3, 5, 11], "description": "Belirsizlik bütçesi; 2 önerilen, 0 nominal"},
         "league": {"type": "string"}, "minimum_minutes": {"type": "integer", "enum": [900, 1800, 2700]},
         "style": {"type": "string", "enum": ["dengeli", "pres", "sahiplik", "kontra", "kanat", "blok"],
                   "description": "Oyun planı: dengeli, pres (yüksek pres), sahiplik (topa sahip olma), kontra (hızlı hücum), kanat (kanat ve orta), blok (savunma bloğu / direkt)"},
         "chemistry": {"type": "number", "enum": [0, 0.1, 0.2, 0.3], "description": "Takım kimyası ağırlığı; uyumlu kadro istenirse 0.2"}}),
    _fn("sql_query", "Hazır araçların karşılamadığı sayım, gruplama, ortalama veya sıralama soruları için veritabanında tek bir salt okunur "
        "SQLite SELECT sorgusu çalıştırır (en fazla 50 satır). " + SQL_SCHEMA_NOTE,
        {"sql": {"type": "string", "description": "Tek bir SELECT sorgusu; ör. SELECT league, COUNT(*) FROM players WHERE season = '2024/2025' AND nation = 'ARG' GROUP BY league"}},
        required=("sql",)),
    _fn("research_findings", "Tezin kayıtlı deney sonuçları (MAE, kapsama oranı, F1, bütçe aşımı vb.).",
        {"topic": {"type": "string", "enum": ["value_model", "conformal", "subroles", "robust"]}}, required=("topic",)),
]
TOOL_HANDLERS = {schema["function"]["name"]: schema["function"]["name"] for schema in TOOL_SCHEMAS}
TOOL_PARAMS = {schema["function"]["name"]: tuple(schema["function"]["parameters"]["properties"]) for schema in TOOL_SCHEMAS}
