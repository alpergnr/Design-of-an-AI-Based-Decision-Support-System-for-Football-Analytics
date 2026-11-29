"""Cache only the two public tables documented by the dataset maintainer."""
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "config/transfermarkt_sources.json"
BASE = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/"
RAW = ROOT / "data/raw/transfermarkt/snapshot_2026_10_24"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def main():
    previous = json.loads(LOCK.read_text(encoding="utf-8")) if LOCK.exists() else None
    files = []
    RAW.mkdir(parents=True, exist_ok=True)
    for name in ("players.csv.gz", "player_valuations.csv.gz"):
        path = RAW / name
        if path.exists():
            payload = path.read_bytes()
        else:
            request = Request(BASE + name, headers={"User-Agent": "football-thesis-research/0.3"})
            with urlopen(request, timeout=60) as response:
                payload = response.read(50_000_001)
            if len(payload) > 50_000_000:
                raise ValueError("Compressed source exceeds the 50 MB limit")
            # Validate compression before keeping a complete raw download.
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as handle:
                if len(handle.read(250_000_001)) > 250_000_000:
                    raise ValueError("Uncompressed table exceeds the 250 MB limit")
            path.write_bytes(payload)
        if previous:
            pinned = next(item for item in previous["files"] if item["name"] == name)
            if digest(payload) != pinned["sha256"]:
                raise ValueError("Cached source differs from the pinned snapshot")
        content = gzip.decompress(payload)
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        count = sum(1 for _ in reader)
        files.append({"name": name, "url": BASE + name, "path": path.relative_to(ROOT).as_posix(),
                      "bytes": len(payload), "sha256": digest(payload), "uncompressed_sha256": digest(content),
                      "rows": count, "columns": reader.fieldnames})
        print(json.dumps({"name": name, "rows": count, "bytes": len(payload), "columns": reader.fieldnames}, ensure_ascii=True), flush=True)
    if not previous:
        data = {"schema_version": "transfermarkt-snapshot-v1", "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "maintainer_url": "https://github.com/dcaribou/transfermarkt-datasets", "license_declared_by_maintainer": "CC0-1.0",
                "distribution": "maintainer_public_R2_CSVs_not_assumed_identical_to_Kaggle_v679", "files": files}
        LOCK.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Pinned source: config/transfermarkt_sources.json")


if __name__ == "__main__":
    main()
