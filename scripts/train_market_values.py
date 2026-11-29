from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.market_values import run_market_values
if __name__ == "__main__":
    report = run_market_values(ROOT)
    print(json.dumps({"model_id": report["model_id"], "experiment": report["experiment"], "coverage": report["coverage"]}))
