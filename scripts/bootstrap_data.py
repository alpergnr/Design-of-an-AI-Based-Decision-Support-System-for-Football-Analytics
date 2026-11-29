"""Pin official open data, fetch a small sample, and audit observed coverage.

Python 3.11+, standard library only. All output stays inside this project.
This script does not compute player minutes, train models, or infer costs.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "hudl/open-data"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def request_bytes(url: str) -> bytes:
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "football-thesis-data-audit/0.1"})
            with urlopen(request, timeout=30) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except URLError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)
    raise RuntimeError("Unreachable retry state")


def resolve_commit(root: Path, offline: bool) -> str:
    lock_path = root / "data/source_lock.json"
    if lock_path.exists():
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        if lock.get("repository") != REPOSITORY:
            raise ValueError("Source lock repository differs from the official configured source.")
        commit = lock.get("commit", "")
    else:
        if offline:
            raise ValueError("No source lock. Run once online before using --offline.")
        remote = json.loads(request_bytes(f"https://api.github.com/repos/{REPOSITORY}/commits/master"))
        commit = remote.get("sha", "")
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Invalid commit SHA in source metadata.")
    if not lock_path.exists():
        write_json(lock_path, {"repository": REPOSITORY, "commit": commit, "locked_at_utc": utc_now()})
    return commit


class SnapshotReader:
    def __init__(self, root: Path, commit: str, offline: bool = False):
        if not re.fullmatch(r"[a-f0-9]{40}", commit):
            raise ValueError("Invalid snapshot commit.")
        self.base = root / "data/raw/statsbomb" / commit
        self.commit = commit
        self.offline = offline
        self.manifest_path = self.base / "source_manifest.json"
        self.manifest = {"repository": REPOSITORY, "commit": commit, "files": {}}
        if self.manifest_path.exists():
            self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if self.manifest.get("repository") != REPOSITORY or self.manifest.get("commit") != commit:
                raise ValueError("Snapshot manifest identity mismatch.")

    def get_json(self, relative: str) -> list:
        # Only controlled provider-relative JSON paths can enter the cache.
        if not re.fullmatch(r"data/(competitions\.json|matches/\d+/\d+\.json|events/\d+\.json|lineups/\d+\.json)", relative):
            raise ValueError("Unsupported provider-relative path.")
        target = self.base / relative
        previous = self.manifest["files"].get(relative)
        url = f"https://raw.githubusercontent.com/{REPOSITORY}/{self.commit}/{relative}"
        if target.exists():
            payload = target.read_bytes()
            if previous is None:
                raise ValueError(f"Cached file has no source manifest record: {relative}")
            if hashlib.sha256(payload).hexdigest() != previous["sha256"]:
                raise ValueError(f"Cached checksum mismatch: {relative}")
        else:
            if self.offline:
                raise ValueError(f"Offline cache is incomplete: {relative}")
            payload = request_bytes(url)
        parsed = json.loads(payload)
        if not isinstance(parsed, list) or not parsed:
            raise ValueError(f"Expected a non-empty JSON list: {relative}")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".json.part")
            temporary.write_bytes(payload)
            temporary.replace(target)
            self.manifest["files"][relative] = {
                "source_url": url,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes": len(payload),
                "retrieved_at_utc": utc_now(),
            }
            write_json(self.manifest_path, self.manifest)
            print(f"Fetched {relative} ({len(payload):,} bytes)", flush=True)
        return parsed


def audit_matches(matches: list, expected_teams: int, expected_per_team: int) -> dict:
    if not matches:
        raise ValueError("The selected season has no matches.")
    if expected_teams < 2 or expected_per_team < 1:
        raise ValueError("Expected team and match counts must be positive.")
    identifiers = [int(match["match_id"]) for match in matches]
    counts: Counter[int] = Counter()
    names: dict[int, str] = {}
    dates = []
    fixture_counts: Counter[tuple[int, int]] = Counter()
    statuses: Counter[str] = Counter()
    for match in matches:
        home_id = int(match["home_team"]["home_team_id"])
        away_id = int(match["away_team"]["away_team_id"])
        if home_id == away_id:
            raise ValueError("A match cannot contain the same team on both sides.")
        dates.append(datetime.strptime(match["match_date"], "%Y-%m-%d").date().isoformat())
        for side in ("home", "away"):
            team = match[f"{side}_team"]
            team_id = int(team[f"{side}_team_id"])
            counts[team_id] += 1
            names[team_id] = team[f"{side}_team_name"]
        fixture_counts[(home_id, away_id)] += 1
        statuses[str(match.get("match_status", "unknown"))] += 1
    teams = [{"team_id": team_id, "team_name": names[team_id], "matches": count}
             for team_id, count in sorted(counts.items(), key=lambda entry: names[entry[0]])]
    expected_matches = expected_teams * expected_per_team // 2
    duplicate_ids = len(identifiers) - len(set(identifiers))
    duplicate_fixtures = sum(max(0, count - 1) for count in fixture_counts.values())
    passes = (len(matches) == expected_matches and len(teams) == expected_teams
              and all(count == expected_per_team for count in counts.values())
              and duplicate_ids == 0 and duplicate_fixtures == 0)
    return {
        "matches": len(matches), "teams": len(teams),
        "expected_matches": expected_matches, "expected_teams": expected_teams,
        "expected_matches_per_team": expected_per_team,
        "min_matches_per_team": min(counts.values()), "max_matches_per_team": max(counts.values()),
        "duplicate_match_ids": duplicate_ids, "duplicate_home_away_fixtures": duplicate_fixtures,
        "first_match_date": min(dates), "last_match_date": max(dates),
        "match_status_counts": dict(statuses), "metadata_coverage_pass": passes,
        "team_coverage": teams,
    }


def audit_sample(match_id: int, events: list, lineups: list) -> dict:
    event_ids = [event["id"] for event in events]
    types = Counter(event["type"]["name"] for event in events)
    players = {event["player"]["id"] for event in events if "player" in event}
    lineup_players = {player["player_id"] for team in lineups for player in team["lineup"]}
    return {
        "match_id": match_id, "events": len(events), "lineup_teams": len(lineups),
        "duplicate_event_ids": len(event_ids) - len(set(event_ids)),
        "event_players": len(players), "lineup_players": len(lineup_players),
        "event_players_missing_from_lineups": sorted(players - lineup_players),
        "shots_with_provider_xg": sum("statsbomb_xg" in event.get("shot", {}) for event in events),
        "event_type_counts": dict(sorted(types.items())),
    }


def write_report(root: Path, audit: dict) -> None:
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    write_json(reports / "data_audit.json", audit)
    coverage = audit["coverage"]
    with (reports / "team_coverage.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["team_id", "team_name", "matches"])
        writer.writeheader()
        writer.writerows(coverage["team_coverage"])
    lines = [
        "# İlk veri fizibilite raporu", "",
        f"Üretim zamanı (UTC): {audit['generated_at_utc']}", "",
        f"Kaynak: [StatsBomb Open Data](https://github.com/{REPOSITORY}).",
        f"Sabit commit: `{audit['source_commit']}`.", "",
        f"Sezon: **{audit['competition']} {audit['season']}**.", "",
        "## Ölçülen kapsam", "",
        "| Ölçüm | Değer |", "| --- | --- |",
        f"| Maç listesi | {coverage['matches']} / beklenen {coverage['expected_matches']} |",
        f"| Takım sayısı | {coverage['teams']} / beklenen {coverage['expected_teams']} |",
        f"| Takım başına maç, en az / en çok | {coverage['min_matches_per_team']} / {coverage['max_matches_per_team']} |",
        f"| Yinelenen maç kimliği | {coverage['duplicate_match_ids']} |",
        f"| Yinelenen ev sahibi-deplasman çifti | {coverage['duplicate_home_away_fixtures']} |",
        f"| Tarih aralığı | {coverage['first_match_date']} — {coverage['last_match_date']} |",
        f"| Maç listesi kapsam kontrolü | {'GEÇTİ' if coverage['metadata_coverage_pass'] else 'İNCELEME GEREKİYOR'} |",
        f"| Bu çalıştırmada olay/kadro denetlenen maç | {len(audit['sample'])} / {coverage['matches']} |",
        "", "## Örnek olay/kadro dosyaları", "",
        "| Maç ID | Olay | Olayda oyuncu | Kadroda oyuncu | xG bulunan şut |",
        "| --- | --- | --- | --- | --- |",
    ]
    for sample in audit["sample"]:
        lines.append(f"| {sample['match_id']} | {sample['events']} | {sample['event_players']} | {sample['lineup_players']} | {sample['shots_with_provider_xg']} |")
    lines += [
        "", "## Yorum ve sonraki adım", "",
        "Bu çalışma gerçek kaynak dosyalarının indirilmesi ve ön denetimidir. Maç listesinin kapsam kontrolü, bütün sezonun olay/kadro dosyalarının eksiksiz ve hatasız olduğunu kanıtlamaz.", "",
        "Oynama süresi, özellik tablosu, maliyet verisi, kümeleme, benzerlik ve optimizasyon henüz üretilmedi. xG varsa sağlayıcının metriğidir; bu projede eğitilmiş bir xG modeli değildir.", "",
        "Sonraki adım: iki maçta süre/özellik hesabını elle doğrulamak; ardından tüm sezonu indirip eksik olay, kadro ve süre kapsamını raporlamak.", "",
        "Ham verinin yeniden dağıtımı ve web yayını için kaynak koşulları ayrıca değerlendirilecek. README ve kaynak lisansına veri stratejisi belgesinden erişilebilir.", "",
    ]
    (reports / "00_data_audit.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Read pinned cache without network access")
    parser.add_argument("--sample-matches", type=int, help="Number of chronological sample matches, including 0")
    parser.add_argument("--full-season", action="store_true", help="Fetch events and lineups for all listed matches")
    args = parser.parse_args()
    if args.full_season and args.sample_matches is not None:
        parser.error("Use --full-season or --sample-matches, not both")
    config = json.loads((ROOT / "config/project.json").read_text(encoding="utf-8"))
    data_config = config["data"]
    if data_config["repository"] != REPOSITORY or data_config["branch"] != "master":
        raise ValueError("This bootstrap only supports the documented official source.")
    count = data_config["sample_matches"] if args.sample_matches is None else args.sample_matches
    if count < 0:
        parser.error("--sample-matches must be non-negative")
    commit = resolve_commit(ROOT, args.offline)
    print(f"Pinned snapshot: {commit}", flush=True)
    reader = SnapshotReader(ROOT, commit, offline=args.offline)
    competitions = reader.get_json("data/competitions.json")
    competition_id, season_id = data_config["competition_id"], data_config["season_id"]
    selected = [item for item in competitions if item["competition_id"] == competition_id and item["season_id"] == season_id]
    if len(selected) != 1:
        raise ValueError("Competition/season is absent or duplicated in the source catalogue.")
    matches = reader.get_json(f"data/matches/{competition_id}/{season_id}.json")
    if any(match["competition"]["competition_id"] != competition_id or match["season"]["season_id"] != season_id for match in matches):
        raise ValueError("Match list contains a different competition or season.")
    coverage = audit_matches(matches, data_config["expected_teams"], data_config["expected_matches_per_team"])
    ordered = sorted(matches, key=lambda match: (match["match_date"], match.get("kick_off", ""), match["match_id"]))
    subset = ordered if args.full_season else ordered[:count]
    samples = []
    for match in subset:
        match_id = int(match["match_id"])
        events = reader.get_json(f"data/events/{match_id}.json")
        lineups = reader.get_json(f"data/lineups/{match_id}.json")
        samples.append(audit_sample(match_id, events, lineups))
    audit = {
        "generated_at_utc": utc_now(), "source_repository": REPOSITORY, "source_commit": commit,
        "competition": selected[0]["competition_name"], "season": selected[0]["season_name"],
        "competition_id": competition_id, "season_id": season_id,
        "coverage": coverage, "sample": samples,
        "scope": "full_season_files" if args.full_season else "sample_files",
    }
    write_report(ROOT, audit)
    issues = any(sample["duplicate_event_ids"] or sample["lineup_teams"] != 2
                 or sample["event_players_missing_from_lineups"] for sample in samples)
    print(f"Metadata: {coverage['matches']} matches, {coverage['teams']} teams. Audited sample: {len(samples)} matches.")
    print("Report: reports/00_data_audit.md")
    if not coverage["metadata_coverage_pass"] or issues:
        print("Review required: inspect coverage and sample checks in reports/data_audit.json.")
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Data audit failed: {error}", file=sys.stderr)
        raise SystemExit(1)
