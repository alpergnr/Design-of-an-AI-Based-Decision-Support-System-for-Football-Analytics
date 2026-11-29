"""Discover public dataset candidates without treating upload time as value freshness."""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    searches = []
    for term in ("transfermarkt", "football market value"):
        url = "https://www.kaggle.com/api/v1/datasets/list?" + urlencode({"search": term, "sortBy": "updated", "page": 1, "pageSize": 20})
        try:
            with urlopen(Request(url, headers={"User-Agent": "football-thesis-source-discovery/0.1"}), timeout=20) as response:
                payload = response.read(4_000_001)
            if len(payload) > 4_000_000:
                raise ValueError("Dataset listing exceeds limit")
            values = json.loads(payload)
            candidates = [{key: item.get(key) for key in ("ref", "title", "lastUpdated", "totalBytes", "licenseName", "usabilityRating", "downloadCount", "description", "subtitle")} for item in values]
            searches.append({"term": term, "url": url, "candidates": candidates})
        except Exception as error:
            searches.append({"term": term, "url": url, "error": str(error)})
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "searches": searches,
              "caution": "Dataset update timestamps do not establish the dates of the underlying valuations."}
    path = ROOT / "reports/current_market_dataset_candidates.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for search in searches:
        print(json.dumps({"term": search["term"], "error": search.get("error"), "candidates": [{key: row[key] for key in ("ref", "title", "lastUpdated", "totalBytes")} for row in search.get("candidates", [])]}, ensure_ascii=True), flush=True)
