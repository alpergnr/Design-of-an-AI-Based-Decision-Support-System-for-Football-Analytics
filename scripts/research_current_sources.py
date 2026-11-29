"""Small read-only freshness probe; no bulk collection or model replacement."""
from datetime import datetime, timezone
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/current_source_probe/2026_10_24"


def fetch_json(url, name):
    try:
        with urlopen(Request(url, headers={"User-Agent": "football-thesis-freshness-probe/0.1"}), timeout=20) as response:
            content = response.read(5_000_001)
            status = response.status
        if len(content) > 5_000_000:
            raise ValueError("Probe response exceeds size limit")
        value = json.loads(content)
        (OUT / name).write_bytes(content)
        return {"status": status, "url": url, "sha256": hashlib.sha256(content).hexdigest(), "path": (OUT / name).relative_to(ROOT).as_posix()}, value
    except HTTPError as error:
        return {"status": error.code, "url": url, "error": str(error)}, None
    except (URLError, ValueError, TimeoutError, OSError) as error:
        return {"status": "unavailable", "url": url, "error": str(error)}, None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "requested_application_mode": "current_2026_2027_not_historical_only"}
    ref = "hubertsidorowicz/football-players-stats-2026-2027"
    metadata, value = fetch_json(f"https://www.kaggle.com/api/v1/datasets/view/{ref}", "kaggle_metadata.json")
    if value is not None:
        metadata.update({key: value.get(key) for key in ("title", "lastUpdated", "currentVersionNumber", "totalBytes", "licenseName")})
        version = value["currentVersionNumber"]
        archive = ROOT / f"data/raw/kaggle/football-players-stats-2026-2027/v{version}/dataset.zip"
        if not archive.exists():
            url = f"https://www.kaggle.com/api/v1/datasets/download/{ref}?datasetVersionNumber={version}"
            with urlopen(Request(url, headers={"User-Agent": "football-thesis-freshness-probe/0.1"}), timeout=30) as response:
                payload = response.read(10_000_001)
            if len(payload) > 10_000_000:
                raise ValueError("Season archive exceeds probe limit")
            with zipfile.ZipFile(io.BytesIO(payload)) as source:
                if sum(item.file_size for item in source.infolist()) > 50_000_000:
                    raise ValueError("Uncompressed season archive exceeds probe limit")
            archive.parent.mkdir(parents=True, exist_ok=True)
            archive.write_bytes(payload)
        files = []
        with zipfile.ZipFile(archive) as source:
            for name in source.namelist():
                if not name.endswith(".csv"):
                    continue
                raw = source.read(name)
                reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
                rows = sum(1 for _ in reader)
                files.append({"name": name, "rows": rows, "columns": reader.fieldnames, "sha256": hashlib.sha256(raw).hexdigest()})
        metadata["archive"] = archive.relative_to(ROOT).as_posix()
        metadata["archive_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
        metadata["csv_files"] = files
    report["current_statistics"] = metadata
    with gzip.open(ROOT / "data/raw/transfermarkt/snapshot_2026_10_24/player_valuations.csv.gz", "rt", encoding="utf-8-sig") as handle:
        report["existing_valuation_archive_max_date"] = max(row["date"] for row in csv.DictReader(handle))
    with gzip.open(ROOT / "data/raw/transfermarkt/snapshot_2026_10_24/players.csv.gz", "rt", encoding="utf-8-sig") as handle:
        players = list(csv.DictReader(handle))
    probes = []
    for name in ("Erling Haaland", "Lamine Yamal", "Mohamed Salah"):
        matched = [player for player in players if player["name"] == name]
        if len(matched) != 1:
            probes.append({"name": name, "status": "not_unique_in_local_identity_source"})
            continue
        identity = matched[0]["player_id"]
        status, payload = fetch_json(f"https://transfermarkt-api.fly.dev/players/{identity}/market_value", f"market_value_{identity}.json")
        status.update({"name": name, "player_id": identity})
        if payload is not None:
            status["response"] = payload
        probes.append(status)
        print(json.dumps({"name": name, "status": status["status"], "response_keys": list(payload) if isinstance(payload, dict) else []}, ensure_ascii=True), flush=True)
        if status["status"] == 429:
            break
        time.sleep(1.7)  # Public testing service advertises 2 requests / 3 seconds.
    report["public_api_small_probe"] = probes
    (ROOT / "reports/current_sources_review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"statistics_metadata": {key: metadata.get(key) for key in ("status", "lastUpdated", "currentVersionNumber")}, "existing_valuation_archive_max_date": report["existing_valuation_archive_max_date"]}, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
