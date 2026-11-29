"""Normalize pinned season files without inventing player IDs or missing stats.

Player IDs are local, provisional name/birth-year links. Club stints are kept
as source records; league-season profiles sum counts and recompute rates.
"""

from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import re
import sqlite3
import unicodedata
import zipfile


COUNT_FIELDS = (
    "goals", "assists", "non_penalty_goals", "penalties_scored", "progressive_passes",
    "progressive_carries", "passes_completed", "passes_attempted", "key_passes",
    "passes_final_third", "passes_penalty_area", "tackles", "tackles_won",
    "interceptions", "clearances", "shots", "saves", "goals_against", "clean_sheets",
)
CONTINUOUS_TOTAL_FIELDS = ("expected_goals", "non_penalty_xg")
TOTAL_FIELDS = COUNT_FIELDS + CONTINUOUS_TOTAL_FIELDS
KEEPER_FIELDS = {"saves", "goals_against", "clean_sheets"}
POSITION_ORDER = ("GK", "DF", "MF", "FW")
LEAGUES = {
    "Premier League": "Premier League", "eng Premier League": "Premier League",
    "La Liga": "La Liga", "es La Liga": "La Liga",
    "Serie A": "Serie A", "it Serie A": "Serie A",
    "Ligue 1": "Ligue 1", "fr Ligue 1": "Ligue 1",
    "Bundesliga": "Bundesliga", "de Bundesliga": "Bundesliga",
}
MISSING = {"", "na", "n/a", "nan", "null", "none", "-"}


def normalized_name(value):
    # Preserve accents: fuzzy matches need human/independent-source review.
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def stable_id(prefix, parts):
    value = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return prefix + hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def numeric(value):
    text = str(value).strip() if value is not None else ""
    if text.casefold() in MISSING:
        return None
    result = float(text.replace(",", ""))
    if not math.isfinite(result):
        raise ValueError("Non-finite numeric input")
    return int(result) if result.is_integer() else result


def positions(value):
    result = [part.strip() for part in value.split(",") if part.strip()]
    if not result or any(part not in POSITION_ORDER for part in result):
        raise ValueError(f"Unsupported reported position: {value}")
    return list(dict.fromkeys(result))


def recompute_rates(record):
    minutes = record["minutes"]
    for field in TOTAL_FIELDS:
        value = record[field]
        record[field + "_per90"] = value * 90 / minutes if value is not None and minutes and minutes > 0 else None
    attempts, completed = record["passes_attempted"], record["passes_completed"]
    record["pass_completion_pct"] = 100 * completed / attempts if completed is not None and attempts is not None and attempts > 0 else None


