#!/usr/bin/env python3
"""Build an experimental Poisson preview from the local fixture snapshot."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analytics.poisson import InsufficientHistoryError, predict_match

SOURCE = ROOT / "data" / "fixtures.json"
OUTPUT = ROOT / "data" / "forecasts-preview.json"

def build_preview(data):
    matches = data.get("matches", [])
    forecasts, skipped = [], []
    for fixture in matches:
        if fixture.get("status") not in {"SCHEDULED", "TIMED"}:
            continue
        try:
            result = predict_match(matches, fixture)
            forecasts.append({
                "match_id": fixture["id"], "kickoff_at": fixture["utcDate"],
                "home_team": fixture["homeTeam"]["name"],
                "away_team": fixture["awayTeam"]["name"], **result
            })
        except InsufficientHistoryError as exc:
            skipped.append({"match_id": fixture.get("id"), "reason": str(exc)})
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_updated_at": data.get("updatedAt"),
        "model_status": "experimental_not_calibrated",
        "forecast_count": len(forecasts), "skipped_count": len(skipped),
        "forecasts": forecasts, "skipped": skipped,
        "notice": "Research preview only. No calibrated or production forecasts."
    }

def main():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        result = build_preview(data)
        OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"FORECAST PREVIEW FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Built {result['forecast_count']} experimental forecasts; skipped "
          f"{result['skipped_count']} due to insufficient history.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
