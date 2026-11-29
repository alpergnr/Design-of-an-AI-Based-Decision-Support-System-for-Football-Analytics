"""Inspect the user-specified Kaggle release and download only its identity/value tables."""
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REF = "davidcariboo/player-scores"
HEADERS = {"User-Agent": "football-thesis-kaggle-audit/0.1"}


def download(url, limit):
    with urlopen(Request(url, headers=HEADERS), timeout=60) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Source exceeds audit size limit")
    return payload


def unpack(payload, expected):
    if payload.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            matches = [item for item in archive.infolist() if Path(item.filename).name == expected]
            if len(matches) != 1 or matches[0].file_size > 200_000_000:
                raise ValueError("Unexpected single-file archive structure")
            return archive.read(matches[0]), "zip"
    if payload.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(payload)) as handle:
            content = handle.read(200_000_001)
        if len(content) > 200_000_000:
            raise ValueError("Source table too large")
        return content, "gzip"
    payload.decode("utf-8-sig")
    return payload, "plain"


def main():
    checked_at = datetime.now(timezone.utc).isoformat()
    metadata_url = f"https://www.kaggle.com/api/v1/datasets/view/{REF}"
    metadata_payload = download(metadata_url, 5_000_000)
    metadata = json.loads(metadata_payload)
    version = int(metadata["currentVersionNumber"])
    base = ROOT / "data/raw/kaggle/davidcariboo_player-scores" / f"v{version}"
    base.mkdir(parents=True, exist_ok=True)
    # Preserve prior raw metadata, including the original research snapshot.
    (base / "metadata_rechecked_2026_10_24.json").write_bytes(metadata_payload)
    snapshot = {"checked_at_utc": checked_at, "ref": REF, "version": version, "metadata_url": metadata_url,
                "metadata_sha256": hashlib.sha256(metadata_payload).hexdigest(), "metadata_path": (base / "metadata_rechecked_2026_10_24.json").relative_to(ROOT).as_posix(),
                "last_updated": metadata.get("lastUpdated"), "description": metadata.get("description"), "license": metadata.get("licenseName"), "files": []}
    for name in ("players.csv", "player_valuations.csv"):
        url = f"https://www.kaggle.com/api/v1/datasets/download/{REF}/{name}?datasetVersionNumber={version}"
        path = base / (name + ".download")
        payload = path.read_bytes() if path.exists() else download(url, 120_000_000)
        content, compression = unpack(payload, name)
        if b"," not in content[:2000]:
            raise ValueError("Expected CSV source")
        path.write_bytes(payload)
        snapshot["files"].append({"name": name, "url": url, "path": path.relative_to(ROOT).as_posix(), "bytes": len(payload),
                                  "sha256": hashlib.sha256(payload).hexdigest(), "csv_sha256": hashlib.sha256(content).hexdigest(), "compression": compression})
        print(json.dumps({key: snapshot["files"][-1][key] for key in ("name", "bytes", "compression", "csv_sha256")}), flush=True)
    path = ROOT / "reports/kaggle_market_snapshot.json"
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"version": version, "last_updated": snapshot["last_updated"], "report": str(path.relative_to(ROOT))}), flush=True)


if __name__ == "__main__":
    main()