def normalize_record(raw, mapping, source, file_name, line_number, season_start, minimum_minutes):
    record_id = stable_id("r_", [source["id"], file_name, line_number])
    flags = []
    raw_name = raw[mapping["player_name"]].strip()
    if not raw_name:
        raise ValueError("Missing player name")
    raw_birth = numeric(raw.get(mapping["birth_year"]))
    birth = int(raw_birth) if raw_birth is not None and float(raw_birth).is_integer() and 1900 <= raw_birth <= season_start else None
    identity_status = "provisional_name_birth" if birth is not None else "unlinked_missing_birth"
    player_id = stable_id("p_", [normalized_name(raw_name), birth]) if birth is not None else stable_id("unlinked_", [record_id])
    if birth is None:
        flags.append("birth_year_unavailable")
    raw_league = raw[mapping["league"]].strip()
    if raw_league not in LEAGUES:
        raise ValueError(f"Unexpected league: {raw_league}")
    reported_positions = positions(raw[mapping["positions"]])
    record = {
        "record_id": record_id, "player_id": player_id, "identity_status": identity_status,
        "player_name": raw_name, "birth_year": birth,
        "age_reported": numeric(raw.get(mapping["age_reported"])),
        "nation_reported": raw.get(mapping["nation_reported"], "").strip(),
        "season": f"{season_start}/{season_start + 1}", "season_start": season_start,
        "league": LEAGUES[raw_league], "club": raw[mapping["club"]].strip(),
        "position_families": reported_positions, "reported_primary_position": reported_positions[0],
        "source_id": source["id"], "source_file": file_name, "source_line": line_number,
        "minutes": numeric(raw.get(mapping["minutes"])),
        "appearances": numeric(raw.get(mapping["appearances"])),
    }
    if not record["club"]:
        raise ValueError("Missing club")
    if re.search(r"\b\d+\s+(clubs?|squads?)\b", record["club"], re.I):
        flags.append("aggregate_club_row_requires_review")
    if record["minutes"] is None or record["minutes"] <= 0 or not float(record["minutes"]).is_integer():
        flags.append("invalid_minutes")
    if record["appearances"] is None or record["appearances"] <= 0 or not float(record["appearances"]).is_integer():
        flags.append("invalid_appearances")
    if record["minutes"] is not None and record["appearances"] is not None and record["minutes"] > 90 * record["appearances"] + 1:
        flags.append("minutes_exceed_appearance_bound")
    if record["age_reported"] is not None and not 14 <= record["age_reported"] <= 60:
        flags.append("reported_age_requires_review")
    for field in TOTAL_FIELDS:
        value = numeric(raw.get(mapping[field]))
        if field in KEEPER_FIELDS and "GK" not in reported_positions:
            value = None  # Not applicable, including source-filled historical zeroes.
        if value is not None and (value < 0 or (field in COUNT_FIELDS and not float(value).is_integer())):
            flags.append("invalid_" + field)
        record[field] = value
    if all(record[field] is not None for field in ("goals", "non_penalty_goals", "penalties_scored")) and record["goals"] != record["non_penalty_goals"] + record["penalties_scored"]:
        flags.append("goal_components_disagree")
    if record["passes_completed"] is not None and record["passes_attempted"] is not None and record["passes_completed"] > record["passes_attempted"]:
        flags.append("passes_completed_exceed_attempted")
    recompute_rates(record)
    # The historical misleading minute label is accepted only with these checks.
    for column_key, calculated in (("source_goals_per90", "goals_per90"), ("source_assists_per90", "assists_per90")):
        if column_key in mapping:
            observed = numeric(raw.get(mapping[column_key]))
            if observed is not None and record[calculated] is not None and abs(observed - record[calculated]) > 0.015:
                flags.append(column_key + "_disagrees")
    completion = numeric(raw.get(mapping["source_pass_completion_pct"]))
    if completion is not None and record["pass_completion_pct"] is not None and abs(completion - record["pass_completion_pct"]) > 0.15:
        flags.append("pass_completion_disagrees")
    record["quality_flags"] = sorted(set(flags))
    record["core_quality_ok"] = not any(flag not in {"birth_year_unavailable", "reported_age_requires_review"} for flag in flags)
    record["meets_minutes_threshold"] = record["minutes"] is not None and record["minutes"] >= minimum_minutes
    return record


def load_sources(root, config):
    records, source_audit, seen_source_keys = [], [], Counter()
    for source in config["sources"]:
        archive_path = root / source["archive"]
        payload = archive_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != source["archive_sha256"]:
            raise ValueError(f"Archive checksum mismatch: {source['id']}")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            for file_config in source["files"]:
                file_name = file_config["name"]
                raw_bytes = archive.read(file_name)
                if hashlib.sha256(raw_bytes).hexdigest() != file_config["sha256"]:
                    raise ValueError(f"CSV checksum mismatch: {file_name}")
                reader = csv.DictReader(io.StringIO(raw_bytes.decode("utf-8-sig")))
                if len(reader.fieldnames) != len(set(reader.fieldnames)):
                    raise ValueError(f"Duplicate source column labels: {file_name}")
                mapping = config["mappings"][source["mapping"]]
                missing_columns = set(mapping.values()) - set(reader.fieldnames)
                if missing_columns:
                    raise ValueError(f"Missing configured columns: {file_name}: {sorted(missing_columns)}")
                before = len(records)
                for line_number, raw in enumerate(reader, 2):
                    if None in raw or any(value is None for value in raw.values()):
                        raise ValueError(f"Irregular CSV row: {file_name}:{line_number}")
                    if "season" in raw and raw["season"] != f"{file_config['season_start']}-{file_config['season_start'] + 1}":
                        raise ValueError("Season value differs from pinned file identity")
                    record = normalize_record(raw, mapping, source, file_name, line_number, file_config["season_start"], config["minimum_minutes"])
                    key = (record["season"], record["league"], record["player_id"], record["club"])
                    seen_source_keys[key] += 1
                    records.append(record)
                if len(records) - before != file_config["expected_rows"]:
                    raise ValueError(f"Source row count changed: {file_name}")
                source_audit.append({"source_id": source["id"], "file": file_name, "rows": len(records) - before,
                                     "season": f"{file_config['season_start']}/{file_config['season_start'] + 1}",
                                     "sha256": file_config["sha256"]})
    for record in records:
        key = (record["season"], record["league"], record["player_id"], record["club"])
        if seen_source_keys[key] > 1:
            record["quality_flags"].append("duplicate_player_club_season_key")
            record["core_quality_ok"] = False
    return records, source_audit


