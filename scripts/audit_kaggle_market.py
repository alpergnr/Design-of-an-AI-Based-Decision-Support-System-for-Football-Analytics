"""Audit the downloaded Kaggle tables without modifying frozen experiments."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_audit import build_market_audit

if __name__ == "__main__":
    report = build_market_audit(ROOT)
    print(json.dumps({"source": report["source"], "current_coverage": report["coverage"]["current_2026_2027_provisional_keys"], "ready": report["readiness"]}, ensure_ascii=False))
