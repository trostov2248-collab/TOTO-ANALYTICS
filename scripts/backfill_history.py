#!/usr/bin/env python3
"""Download one football-data.org competition season into an isolated archive file.

This command is intentionally opt-in: it never changes the public fixtures snapshot.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from validate_data import validate_fixtures

ROOT = Path(__file__).resolve().parents[1]
API_ROOT = "https://api.football-data.org/v4"


def normalize_match(item, competition):
    home = item.get("homeTeam") or {}
    away = item.get("awayTeam") or {}
    score = item.get("score") or {}
    comp = item.get("competition") or competition or {}
    return {
        "id": item.get("id"),
        "utcDate": item.get("utcDate"),
        "status": item.get("status"),
        "matchday": item.get("matchday"),
        "competition": {
            "name": comp.get("name"),
            "code": comp.get("code"),
            "area": (comp.get("area") or {}).get("name"),
        },
        "homeTeam": {"id": home.get("id"), "name": home.get("name"), "crest": home.get("crest")},
        "awayTeam": {"id": away.get("id"), "name": away.get("name"), "crest": away.get("crest")},
        "score": {
            "winner": score.get("winner"),
            "fullTime": score.get("fullTime") or {},
            "halfTime": score.get("halfTime") or {},
        },
    }


def fetch_season(token, competition_code, season, opener=urlopen, include_non_finished=False):
    if not token or not token.strip():
        raise RuntimeError("FOOTBALL_DATA_TOKEN is not configured")
    if not competition_code or not competition_code.replace("-", "").isalnum():
        raise ValueError("competition code must contain only letters, digits, or hyphens")
    if not isinstance(season, int) or season < 1900 or season > datetime.now(timezone.utc).year:
        raise ValueError("season must be a plausible four-digit start year")
    url = f"{API_ROOT}/competitions/{competition_code}/matches?" + urlencode({"season": season})
    request = Request(url, headers={
        "X-Auth-Token": token.strip(),
        "User-Agent": "TOTO-ANALYTICS/1.0",
        "Accept": "application/json",
    })
    try:
        with opener(request, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"football-data.org returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not retrieve historical football data: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("matches"), list):
        raise RuntimeError("football-data.org response does not contain a matches array")
    competition = payload.get("competition") or {"code": competition_code, "name": competition_code}
    returned_code = competition.get("code")
    if returned_code and returned_code.upper() != competition_code.upper():
        raise RuntimeError(
            f"Provider returned competition {returned_code!r} for requested {competition_code!r}"
        )
    raw_matches = payload["matches"]
    if not include_non_finished:
        raw_matches = [match for match in raw_matches if match.get("status") == "FINISHED"]
    matches = [normalize_match(item, competition) for item in raw_matches]
    matches.sort(key=lambda match: (match.get("utcDate") or "", str(match.get("id") or "")))
    if not matches:
        raise RuntimeError(
            "No matching fixtures returned. Check competition/season access and provider coverage; "
            "an empty response is not written as an archive."
        )
    mismatched = [
        match for match in matches
        if (match.get("competition") or {}).get("code")
        and match["competition"]["code"].upper() != competition_code.upper()
    ]
    if mismatched:
        raise RuntimeError(
            f"Provider returned {len(mismatched)} match(es) outside requested competition "
            f"{competition_code!r}; archive was rejected"
        )
    dates = [match["utcDate"][:10] for match in matches]
    result = {
        "schemaVersion": 1,
        "provider": "football-data.org",
        "providerUrl": "https://www.football-data.org/",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "dateFrom": min(dates),
        "dateTo": max(dates),
        "count": len(matches),
        "matches": matches,
        "archive": {"competitionCode": competition_code, "seasonStartYear": season,
                    "finishedOnly": not include_non_finished},
    }
    validate_fixtures(result)
    return result


def save_atomically(data, output, overwrite=False):
    """Write a complete archive atomically; refuse to replace an existing file by default."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not overwrite:
        raise FileExistsError(
            f"Archive already exists: {output}. Review it first or pass --force to replace it."
        )
    temporary = output.with_suffix(output.suffix + ".tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Re-check immediately before replacement to avoid clobbering a file created meanwhile.
        if output.exists() and not overwrite:
            raise FileExistsError(
                f"Archive appeared while writing: {output}. Review it before replacing."
            )
        temporary.replace(output)
    finally:
        if temporary.exists():
            temporary.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", required=True, help="football-data.org competition code, e.g. PL")
    parser.add_argument("--season", required=True, type=int, help="season start year, e.g. 2023")
    parser.add_argument("--output", help="output JSON path (default: data/history/CODE-SEASON.json)")
    parser.add_argument("--include-non-finished", action="store_true",
                        help="include scheduled/postponed matches; default stores FINISHED only")
    parser.add_argument("--force", action="store_true",
                        help="replace an existing archive after reviewing its contents")
    args = parser.parse_args(argv)
    output = args.output or str(ROOT / "data" / "history" / f"{args.competition.upper()}-{args.season}.json")
    try:
        archive = fetch_season(os.environ.get("FOOTBALL_DATA_TOKEN", ""), args.competition.upper(),
                               args.season, include_non_finished=args.include_non_finished)
        save_atomically(archive, output, overwrite=args.force)
    except Exception as exc:
        print(f"HISTORICAL BACKFILL FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Saved {archive['count']} matches ({archive['dateFrom']}..{archive['dateTo']}) to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
