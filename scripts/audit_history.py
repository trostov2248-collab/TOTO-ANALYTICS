#!/usr/bin/env python3
"""Audit local historical season archives without modifying or publishing them."""
import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from validate_data import validate_fixtures


def audit_archives(directory):
    """Return a deterministic coverage report and never modify source archives."""
    directory = Path(directory)
    report = {
        "directory": str(directory),
        "directoryExists": directory.is_dir(),
        "filesScanned": 0,
        "validFiles": 0,
        "invalidFiles": [],
        "seasons": [],
        "crossArchiveDuplicateIds": [],
    }
    groups = {}
    seen_ids = defaultdict(list)

    if not directory.is_dir():
        report["invalidFiles"].append({
            "file": str(directory),
            "error": "archive directory does not exist or is not a directory",
        })
        return report

    for path in sorted(directory.glob("*.json")):
        report["filesScanned"] += 1
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            warnings = validate_fixtures(data)
            archive = data.get("archive") or {}
            code = archive.get("competitionCode")
            season = archive.get("seasonStartYear")
            if not code or not isinstance(season, int) or isinstance(season, bool):
                raise ValueError("archive.competitionCode and integer archive.seasonStartYear are required")
            key = (str(code).upper(), season)
            if key in groups:
                raise ValueError(f"multiple files represent the same competition-season: {key[0]}-{season}")

            date_from = date.fromisoformat(data["dateFrom"])
            date_to = date.fromisoformat(data["dateTo"])
            if date_from > date_to:
                raise ValueError("dateFrom must not be later than dateTo")

            for match in data["matches"]:
                match_code = str(match["competition"]["code"]).upper()
                if match_code != key[0]:
                    raise ValueError(
                        f"match {match['id']} competition code {match_code} "
                        f"does not match archive code {key[0]}"
                    )
                kickoff_date = date.fromisoformat(match["utcDate"][:10])
                if not date_from <= kickoff_date <= date_to:
                    raise ValueError(
                        f"match {match['id']} kickoff date {kickoff_date} "
                        f"is outside archive range {date_from}..{date_to}"
                    )

            groups[key] = {
                "competitionCode": key[0],
                "seasonStartYear": season,
                "file": path.name,
                "matchCount": len(data["matches"]),
                "dateFrom": data["dateFrom"],
                "dateTo": data["dateTo"],
                "warnings": warnings,
            }
            for match in data["matches"]:
                seen_ids[str(match["id"])].append(path.name)
            report["validFiles"] += 1
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            report["invalidFiles"].append({"file": path.name, "error": str(exc)})

    report["seasons"] = [groups[key] for key in sorted(groups)]
    report["crossArchiveDuplicateIds"] = [
        {"matchId": match_id, "files": sorted(set(files))}
        for match_id, files in sorted(seen_ids.items())
        if len(set(files)) > 1
    ]
    if report["filesScanned"] == 0:
        report["invalidFiles"].append({
            "file": str(directory),
            "error": "no top-level JSON season archives found",
        })
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default="data/history", help="directory containing season JSON archives")
    parser.add_argument("--output", help="optional JSON report path; source archives are read-only")
    args = parser.parse_args(argv)
    report = audit_archives(args.directory)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 1 if report["invalidFiles"] or report["crossArchiveDuplicateIds"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
