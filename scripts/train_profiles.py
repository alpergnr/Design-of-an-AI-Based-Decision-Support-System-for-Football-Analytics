"""Run the frozen chronological exploratory player-style experiment."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from football_dss.profiles import run_experiment

if __name__ == "__main__":
    result = run_experiment(ROOT)
    print(f"Model: {result['model_id']}; accepted profiles: {result['accepted_profiles']}; elapsed: {result['seconds']:.1f}s")
    print("Report: reports/04_profile_experiment.md")
