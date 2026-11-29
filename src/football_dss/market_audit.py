"""Audit a pinned Kaggle snapshot against historical and current identity cohorts.

This module prepares a refresh queue, not a current-price optimizer pool.
Club rows remain separate; no missing performance features are imputed.
"""
from collections import Counter
import csv
from datetime import date
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import zipfile

from .player_seasons import normalized_name, numeric, stable_id
from .valuations import digest, match_identity, name_birth_index, select_valuations, write_json


MATCHED = "unique_exact_name_birth_year"


def table_rows(root, snapshot, name):
    item = next(file for file in snapshot["files"] if file["name"] == name)
    path = root / item["path"]
    if digest(path) != item["sha256"]:
        raise ValueError("Kaggle download checksum mismatch")
    payload = path.read_bytes()
    if item["compression"] == "zip":
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = [member for member in archive.infolist() if Path(member.filename).name == name]
            if len(members) != 1 or members[0].file_size > 200_000_000:
                raise ValueError("Unexpected Kaggle archive structure")
            payload = archive.read(members[0])
    elif item["compression"] == "gzip":
        payload = gzip.decompress(payload)
    elif item["compression"] != "plain":
        raise ValueError("Unsupported Kaggle compression")
    if hashlib.sha256(payload).hexdigest() != item["csv_sha256"]:
        raise ValueError("Kaggle CSV checksum mismatch")
    yield from csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))


def current_identities(rows, season_start):
    """Return source club rows and conservative keys without merging missing births."""
    records, identities, seen_stints = [], {}, set()
    for line, row in enumerate(rows, 2):
        name = row["Player"].strip()
        if not name:
            raise ValueError("Current identity row has no name")
        raw_birth = numeric(row.get("Born"))
        birth = int(raw_birth) if raw_birth is not None and float(raw_birth).is_integer() and 1900 <= raw_birth <= season_start else None
        minutes = numeric(row["Min"])
        if minutes is None or minutes < 0 or not float(minutes).is_integer():
            raise ValueError("Invalid current minutes")
        club, league = row["Squad"].strip(), row["Comp"].strip()
        if not club or not league or club.casefold() == "tot" or "squad" in club.casefold():
            raise ValueError("Unresolved aggregate or missing club/league")
        record_id = stable_id("current_r_", [season_start, line])
        identity = stable_id("p_", [normalized_name(name), birth]) if birth is not None else stable_id("unlinked_", [record_id])
        stint_key = (identity, club, league)
        if stint_key in seen_stints:
            raise ValueError("Duplicate current identity/club/league row requires review")
        seen_stints.add(stint_key)
        record = {"source_line": line, "record_id": record_id, "player_id": identity,
                  "player_name": name, "birth_year": birth,
                  "identity_status": "provisional_name_birth" if birth is not None else "unlinked_missing_birth",
                  "club_reported": club, "league_reported": league, "position_reported": row["Pos"],
                  "minutes": int(minutes)}
        records.append(record)
        if identity not in identities:
            identities[identity] = {key: record[key] for key in ("player_id", "player_name", "birth_year", "identity_status")}
            identities[identity]["observed_club_stints"] = []
        identities[identity]["observed_club_stints"].append({key: record[key] for key in ("source_line", "club_reported", "league_reported", "position_reported", "minutes")})
    return records, list(identities.values())


def archive_value(link, latest, decision_date):
    """An archival latest value never becomes a verified current value by age alone."""
    valuation = latest.get(link.get("transfermarkt_id")) if link["status"] == MATCHED else None
    result = {"archive_value_eur": None, "archive_valuation_date": None, "archive_value_age_days": None,
              "archive_value_status": "identity_unresolved", "current_value_eur": None,
              "current_value_verified": False, "price_refresh_status": "requires_identity_review"}
    if link["status"] != MATCHED:
        return result
    result.update(archive_value_status="no_past_valuation", price_refresh_status="requires_live_source_check")
    if valuation is None:
        return result
    age = (date.fromisoformat(decision_date) - date.fromisoformat(valuation["date"])).days
    if age < 0:
        raise ValueError("Future value in audit")
    result.update(archive_valuation_date=valuation["date"], archive_value_age_days=age)
    if valuation["conflict"]:
        result["archive_value_status"] = "conflicting_latest_valuation"
    elif not valuation["value_eur"] or valuation["value_eur"] <= 0:
        result["archive_value_status"] = "missing_or_zero_latest_valuation"
    else:
        result.update(archive_value_status="positive_archival_value", archive_value_eur=valuation["value_eur"])
    return result


