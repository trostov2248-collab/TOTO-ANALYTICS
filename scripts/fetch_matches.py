#!/usr/bin/env python3
"""Fetch, normalize, validate, and atomically save football-data.org fixtures."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from validate_data import validate_fixtures

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "fixtures.json"
API_URL = "https://api.football-data.org/v4/matches"


def normalize_match(item):
    competition = item.get("competition") or {}
    home = item.get("homeTeam") or {}
    away = item.get("awayTeam") or {}
    score = item.get("score") or {}
    return {
        "id": item.get("id"),
        "utcDate": item.get("utcDate"),
        "status": item.get("status"),
        "matchday": item.get("matchday"),
        "competition": {
            "name": competition.get("name"),
            "code": competition.get("code"),
            "area": (competition.get("area") or {}).get("name"),
        },
        "homeTeam": {"id": home.get("id"), "name": home.get("name"), "crest": home.get("crest")},
        "awayTeam": {"id": away.get("id"), "name": away.get("name"), "crest": away.get("crest")},
        "score": {
            "winner": score.get("winner"),
            "fullTime": score.get("fullTime") or {},
            "halfTime": score.get("halfTime") or {},
        },
    }


def fetch_fixtures(token, opener=urlopen, now=None):
    if not token or not token.strip():
        raise RuntimeError("FOOTBALL_DATA_TOKEN is not configured")
    now = now or datetime.now(timezone.utc)
    date_from = (now - timedelta(days=1)).date().isoformat()
    date_to = (now + timedelta(days=7)).date().isoformat()
    url = API_URL + "?" + urlencode({"dateFrom": date_from, "dateTo": date_to})
    request = Request(url, headers={
        "X-Auth-Token": token.strip(),
        "User-Agent": "TOTO-ANALYTICS/1.0",
        "Accept": "application/json",
    })
    try:
        with opener(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"football-data.org returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not retrieve football data: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("matches"), list):
        raise RuntimeError("football-data.org response does not contain a matches array")

    matches = [normalize_match(item) for item in payload["matches"]]
    result = {
        "schemaVersion": 1,
        "provider": "football-data.org",
        "providerUrl": "https://www.football-data.org/",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "dateFrom": date_from,
        "dateTo": date_to,
        "count": len(matches),
        "matches": matches,
    }
    validate_fixtures(result)
    return result


def save_atomically(data, output=OUTPUT):
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def main():
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "")
    try:
        result = fetch_fixtures(token)
        save_atomically(result)
    except Exception as exc:
        print(f"FIXTURE REFRESH FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Saved {result['count']} matches for {result['dateFrom']} through {result['dateTo']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
