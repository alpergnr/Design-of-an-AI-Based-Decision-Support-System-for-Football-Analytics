"""Read the three user-selected public Kaggle datasets and audit their CSVs.

Keeps original versioned ZIPs/metadata in ignored raw storage. Does not modify
source CSVs, merge players, or train models. No Kaggle credentials are required
when the public anonymous download endpoint is available.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
import zipfile


ROOT = Path(__file__).resolve().parents[1]
OWNER = "hubertsidorowicz"
SEASONS = ("2024-2025", "2025-2026", "2026-2027")
MISSING = {"", "na", "n/a", "nan", "null", "none", "-"}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch(url):
    request = Request(url, headers={"User-Agent": "football-thesis-dataset-review/0.1"})
    with urlopen(request, timeout=45) as response:
        payload = response.read(40_000_001)
    if len(payload) > 40_000_000:
        raise ValueError("Dataset response exceeds this research script's 40 MB limit")
    return payload


def number(value):
    try:
        return float(value.replace(",", ""))
    except (ValueError, AttributeError):
        return None


def profile_csv(payload):
    encoding = "utf-8-sig"
    try:
        content = payload.decode(encoding)
    except UnicodeDecodeError:
        encoding = "cp1252"
        content = payload.decode(encoding)
    dialect = csv.Sniffer().sniff(content[:10000], delimiters=",;\t")
    table = list(csv.reader(io.StringIO(content), dialect))
    columns, body = table[0], [row for row in table[1:] if any(row)]
    widths = Counter(map(len, body))
    if any(len(row) != len(columns) for row in body):
        raise ValueError(f"Ragged CSV rows: {dict(widths)} vs {len(columns)} columns")
    rows = [dict(zip(columns, row)) for row in body]
    missing = {column: sum(row[column].strip().lower() in MISSING for row in rows) for column in columns}
    details = {
        "rows": len(rows), "column_count": len(columns), "columns": columns,
        "encoding": encoding, "delimiter": dialect.delimiter,
        "duplicate_headers": [column for column, count in Counter(columns).items() if count > 1],
        "missing_counts": missing,
        "leagues": dict(Counter(row.get("Comp", "") for row in rows)),
        "positions": dict(Counter(row.get("Pos", "") for row in rows)),
        "aggregate_squad_rows": sum(bool(re.search(r"\b\d+\s+(squads?|clubs?)\b", row.get("Squad", ""), re.I)) for row in rows),
        "potential_identifier_columns": [column for column in columns if re.search(r"(^|_)(id|url|link)($|_)", column, re.I)],
        "potential_cost_columns": [column for column in columns if re.search(r"value|wage|salary|price|cost|fee", column, re.I)],
        "exact_duplicate_rows": len(body) - len(set(tuple(row) for row in body)),
        "duplicate_player_club_league_keys": len(rows) - len(set((row.get("Player"), row.get("Born"), row.get("Squad"), row.get("Comp")) for row in rows)),
        "players_by_name_birth": len(set((row.get("Player"), row.get("Born")) for row in rows)),
    }
    for column in ("MP", "Min", "90s", "xG", "xAG", "PrgP", "PrgC", "PrgR", "Tkl", "Int", "KP", "Touches"):
        if column in columns:
            values = [parsed for row in rows if (parsed := number(row[column])) is not None]
            details[column] = {"observed": len(values), "min": min(values) if values else None,
                               "max": max(values) if values else None, "missing": missing[column]}
    return details, {(row.get("Player", ""), row.get("Born", "")) for row in rows if row.get("Player")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alternatives-only", action="store_true", help="Inspect public metadata of complementary datasets")
    parser.add_argument("--historical-csv", action="store_true", help="Inspect the small seven-season alternative archive")
    args = parser.parse_args()
    if args.historical_csv:
        ref = "akshankrithick/fbref-2017-2024-for-europes-top-5-leagues"
        alternative_path = ROOT / "reports/dataset_alternatives_metadata.json"
        alternatives = json.loads(alternative_path.read_text(encoding="utf-8"))
        metadata = next(item for item in alternatives if item["url"].endswith(ref))
        version = metadata["currentVersionNumber"]
        base = ROOT / "data/raw/kaggle" / ref.replace("/", "_") / f"v{version}"
        archive_path = base / "dataset.zip"
        url = f"https://www.kaggle.com/api/v1/datasets/download/{ref}?datasetVersionNumber={version}"
        if not archive_path.exists():
            archive_path.write_bytes(fetch(url))
        payload = archive_path.read_bytes()
        files = []
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 80_000_000:
                raise ValueError("Historical archive exceeds the research size limit")
            for entry in archive.infolist():
                if entry.filename.endswith(".csv"):
                    raw = archive.read(entry)
                    text = raw.decode("utf-8-sig")
                    table = list(csv.reader(io.StringIO(text)))
                    files.append({"file": entry.filename, "rows": len(table) - 1,
                                  "column_count": len(table[0]), "columns": table[0],
                                  "sha256": hashlib.sha256(raw).hexdigest()})
        metadata.update({"verification_scope": "metadata_and_csv_schema_only", "csv_audit": files,
                         "archive_sha256": hashlib.sha256(payload).hexdigest(), "download_url": url})
        save_json(alternative_path, alternatives)
        print(json.dumps(files, ensure_ascii=True), flush=True)
        return
    if args.alternatives_only:
        alternatives = []
        for ref in ("davidcariboo/player-scores", "akshankrithick/fbref-2017-2024-for-europes-top-5-leagues"):
            metadata_url = f"https://www.kaggle.com/api/v1/datasets/view/{ref}"
            payload = fetch(metadata_url)
            metadata = json.loads(payload)
            base = ROOT / "data/raw/kaggle" / ref.replace("/", "_") / f"v{metadata['currentVersionNumber']}"
            base.mkdir(parents=True, exist_ok=True)
            (base / "metadata.json").write_bytes(payload)
            details = {key: metadata.get(key) for key in ("title", "lastUpdated", "currentVersionNumber", "totalBytes", "licenseName", "description", "files")}
            details.update({"url": f"https://www.kaggle.com/datasets/{ref}", "metadata_url": metadata_url,
                            "metadata_sha256": hashlib.sha256(payload).hexdigest(),
                            "verification_scope": "metadata_only_no_csv_download"})
            alternatives.append(details)
            print(json.dumps({key: value for key, value in details.items() if key != "files"}, ensure_ascii=True)[:8000], flush=True)
        save_json(ROOT / "reports/dataset_alternatives_metadata.json", alternatives)
        return
    report = {"reviewed_at_utc": datetime.now(timezone.utc).isoformat(), "datasets": [], "name_birth_overlaps": []}
    identities = {}
    for season in SEASONS:
        slug = f"football-players-stats-{season}"
        metadata_url = f"https://www.kaggle.com/api/v1/datasets/view/{OWNER}/{slug}"
        print(f"Reading public metadata: {season}", flush=True)
        metadata_bytes = fetch(metadata_url)
        metadata = json.loads(metadata_bytes)
        version = metadata["currentVersionNumber"]
        base = ROOT / "data/raw/kaggle" / slug / f"v{version}"
        base.mkdir(parents=True, exist_ok=True)
        (base / "metadata.json").write_bytes(metadata_bytes)
        archive_path = base / "dataset.zip"
        archive_url = f"https://www.kaggle.com/api/v1/datasets/download/{OWNER}/{slug}?datasetVersionNumber={version}"
        if not archive_path.exists():
            archive_path.write_bytes(fetch(archive_url))
        archive_bytes = archive_path.read_bytes()
        dataset = {
            "season": season, "url": f"https://www.kaggle.com/datasets/{OWNER}/{slug}",
            "metadata_url": metadata_url, "download_url": archive_url,
            "title": metadata.get("title"), "version": version,
            "last_updated": metadata.get("lastUpdated"), "license_label": metadata.get("licenseName"),
            "declared_bytes": metadata.get("totalBytes"),
            "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
            "metadata_sha256": hashlib.sha256(metadata_bytes).hexdigest(),
            "description": metadata.get("description"), "files": [],
        }
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 80_000_000:
                raise ValueError("Uncompressed dataset exceeds the research size limit")
            for entry in archive.infolist():
                if not entry.filename.lower().endswith(".csv"):
                    continue
                payload = archive.read(entry)
                details, keys = profile_csv(payload)
                details.update({"file": entry.filename, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
                dataset["files"].append(details)
                if "light" not in entry.filename:
                    identities[season] = keys
        report["datasets"].append(dataset)
        save_json(ROOT / "reports/kaggle_source_review.json", report)
        print(json.dumps({"season": season, "version": version, "updated": dataset["last_updated"],
                          "license": dataset["license_label"], "files": [
                              {key: item[key] for key in ("file", "rows", "column_count", "potential_identifier_columns", "potential_cost_columns", "aggregate_squad_rows")}
                              for item in dataset["files"]]}, ensure_ascii=True), flush=True)
    for previous, following in zip(SEASONS, SEASONS[1:]):
        report["name_birth_overlaps"].append({"previous": previous, "following": following,
            "matching_name_and_birth_strings": len(identities.get(previous, set()) & identities.get(following, set())),
            "note": "Diagnostic only; names and birth year are not verified stable player IDs."})
    save_json(ROOT / "reports/kaggle_source_review.json", report)


if __name__ == "__main__":
    main()