def aggregate_profiles(records, minimum_minutes):
    groups = defaultdict(list)
    for record in records:
        groups[(record["player_id"], record["season"], record["league"])].append(record)
    profiles = []
    for key, group in sorted(groups.items()):
        first = group[0]
        flags = sorted({flag for row in group for flag in row["quality_flags"]})
        primary_weights = Counter()
        for row in group:
            primary_weights[row["reported_primary_position"]] += row["minutes"] or 0
        ages = {row["age_reported"] for row in group if row["age_reported"] is not None}
        if len(ages) > 1:
            flags.append("reported_age_conflict")
        profile = {
            "profile_id": stable_id("ps_", key), "player_id": first["player_id"],
            "identity_status": first["identity_status"], "player_name": first["player_name"],
            "birth_year": first["birth_year"], "age_reported": next(iter(ages)) if len(ages) == 1 else None,
            "season": first["season"], "season_start": first["season_start"], "league": first["league"],
            "clubs": sorted({row["club"] for row in group}), "source_record_ids": [row["record_id"] for row in group],
            "source_stints": len(group), "nation_labels": sorted({row["nation_reported"] for row in group if row["nation_reported"]}),
            "position_families": [position for position in POSITION_ORDER if any(position in row["position_families"] for row in group)],
            "reported_primary_position": primary_weights.most_common(1)[0][0],
            "quality_flags": flags, "core_quality_ok": all(row["core_quality_ok"] for row in group),
        }
        for field in ("minutes", "appearances") + TOTAL_FIELDS:
            values = [row[field] for row in group]
            # Partial totals must not masquerade as complete observations.
            profile[field] = sum(values) if all(value is not None for value in values) else None
        recompute_rates(profile)
        profile["meets_minutes_threshold"] = profile["minutes"] is not None and profile["minutes"] >= minimum_minutes
        profile["eligible_for_outfield_models"] = (profile["core_quality_ok"] and profile["meets_minutes_threshold"]
                                                   and "GK" not in profile["position_families"])
        profile["eligible_for_temporal_linking"] = (profile["core_quality_ok"] and profile["identity_status"] == "provisional_name_birth")
        profiles.append(profile)
    return profiles


def identity_review(records):
    names = defaultdict(set)
    missing_birth = []
    for row in records:
        if row["birth_year"] is None:
            missing_birth.append({key: row[key] for key in ("record_id", "player_name", "season", "club")})
            continue
        folded = "".join(letter for letter in unicodedata.normalize("NFKD", normalized_name(row["player_name"])) if not unicodedata.combining(letter))
        names[(folded, row["birth_year"])].add(row["player_name"])
    return {"status": "provisional_local_links_not_verified_provider_ids", "missing_birth_records": missing_birth,
            "accent_variants_not_merged": [{"folded_name": name, "birth_year": birth, "labels": sorted(labels)}
                                          for (name, birth), labels in sorted(names.items())
                                          if len({normalized_name(label) for label in labels}) > 1]}


def save_json(path, value, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False,
                               indent=None if compact else 2, separators=(",", ":") if compact else None) + "\n", encoding="utf-8")


def write_database(path, tables, metadata):
    temporary = path.with_suffix(".sqlite.tmp")
    temporary.unlink(missing_ok=True)
    with closing(sqlite3.connect(temporary)) as connection:
        for table, rows in tables.items():
            columns = list(rows[0])
            types = {}
            for column in columns:
                values = [row[column] for row in rows if row[column] is not None]
                if all(isinstance(value, (bool, int)) for value in values):
                    types[column] = "INTEGER"
                elif all(isinstance(value, (bool, int, float)) for value in values):
                    types[column] = "REAL"
                else:
                    types[column] = "TEXT"
            primary = "record_id" if table == "player_club_seasons" else "profile_id"
            definitions = ",".join(f'"{column}" {types[column]}' + (" PRIMARY KEY" if column == primary else "") for column in columns)
            connection.execute(f'CREATE TABLE "{table}" ({definitions})')
            serialized = [tuple(json.dumps(row[column], ensure_ascii=False, separators=(",", ":"))
                                if isinstance(row[column], (list, dict)) else row[column]
                                for column in columns) for row in rows]
            connection.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in columns)})', serialized)
            connection.execute(f'CREATE INDEX "{table}_season_league" ON "{table}" (season,league)')
            connection.execute(f'CREATE INDEX "{table}_player" ON "{table}" (player_id)')
        connection.execute("CREATE TABLE dataset_metadata (key TEXT PRIMARY KEY,value_json TEXT)")
        connection.executemany("INSERT INTO dataset_metadata VALUES (?,?)", [(key, json.dumps(value, ensure_ascii=False)) for key, value in metadata.items()])
        connection.commit()
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Generated database failed SQLite integrity check")
    temporary.replace(path)


