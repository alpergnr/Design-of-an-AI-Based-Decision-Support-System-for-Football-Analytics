from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.current_data import build_current_data
if __name__ == "__main__":
    result = build_current_data(ROOT)
    print(json.dumps(result["report"], ensure_ascii=False))
