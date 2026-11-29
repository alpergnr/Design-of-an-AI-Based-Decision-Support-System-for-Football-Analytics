"""Join pinned identities, as-of valuations and declared reference scores."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.valuations import build_squad_data
if __name__ == "__main__":
    result = build_squad_data(ROOT)
    print(result["pool_version"])
    print(result["coverage"])