def build(root: Path, config_path: Path):
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    mapping_bytes = (root / config["mapping_file"]).read_bytes()
    if hashlib.sha256(mapping_bytes).hexdigest() != config["mapping_sha256"]:
        raise ValueError("Feature mapping checksum changed; review and pin the intentional change")
    config["mappings"] = json.loads(mapping_bytes)
    pipeline_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    records, sources = load_sources(root, config)
    profiles = aggregate_profiles(records, config["minimum_minutes"])
    processed = root / "data/processed"
    reports = root / "reports"
    processed.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    write_database(processed / "football.sqlite", {"player_club_seasons": records, "player_seasons": profiles},
                   {"schema_version": config["schema_version"], "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
                    "pipeline_sha256": pipeline_hash, "sources": sources,
                    "identity_status": "provisional_local_name_birth_links"})
    latest = max(profile["season_start"] for profile in profiles)
    preview_fields = ("profile_id", "player_id", "player_name", "birth_year", "age_reported", "season", "league", "clubs",
                      "position_families", "reported_primary_position", "minutes", "appearances", "goals", "assists",
                      "expected_goals", "goals_per90", "assists_per90", "expected_goals_per90", "progressive_passes_per90",
                      "progressive_carries_per90", "key_passes_per90", "tackles_per90", "interceptions_per90",
                      "pass_completion_pct", "identity_status", "quality_flags", "core_quality_ok", "meets_minutes_threshold")
    save_json(processed / "players_latest.json", {
        "schema_version": config["schema_version"], "season": f"{latest}/{latest + 1}",
        "model_status": "not_trained", "cost_status": "not_joined", "identity_status": "provisional",
        "players": [{key: profile[key] for key in preview_fields} for profile in profiles if profile["season_start"] == latest],
    }, compact=True)
    review = identity_review(records)
    save_json(reports / "identity_review.json", review)
    by_season = []
    for season in sorted({row["season"] for row in records}):
        season_records = [row for row in records if row["season"] == season]
        season_profiles = [row for row in profiles if row["season"] == season]
        by_season.append({"season": season, "source_records": len(season_records), "league_profiles": len(season_profiles),
                          "provisional_player_keys": len({row["player_id"] for row in season_records}),
                          "leagues": dict(sorted(Counter(row["league"] for row in season_records).items())),
                          "outfield_eligible": sum(row["eligible_for_outfield_models"] for row in season_profiles),
                          "meets_minutes_threshold": sum(row["meets_minutes_threshold"] for row in season_profiles),
                          "core_quality_issue_records": sum(not row["core_quality_ok"] for row in season_records),
                          "raw_ratio_check_flags": dict(sorted(Counter(flag for row in season_records for flag in row["quality_flags"] if "disagree" in flag).items())),
                          "missing_totals": {field: sum(row[field] is None for row in season_records) for field in TOTAL_FIELDS}})
    output_hashes = {name: hashlib.sha256((processed / name).read_bytes()).hexdigest()
                     for name in ("football.sqlite", "players_latest.json")}
    audit = {"schema_version": config["schema_version"], "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
             "pipeline_sha256": pipeline_hash,
             "runtime": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version}, "sources": sources,
             "source_records": len(records), "league_season_profiles": len(profiles),
             "minimum_minutes": config["minimum_minutes"], "seasons": by_season,
             "quality_flag_counts": dict(sorted(Counter(flag for row in records for flag in row["quality_flags"]).items())),
             "issues": [{key: row[key] for key in ("record_id", "player_name", "season", "club", "minutes", "appearances", "quality_flags")}
                        for row in records if not row["core_quality_ok"]],
             "output_sha256": output_hashes,
             "identity": {"linked_keys_are_verified": False, "missing_birth_records": len(review["missing_birth_records"]),
                          "accent_variant_groups": len(review["accent_variants_not_merged"])}}
    save_json(reports / "player_seasons_quality.json", audit)
    text = ["# Sekiz sezon veri hazırlama raporu", "",
            "Bu rapor sabit kaynak arşivlerinden hesaplandı. Model eğitimi veya maliyet eşlemesi yapılmadı.", "",
            f"Ham kulüp-sezon kaydı: **{len(records):,}**. Lig bazında birleştirilmiş oyuncu-sezon profili: **{len(profiles):,}**.", "",
            f"Model dakika eşiği: **{config['minimum_minutes']}**. Düşük dakika kayıtları korunur; uygunluk bayrağıyla ayrılır.", "",
            "| Sezon | Kaynak kaydı | Lig-sezon profili | Eşiği sağlayan profil | Saha oyuncusu model adayı | İnceleme gereken kaynak kaydı |",
            "| --- | --- | --- | --- | --- | --- |"]
    for item in by_season:
        text.append(f"| {item['season']} | {item['source_records']} | {item['league_profiles']} | {item['meets_minutes_threshold']} | {item['outfield_eligible']} | {item['core_quality_issue_records']} |")
    text += ["", "## Uygulanan kurallar", "",
             "- Geçmiş arşivdeki Avg Mins per Match alanı toplam dakika olarak eşlendi; kaynak gol/90 ve asist/90 değerleriyle satır bazında tutarlılığı sınandı.",
             "- Toplamlar toplanır; oranlar ve per-90 metrikler toplam dakika/denemelerden yeniden hesaplanır. Eksik parçalı toplamlar sıfır doldurulmaz.",
             "- Kulüp kayıtları korunur. Aynı geçici oyuncu kimliği, lig ve sezon içindeki kulüp kayıtları ayrıca birleştirilir. Farklı ligler ayrı profil kalır.",
             "- Kaleciye ait metriklerin saha oyuncularındaki yapısal sıfırları uygulanamaz olarak boş bırakılır.",
             "- Oyuncu kimlikleri ad/doğum yılıyla kurulmuş geçici bağlantılardır. Aksan farklılıkları otomatik birleştirilmez; eksik doğum yılı kayıtları sezonlar arasında bağlanmaz.",
             "- Geçersiz süre veya hesap tutarsızlığı olan kayıtlar silinmez; incelemeye ayrılır ve model uygunluğu kapatılır.", "",
             "## İnceleme ve sınırlılıklar", "",
             f"Temel kalite sorunu bulunan kaynak kaydı: **{len(audit['issues'])}**. Eksik doğum yılı kaydı: **{audit['identity']['missing_birth_records']}**. Otomatik birleştirilmeyen aksan varyant grubu: **{audit['identity']['accent_variant_groups']}**.", "",
             "Aritmetik kontroller, kaynağın tüm ölçüm tanımlarını veya kimlik doğruluğunu bağımsız olarak kanıtlamaz. Eski arşivde kayıp değerlerin önceden sıfır doldurulmuş olma ihtimali kaynak yeniden denetimi olmadan giderilemez. Mevki granülerliği eski/yeni kaynaklar arasında farklıdır. Sadece GK/DF/MF/FW aileleri kullanılır.", "",
             "## Üretilen dosyalar", "",
             "- data/processed/football.sqlite: player_club_seasons tablosunda kaynağa izlenebilir kulüp kayıtları; player_seasons tablosunda lig-sezon profilleri ve tekrar hesaplanan oranlar. Liste alanları JSON metni olarak tutulur.",
             "- data/processed/players_latest.json: son sezonun web uygulamasına aktarılabilecek verisi; model ve maliyet durumu açık.",
             "- reports/player_seasons_quality.json: kaynak/çıktı hash'leri, sürümler, kapsam ve sorunlar.",
             "- reports/identity_review.json: eksik doğum yılı ve aksan eşleme adayları.", "",
             "## Sıradaki adım", "",
             "Önce inceleme gereken kayıtları ve oyuncu bağlantılarını kontrol et; ardından oyuncu keşif/detay ekranını son sezon JSON verisine bağla. Tahmin için sezon bazında ayrılmış, oyuncu bağlantısı denetlenmiş ayrı deney tablosu kurulacak. Bu çıktı henüz eğitim/test ayrımı veya ekonomik değer tablosu değildir.", ""]
    (reports / "02_player_seasons_quality.md").write_text("\n".join(text), encoding="utf-8")
    return audit
