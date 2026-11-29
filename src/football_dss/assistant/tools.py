"""Fixed, parameterised tools the chat assistant may call.

Every number the assistant reports must come from one of these functions. The language model
chooses a tool and its arguments; validation happens here, SQL is never composed from model text
except through whitelisted column names and bound parameters.
"""
import json
import math

from .store import normalize

POSITIONS = {"GK": "Kaleci", "DF": "Defans", "MF": "Orta saha", "FW": "Forvet"}
SUBROLES = {"GK": "Kaleci", "CB": "Stoper", "FB": "Bek", "DM": "Ön libero (6)", "CM": "Merkez orta saha (8)",
            "AM": "On numara (10)", "W": "Kanat", "ST": "Santrfor"}
VALUE_KIND_TR = {"dated_source_reference": "tarihli kaynak kaydı (Transfermarkt)", "verified_current_source": "doğrulanmış güncel kaynak",
                 "model_estimate": "model tahmini (v2, CQR aralıklı)", "archival_source": "arşiv kaynak kaydı"}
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


def _card(row, stats=("minutes", "goals", "assists")):
    card = {"oyuncu": row["player_name"], "player_id": row["player_id"], "sezon": row["season"], "lig": row["league"],
            "kulup": row["clubs"], "yas": row["age"], "mevki": POSITIONS.get(row["position"], row["position"]),
            "alt_rol": SUBROLES.get(row["subrole"], row["subrole"])}
    for name in stats:
        card[name] = _round(row[name])
    return card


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
    def dataset_overview(self):
        counts = self.con.execute("SELECT season, COUNT(*) AS n FROM players GROUP BY season ORDER BY season").fetchall()
        return {"veri_surumu": self.dataset_version, "ligler": self.leagues, "guncel_sezon": self.latest,
                "son_tamamlanan_sezon": self.completed, "sezon_profil_sayilari": {r["season"]: r["n"] for r in counts},
                "toplam_profil": sum(r["n"] for r in counts),
                "notlar": ["Güncel sezon devam ediyor; performans sıralamaları için son tamamlanan sezon kullanılır.",
                           "Piyasa değerleri Transfermarkt tarihli kaynak kaydı veya v2 model tahminidir; güncel doğrulanmış fiyat değildir.",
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
        return {"istatistik_sezonu": season, "filtreye_uyan_profil": total, "siralama": f"{sort_by} {direction.lower()}",
                "sonuclar": results, "not": "piyasa_degeri, varsa güncel sezon (" + self.latest + ") kaydıdır."}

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
            out.append({k: v for k, v in card.items() if v is not None})
        return {"sezon": season, "oyuncular": out}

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

    def build_squad(self, budget_million_eur=100, formation="4-3-3", gamma=2, league=None, minimum_minutes=900):
        if self.current_pool is None:
            raise ToolError("Güncel kadro havuzu yok. scripts/build_current_squad_pool.py çalıştırılmalı.")
        from football_dss import squad_current
        try:
            budget = float(budget_million_eur)
        except (TypeError, ValueError):
            raise ToolError("budget_million_eur sayı olmalı (milyon EUR).") from None
        payload = {"mode": "current", "budget_eur": int(round(budget * 1_000_000)), "formation": formation or "4-3-3",
                   "gamma": int(gamma if gamma is not None else 2), "league": self._league(league) or "", "minimum_minutes": int(minimum_minutes or 900)}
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
    _fn("get_player", "Tek oyuncunun sezon profili: istatistikler, 90 dk başına oranlar, sezon ve güncel piyasa değeri, sözleşme.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}, "season": {"type": "string", "description": "Boşsa oyuncunun en son sezonu"}}),
    _fn("player_history", "Oyuncunun tüm sezonlardaki gelişimi: kulüp, dakika, gol, asist, xG, piyasa değeri.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}}),
    _fn("compare_players", "2 veya 3 oyuncuyu aynı sezonda yan yana karşılaştırır.",
        {"names": {"type": "array", "items": {"type": "string"}}, "season": _SEASON}, required=("names",)),
    _fn("similar_players", "Tarz modeline göre bir oyuncuya en çok benzeyen oyuncular (alternatif aday bulma). 2017/18–2024/25 sezonlarını kapsar.",
        {"name": {"type": "string"}, "player_id": {"type": "string"}, "season": {"type": "string"},
         "same_league": {"type": "boolean"}, "max_value_eur": {"type": "number"}, "limit": {"type": "integer"}}),
    _fn("build_squad", "Güncel sezon (2026/27) için bütçe ve dizilişe göre en iyi ilk 11'i robust optimizasyonla kurar.",
        {"budget_million_eur": {"type": "number", "description": "Bütçe, milyon EUR"},
         "formation": {"type": "string", "enum": ["4-3-3", "4-2-3-1", "4-4-2", "3-5-2"]},
         "gamma": {"type": "integer", "enum": [0, 1, 2, 3, 5, 11], "description": "Belirsizlik bütçesi; 2 önerilen, 0 nominal"},
         "league": {"type": "string"}, "minimum_minutes": {"type": "integer", "enum": [900, 1800, 2700]}}),
    _fn("research_findings", "Tezin kayıtlı deney sonuçları (MAE, kapsama oranı, F1, bütçe aşımı vb.).",
        {"topic": {"type": "string", "enum": ["value_model", "conformal", "subroles", "robust"]}}, required=("topic",)),
]
TOOL_HANDLERS = {schema["function"]["name"]: schema["function"]["name"] for schema in TOOL_SCHEMAS}
TOOL_PARAMS = {schema["function"]["name"]: tuple(schema["function"]["parameters"]["properties"]) for schema in TOOL_SCHEMAS}