def cohort_coverage(rows, index, latest, decision_date):
    links = [{**match_identity(row, index)} for row in rows]
    return {"denominator": len(rows), "identity_statuses": dict(Counter(link["status"] for link in links)),
            "exact_link_percent": round(100 * sum(link["status"] == MATCHED for link in links) / len(rows), 2) if rows else 0,
            "archive_value_statuses": dict(Counter(archive_value(link, latest, decision_date)["archive_value_status"] for link in links)),
            "verified_current_values": 0}


def safe_csv_value(value):
    text = str(value) if value is not None else ""
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def build_market_audit(root):
    config_path = root / "config/kaggle_market_audit.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    snapshot_path = root / config["market_snapshot"]
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if snapshot["version"] != config["expected_market_version"]:
        raise ValueError("New Kaggle release needs a fresh audit configuration")
    if digest(root / snapshot["metadata_path"]) != snapshot["metadata_sha256"]:
        raise ValueError("Metadata checksum mismatch")
    players = list(table_rows(root, snapshot, "players.csv"))
    index = name_birth_index(players)
    valuation_summary = {"rows": 0, "minimum_date": None, "maximum_date": None, "rows_after_decision_date": 0}
    def tracked_values():
        for row in table_rows(root, snapshot, "player_valuations.csv"):
            when = date.fromisoformat(row["date"][:10]).isoformat()
            valuation_summary["rows"] += 1
            valuation_summary["minimum_date"] = min(valuation_summary["minimum_date"] or when, when)
            valuation_summary["maximum_date"] = max(valuation_summary["maximum_date"] or when, when)
            valuation_summary["rows_after_decision_date"] += when > config["decision_date"]
            yield row
    latest = select_valuations(tracked_values(), config["decision_date"])
    valuation_summary["unique_players_with_past_value_record"] = len(latest)
    previous_lock_path = root / "config/transfermarkt_sources.json"
    previous_lock = json.loads(previous_lock_path.read_text(encoding="utf-8"))
    comparisons = []
    for file in snapshot["files"]:
        prior = next(item for item in previous_lock["files"] if item["name"] == file["name"] + ".gz")
        # Validate the stored R2 file as well as comparing its declared CSV digest.
        if digest(root / prior["path"]) != prior["sha256"]:
            raise ValueError("Prior source archive checksum mismatch")
        prior_csv_digest = hashlib.sha256(gzip.decompress((root / prior["path"]).read_bytes())).hexdigest()
        comparisons.append({"name": file["name"], "kaggle_csv_sha256": file["csv_sha256"],
                            "r2_csv_sha256": prior_csv_digest, "byte_identical_uncompressed": file["csv_sha256"] == prior_csv_digest})
    statistics_review_path = root / config["current_statistics_review"]
    statistics_review = json.loads(statistics_review_path.read_text(encoding="utf-8"))["current_statistics"]
    statistics_path = root / statistics_review["archive"]
    if digest(statistics_path) != statistics_review["archive_sha256"]:
        raise ValueError("Current statistics checksum mismatch")
    with zipfile.ZipFile(statistics_path) as archive:
        content = archive.read(config["current_statistics_member"]).decode("utf-8-sig")
    current_rows, current_keys = current_identities(csv.DictReader(io.StringIO(content)), config["season_start"])
    quality_path = root / "reports/player_seasons_quality.json"
    quality = json.loads(quality_path.read_text(encoding="utf-8"))
    database = root / "data/processed/football.sqlite"
    if digest(database) != quality["output_sha256"]["football.sqlite"]:
        raise ValueError("Historical database differs from audited snapshot")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        historical_rows = [dict(row) for row in connection.execute("SELECT player_id,player_name,birth_year,identity_status,season,minutes,core_quality_ok FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    historical_keys = list({row["player_id"]: row for row in historical_rows}.values())
    threshold = config["minimum_minutes_per_club_record"]
    current_600_rows = [row for row in current_rows if row["minutes"] >= threshold]
    current_600_ids = {row["player_id"] for row in current_600_rows}
    current_600_keys = [row for row in current_keys if row["player_id"] in current_600_ids]
    historical_latest = [row for row in historical_rows if row["season"] == "2024/2025"]
    historical_600 = [row for row in historical_latest if row["core_quality_ok"] and row["minutes"] >= threshold]
    cohorts = {"historical_2017_2025_unique_keys": historical_keys,
               "historical_2024_2025_league_profiles": historical_latest,
               "historical_2024_2025_600_minute_quality_league_profiles": historical_600,
               "current_2026_2027_club_records": current_rows, "current_2026_2027_provisional_keys": current_keys,
               "current_2026_2027_600_minute_club_records": current_600_rows,
               "current_2026_2027_keys_with_a_600_minute_club_record": current_600_keys}
    coverage = {name: cohort_coverage(rows, index, latest, config["decision_date"]) for name, rows in cohorts.items()}
    mapped = []
    for row in current_keys:
        link = match_identity(row, index)
        mapped.append({**row, **link, **archive_value(link, latest, config["decision_date"])})
    date_counts = Counter(row["archive_valuation_date"] for row in mapped if row["archive_value_status"] == "positive_archival_value")
    positive = [row for row in mapped if row["archive_value_status"] == "positive_archival_value"]
    age_bins = {"0_to_90_days": 0, "91_to_180_days": 0, "181_to_365_days": 0, "over_365_days": 0}
    for row in positive:
        age = row["archive_value_age_days"]
        key = "0_to_90_days" if age <= 90 else "91_to_180_days" if age <= 180 else "181_to_365_days" if age <= 365 else "over_365_days"
        age_bins[key] += 1
    preservation_paths = ("config/transfermarkt_sources.json", "config/squad_experiment.json", "data/processed/football.sqlite", "apps/web/saha-analitik/dist/data/squad_pool.json")
    provenance = {"audit_config_sha256": digest(config_path), "audit_code_sha256": digest(Path(__file__)),
                  "market_snapshot_sha256": digest(snapshot_path), "current_statistics_review_sha256": digest(statistics_review_path),
                  "current_statistics_archive_sha256": digest(statistics_path),
                  "preserved_artifacts_sha256": {name: digest(root / name) for name in preservation_paths}}
    report = {"schema_version": "kaggle-market-audit-v1", "decision_date": config["decision_date"],
              "source": {"url": "https://www.kaggle.com/datasets/davidcariboo/player-scores", "version": snapshot["version"],
                         "checked_at_utc": snapshot["checked_at_utc"], "last_updated": snapshot["last_updated"],
                         "players": len(players), "maximum_last_season": max(int(row["last_season"]) for row in players if row["last_season"]),
                         "valuation_table": valuation_summary, "license_declared": snapshot["license"], "comparison_with_prior_r2": comparisons},
              "current_statistics": {"season": "2026/2027", "version": statistics_review["currentVersionNumber"],
                                     "last_updated": statistics_review["lastUpdated"], "csv_member": config["current_statistics_member"],
                                     "source_rows": len(current_rows), "provisional_keys": len(current_keys),
                                     "multiple_club_keys": sum(len(row["observed_club_stints"]) > 1 for row in current_keys),
                                     "total_source_minutes": sum(row["minutes"] for row in current_rows)},
              "coverage": coverage, "current_positive_archival_value_age_bins": age_bins,
              "current_positive_archival_value_date_range": {"minimum": min(date_counts, default=None), "maximum": max(date_counts, default=None)},
              "readiness": {"usable_for_historical_valuation_research": True, "usable_for_conservative_identity_links": True,
                            "usable_as_verified_current_market_values": False, "usable_as_current_club_roster": False,
                            "current_price_optimizer_ready": False, "verified_current_values": 0,
                            "reason": "Updates paused; valuations stop on 2026-06-12 and players.last_season stops at 2025. An unchanged price is possible but cannot be verified as current from this source."},
              "identity_policy": config["identity_policy"], "provenance": provenance}
    map_payload = {"schema_version": "current-identity-readiness-v1", "season": "2026/2027", "as_of": config["decision_date"],
                   "readiness": report["readiness"], "provenance": provenance, "players": mapped}
    write_json(root / "data/processed/current_player_identity_map.json", map_payload)
    report_path = root / "reports/kaggle_player_scores_audit.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    fields = ("player_id", "player_name", "birth_year", "status", "transfermarkt_id", "source_url", "archive_value_eur", "archive_valuation_date", "archive_value_age_days", "archive_value_status", "current_value_verified", "price_refresh_status", "candidate_ids", "observed_club_stints")
    with (root / "reports/current_market_refresh_queue.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in mapped:
            writer.writerow({key: safe_csv_value(json.dumps(row.get(key), ensure_ascii=False) if isinstance(row.get(key), (list, dict)) else row.get(key)) for key in fields})
    render_report(root, report)
    for name, expected in provenance["preserved_artifacts_sha256"].items():
        if digest(root / name) != expected:
            raise ValueError("Historical artifact changed during the audit")
    return report


def render_report(root, report):
    source, current = report["source"], report["current_statistics"]
    lines = ["# Kaggle player-scores: güncellik ve oyuncu eşleme denetimi", "", f"Denetim tarihi: {report['decision_date']}. Kaynak Kaggle sürümü: {source['version']}.", "",
             "## Sonuç", "", "Bu sürüm kimlik bağlantısı ve geçmiş piyasa değeri araştırması için kullanılabilir. Ekim 2026 güncel fiyat kaynağı olarak uygun değildir. Eski bir fiyatın hâlâ geçerli olması mümkündür; ancak bu arşiv bunu doğrulamaz.", "",
             f"- Kaggle yayın/metadata güncellemesi: {source['last_updated']}.",
             f"- İndirilen players.csv: {source['players']:,} oyuncu; en büyük last_season: {source['maximum_last_season']}.",
             f"- İndirilen player_valuations.csv: {source['valuation_table']['rows']:,} kayıt; gerçek değer tarihleri {source['valuation_table']['minimum_date']}–{source['valuation_table']['maximum_date']}.",
             "- Her iki CSV'nin açılmış içeriği önceki R2 dağıtımıyla SHA-256 üzerinden birebir karşılaştırıldı. Sonuç: " + str(all(item["byte_identical_uncompressed"] for item in source["comparison_with_prior_r2"])) + ".", "",
             "[Kaggle veri seti](https://www.kaggle.com/datasets/davidcariboo/player-scores) · [Hazırlayıcının güncellemelerin durduğunu açıklayan duyurusu](https://github.com/dcaribou/transfermarkt-datasets/discussions/383)", "",
             "## Bizim oyuncularla eşleşme", "", "Paydalar farklıdır: bir oyuncu birden çok kulüp veya lig kaydına sahip olabilir. Geçici kimlikler ad/doğum yılı anahtarlarıdır; bağımsız doğrulanmış kişi kimlikleri değildir. Eksik doğum yılları birleştirilmez. Aksan silme veya yaklaşık ad eşlemesiyle otomatik bağlantı yapılmaz.", "",
             "| Grup | Kayıt/anahtar | Tekil tam eşleşme | Oran | Eşleşmeyen | Belirsiz | Doğum yılı eksik |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    labels = {"historical_2017_2025_unique_keys": "2017/18–2024/25 geçici oyuncu anahtarları", "historical_2024_2025_league_profiles": "2024/25 lig profilleri", "historical_2024_2025_600_minute_quality_league_profiles": "2024/25 ≥600 dakika ve kalite koşullu lig profilleri", "current_2026_2027_club_records": "2026/27 kulüp kayıtları", "current_2026_2027_provisional_keys": "2026/27 geçici oyuncu anahtarları", "current_2026_2027_600_minute_club_records": "2026/27 kulüp kaydı ≥600 dakika", "current_2026_2027_keys_with_a_600_minute_club_record": "2026/27 en az bir kulüp kaydı ≥600 dakika olan anahtarlar"}
    for key, cohort in report["coverage"].items():
        counts = cohort["identity_statuses"]
        lines.append(f"| {labels[key]} | {cohort['denominator']} | {counts.get(MATCHED, 0)} | %{cohort['exact_link_percent']} | {counts.get('unmatched_exact', 0)} | {counts.get('ambiguous_exact', 0)} | {counts.get('missing_birth', 0)} |")
    dates = report["current_positive_archival_value_date_range"]
    lines += ["", f"2026/27 kaynak sürümü {current['version']}, güncelleme tarihi {current['last_updated']}. Tam CSV tek başına okundu; light dosyası ikinci bir veri grubu sayılmadı. {current['source_rows']} kulüp kaydı, {current['provisional_keys']} geçici anahtar ve birden çok kulüp kaydı bulunan {current['multiple_club_keys']} anahtar var. Kaynak dakika toplamı {current['total_source_minutes']}; kulüp kayıtları bu denetimde birleştirilmedi, dakika eşiği kulüp kaydına uygulanır. Bu, eski lig bazlı profil eşiğiyle aynı analiz birimi değildir.", "",
              f"2026/27 anahtarlarının pozitif arşiv değeri durumları: `{report['coverage']['current_2026_2027_provisional_keys']['archive_value_statuses']}`. Bu fiyatların tarih aralığı: {dates['minimum']}–{dates['maximum']}. Yaş dağılımı (24 Ekim'e göre gün): `{report['current_positive_archival_value_age_bins']}`. Güncelliği bu kaynakla doğrulanan fiyat sayısı: **0**.", "",
              "## Uygulanan karar ve dosyalar", "",
              "- `data/processed/current_player_identity_map.json`: 2026/27 kimlik bağlantıları, kaynak kulüp gözlemleri, tarihli arşiv değerleri. Her kayıtta current_value_verified=false; current_value_eur=null.",
              "- `reports/current_market_refresh_queue.csv`: kaynak oyuncu bağlantılarıyla fiyat yenileme / kimlik inceleme kuyruğu. Belirsiz adaylar otomatik kabul edilmedi.",
              "- `reports/kaggle_player_scores_audit.json`: paydalar, hash karşılaştırması, kapsam, yaş dağılımı ve kararlar.",
              "- Tarihsel veri tabanı, tarihsel kadro havuzu ve deney yapılandırmaları değiştirilmedi; hash'leri denetim öncesi/sonrası aynı. Yerel sitedeki kadro hâlâ tarihsel prototiptir; güncel geçiş tamamlanmadı.", "",
              "## Devam", "", "1. Eşleşen oyuncu ID'leriyle güncel kaynakta son fiyatı ve kontrol tarihini doğrula; eşleşmeyen/belirsiz kimlikleri ayrı incele. Arşivin current_club alanını 2026/27 kulübü sayma.",
              "2. Güncel sezonun ortak özelliklerine uygun model sürümü kur. Bu kaynak fiyat arşividir; 2026/27 istatistik setindeki eksik xG/pas/ilerletme özelliklerini tamamlamaz.",
              "3. Güncel değer kapsamı ve kulüp üyelikleri denetlenince güncel kadro modunu bağla. Geçmiş veriyi eğitim ve zaman ayrımlı tez deneyleri için sakla.", "",
              "Tekrar üretim (ağ gerekmez): `python scripts/audit_kaggle_market.py`. Canlı sürüm indirme/denetim adımı: `python scripts/fetch_kaggle_market_snapshot.py`; yeni sürüm eski çıktılara sessizce karıştırılmaz.", ""]
    (root / "reports/09_kaggle_player_scores_audit.md").write_text("\n".join(lines), encoding="utf-8")
