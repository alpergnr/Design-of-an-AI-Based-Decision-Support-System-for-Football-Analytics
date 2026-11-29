"""Conservative cross-source identity links and dated market-value proxies."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import unicodedata

from .player_seasons import normalized_name


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")


def source_rows(root, lock, name):
    source = next(item for item in lock["files"] if item["name"] == name)
    path = root / source["path"]
    if digest(path) != source["sha256"]:
        raise ValueError("Transfermarkt source checksum mismatch")
    payload = gzip.decompress(path.read_bytes())
    if hashlib.sha256(payload).hexdigest() != source["uncompressed_sha256"]:
        raise ValueError("Uncompressed source checksum mismatch")
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    if reader.fieldnames != source["columns"]:
        raise ValueError("Source columns changed")
    count = 0
    for row in reader:
        count += 1
        yield row
    if count != source["rows"]:
        raise ValueError("Source row count changed")


def birth_year(value):
    try:
        return date.fromisoformat(str(value)[:10]).year
    except ValueError:
        return None


def name_birth_index(players):
    index = defaultdict(list)
    seen = set()
    for player in players:
        identity = int(player["player_id"])
        if identity in seen:
            raise ValueError("Duplicate source player ID")
        seen.add(identity)
        year = birth_year(player.get("date_of_birth", ""))
        if year and player.get("name"):
            index[(normalized_name(player["name"]), year)].append(player)
    return index


def match_identity(player, index):
    if player.get("birth_year") is None or player.get("identity_status") == "unlinked_missing_birth":
        return {"status": "missing_birth", "transfermarkt_id": None}
    matches = index.get((normalized_name(player["player_name"]), int(player["birth_year"])), [])
    if len(matches) != 1:
        return {"status": "ambiguous_exact" if matches else "unmatched_exact", "transfermarkt_id": None,
                "candidate_ids": [int(item["player_id"]) for item in matches]}
    source = matches[0]
    return {"status": "unique_exact_name_birth_year", "transfermarkt_id": int(source["player_id"]),
            "source_name": source["name"], "source_birth_date": source["date_of_birth"][:10],
            "source_url": source.get("url", "")}


def select_valuations(rows, decision_date):
    cutoff = date.fromisoformat(decision_date)
    latest = {}
    for row in rows:
        when = date.fromisoformat(row["date"][:10])
        if when > cutoff:
            continue
        identity = int(row["player_id"])
        raw = row.get("market_value_in_eur", "")
        value = float(raw) if raw else None
        if value is not None and (not math.isfinite(value) or value < 0 or not value.is_integer()):
            raise ValueError("Invalid market value")
        previous = latest.get(identity)
        if previous is None or when.isoformat() > previous["date"]:
            latest[identity] = {"date": when.isoformat(), "value_eur": int(value) if value is not None else None, "conflict": False}
        elif when.isoformat() == previous["date"] and previous["value_eur"] != value:
            previous["conflict"] = True
    return latest


def cost_at_date(valuation, decision_date, maximum_age):
    if valuation is None:
        return None, "no_past_valuation"
    age = (date.fromisoformat(decision_date) - date.fromisoformat(valuation["date"])).days
    if age < 0:
        raise ValueError("Future valuation cannot enter a historical scenario")
    if valuation["conflict"]:
        return None, "conflicting_latest_valuation"
    if not valuation["value_eur"] or valuation["value_eur"] <= 0:
        return None, "missing_or_zero_latest_valuation"
    if age > maximum_age:
        return None, "stale_valuation"
    return {"value_eur": valuation["value_eur"], "valuation_date": valuation["date"], "age_days": age}, "usable"


def reference_value(row, metric):
    value = row.get(metric["field"])
    if value is None or not math.isfinite(value):
        return None
    denominator = metric["denominator"]
    if denominator:
        total = row.get(denominator)
        if total is None or total <= 0:
            return None
        value = value / total * (90 if denominator == "minutes" else 1)
    return value


def build_score_reference(rows, config):
    reference = {}
    for role, metrics in config["score_weights"].items():
        if not math.isclose(sum(metric["weight"] for metric in metrics), 1):
            raise ValueError("Role weights must sum to one")
        training = [row for row in rows if row["season"] in config["score_reference_seasons"] and row["core_quality_ok"]
                    and row["minutes"] >= config["minimum_minutes"] and row["reported_primary_position"] == role]
        reference[role] = []
        for metric in metrics:
            values = sorted(value for row in training if (value := reference_value(row, metric)) is not None)
            if not values:
                raise ValueError("Empty score reference feature")
            reference[role].append(values)
    return reference


def preference_score(row, role, reference, config):
    total, terms = 0, []
    for metric, values in zip(config["score_weights"][role], reference[role], strict=True):
        value = reference_value(row, metric)
        if value is None:
            return None, []
        percentile = (bisect_left(values, value) + bisect_right(values, value)) / (2 * len(values))
        if metric["direction"] == -1:
            percentile = 1 - percentile
        contribution = 100 * metric["weight"] * percentile
        total += contribution
        terms.append({"field": metric["field"], "value": value, "weight": metric["weight"], "direction": metric["direction"],
                      "reference_percentile": percentile, "contribution": contribution})
    return round(total, 7), terms


def build_squad_data(root):
    config_path = root / "config/squad_experiment.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    lock = json.loads((root / "config/transfermarkt_sources.json").read_text(encoding="utf-8"))
    audit = json.loads((root / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
    database = root / "data/processed/football.sqlite"
    if digest(database) != audit["output_sha256"]["football.sqlite"]:
        raise ValueError("Statistics database differs from audited snapshot")
    if max(config["score_reference_seasons"]) >= config["season"]:
        raise ValueError("Score reference must precede the scenario season")
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute("SELECT * FROM player_seasons ORDER BY season,profile_id")]
    finally:
        connection.close()
    index = name_birth_index(source_rows(root, lock, "players.csv.gz"))
    identities = {row["player_id"]: row for row in rows}
    links = {identity: {"player_id": identity, "player_name": row["player_name"], "birth_year": row["birth_year"], **match_identity(row, index)} for identity, row in sorted(identities.items())}
    statuses = Counter(link["status"] for link in links.values())
    valuations = select_valuations(source_rows(root, lock, "player_valuations.csv.gz"), config["decision_date"])
    reference = build_score_reference(rows, config)
    candidates, excluded, costs = [], Counter(), []
    latest = [row for row in rows if row["season"] == config["season"]]
    eligible = [row for row in latest if row["core_quality_ok"] and row["minutes"] >= config["minimum_minutes"]]
    for row in latest:
        if not row["core_quality_ok"] or row["minutes"] < config["minimum_minutes"]:
            excluded["quality_or_minutes"] += 1
            continue
        link = links[row["player_id"]]
        if link["status"] != "unique_exact_name_birth_year":
            excluded[link["status"]] += 1
            continue
        cost, reason = cost_at_date(valuations.get(link["transfermarkt_id"]), config["decision_date"], config["maximum_valuation_age_days"])
        if cost is None:
            excluded[reason] += 1
            continue
        positions = json.loads(row["position_families"])
        scores, score_terms = {}, {}
        for role in positions:
            if role in config["score_weights"]:
                score, terms = preference_score(row, role, reference, config)
                if score is not None:
                    scores[role], score_terms[role] = score, terms
        if not scores:
            excluded["missing_score_features"] += 1
            continue
        candidate = {"profile_id": row["profile_id"], "player_id": row["player_id"], "transfermarkt_id": link["transfermarkt_id"],
                     "player_name": row["player_name"], "season": row["season"], "league": row["league"], "clubs": json.loads(row["clubs"]),
                     "position_families": positions, "minutes": row["minutes"], "age_reported": row["age_reported"],
                     "cost_eur": cost["value_eur"], "valuation_date": cost["valuation_date"], "valuation_age_days": cost["age_days"],
                     "cost_type": config["cost_type"], "identity_method": link["status"], "source_url": link["source_url"],
                     "scores": scores, "score_terms": score_terms}
        candidates.append(candidate)
        costs.append({"profile_id": row["profile_id"], "player_id": row["player_id"], "transfermarkt_id": link["transfermarkt_id"], **cost})
    provenance = {"database_sha256": digest(database), "sources_lock_sha256": digest(root / "config/transfermarkt_sources.json"),
                  "config_sha256": digest(config_path), "code_sha256": digest(Path(__file__))}
    version = "squad-v1-" + hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
    by_family = {role: sum(role in row["scores"] for row in candidates) for role in config["score_weights"]}
    by_league = dict(Counter(row["league"] for row in candidates))
    payload = {"schema_version": "squad-pool-v1", "pool_version": version, "config": config, "provenance": provenance,
               "source": {"url": lock["maintainer_url"], "tables": [{"name": file["name"], "rows": file["rows"], "sha256": file["sha256"]} for file in lock["files"]]},
               "coverage": {"latest_profiles": len(latest), "minute_quality_profiles": len(eligible), "usable_profiles": len(candidates),
                            "usable_players": len(set(row["transfermarkt_id"] for row in candidates)), "by_role": by_family, "by_league": by_league,
                            "exclusions": dict(excluded), "all_identity_statuses": dict(statuses)}, "candidates": candidates}
    write_json(root / "data/processed/identity_links.json", links)
    write_json(root / "data/processed/player_costs_2024_2025.json", costs)
    write_json(root / "data/processed/squad_pool_2024_2025.json", payload)
    write_json(root / "apps/web/saha-analitik/dist/data/squad_pool.json", payload)
    report = {key: value for key, value in payload.items() if key != "candidates"}
    report["total_local_player_ids"] = len(links)
    write_json(root / "reports/valuation_matching.json", report)
    with (root / "reports/identity_matching_review.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("player_id", "player_name", "birth_year", "status", "transfermarkt_id", "source_name", "source_birth_date", "source_url", "candidate_ids"), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(links.values())
    lines = ["# Oyuncu eşleştirme ve tarihli piyasa değeri denetimi", "", f"Havuz sürümü: `{version}`.", "",
             f"Kaynaklar: hazırlayıcının açık dağıtımından 50.149 oyuncu ve 656.301 tarihli değer kaydı. Dosyalar hash ile `config/transfermarkt_sources.json` içinde sabitlendi; bu dağıtımın Kaggle v679 ile aynı olduğu varsayılmadı.", "",
             f"{len(links)} yerel kimlik için durumlar: `{dict(statuses)}`. Otomatik eşleşme yalnız tekil, aksanı koruyan normalleştirilmiş ad + doğum yılıdır. Yaklaşık/aksan silinmiş ad eşlemesi yapılmadı. Bu kaynaklar arası tutarlılık kontrolüdür; bağımsız uzman tarafından doğrulanmış kimlik doğruluğu değildir.", "",
             f"2024/25: {len(latest)} profilden dakika/kalite koşulunu sağlayan {len(eligible)} profil. Tarihli maliyet ve puan koşullarını geçen {len(candidates)} profil, {payload['coverage']['usable_players']} tekil kaynak oyuncusu.", "",
             f"Dışlamalar: `{dict(excluded)}`. Mevki kapsamı: `{by_family}`. Lig kapsamı: `{by_league}`.", "",
             "## Karar tarihi ve sınırlar", "",
             "Karar tarihi 1 Temmuz 2025. Her oyuncu için bu tarih veya öncesindeki son değer seçildi; bir yıldan eski, eksik/sıfır veya aynı tarihte çelişkili son değerler kullanılmadı. Güncel oyuncu tablosundaki piyasa değeri ve mevki bu tarihsel karara taşınmadı. Mevki uygunluğu 2024/25 FBref kaba aileleridir.", "",
             "Maliyet EUR cinsinden tarihli piyasa değeri göstergesidir; gerçek transfer bedeli, maaş veya kulübün oyuncuyu satmaya razı olduğu tutar değildir. Güncel transfer tavsiyesi yapılmaz. Eşleşmeyen oyuncu sıfır maliyetle veya tahmin edilen kimlikle havuza alınmaz.", "",
             "Tercih puanı insan tarafından belirlenen ağırlıklarla, 2017/18–2022/23 aynı ana mevki referansındaki özellik yüzdeliklerinden hesaplanır. GK için ayrı referans puanı vardır; bu bir eğitilmiş kaleci kümesi değildir. Özellikle savunma hacmi, kurtarış ve gol yeme takım bağlamından etkilenir. Puan öğrenilmiş evrensel kalite veya gelecekteki başarı tahmini değildir.", "",
             "Kimlik inceleme tablosu `identity_matching_review.csv`; maliyet/oyuncu havuzu `data/processed` içindedir. Yerel arayüz `dist/data/squad_pool.json` dosyasını kullanır. Kaynak sürüm ve kod hash'leri JSON raporundadır.", ""]
    (root / "reports/05_valuation_matching.md").write_text("\n".join(lines), encoding="utf-8")
    return payload
