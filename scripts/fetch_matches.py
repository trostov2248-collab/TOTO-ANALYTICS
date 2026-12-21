#!/usr/bin/env python3
"""Fetch a small, cached fixtures window from football-data.org v4."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
OUTPUT = Path("data/fixtures.json")

if not TOKEN:
    print("FOOTBALL_DATA_TOKEN is not configured; keeping the current data file unchanged.")
    sys.exit(0)

now = datetime.now(timezone.utc)
date_from = (now - timedelta(days=1)).date().isoformat()
date_to = (now + timedelta(days=7)).date().isoformat()
url = "https://api.football-data.org/v4/matches?" + urlencode({
    "dateFrom": date_from,
    "dateTo": date_to,
})
request = Request(url, headers={
    "X-Auth-Token": TOKEN,
    "User-Agent": "TOTO-ANALYTICS/0.2",
    "Accept": "application/json",
})

try:
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
except HTTPError as exc:
    detail = exc.read().decode("utf-8", errors="replace")[:500]
    print(f"football-data.org returned HTTP {exc.code}: {detail}", file=sys.stderr)
    sys.exit(1)
except (URLError, TimeoutError, json.JSONDecodeError) as exc:
    print(f"Could not retrieve football data: {exc}", file=sys.stderr)
    sys.exit(1)

matches = []
for item in payload.get("matches", []):
    competition = item.get("competition") or {}
    home = item.get("homeTeam") or {}
    away = item.get("awayTeam") or {}
    score = item.get("score") or {}
    matches.append({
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
    })

result = {
    "provider": "football-data.org",
    "providerUrl": "https://www.football-data.org/",
    "updatedAt": now.isoformat(),
    "dateFrom": date_from,
    "dateTo": date_to,
    "count": len(matches),
    "matches": matches,
}
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Saved {len(matches)} matches for {date_from} through {date_to}.")
