#!/usr/bin/env python3
"""Validate TOTO ANALYTICS fixture snapshots without contacting the provider."""
import json
import sys
import jsonschema
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "fixtures.schema.json"
DEFAULT_DATA = ROOT / "data" / "fixtures.json"

KNOWN_STATUSES = {
    "SCHEDULED", "TIMED", "IN_PLAY", "PAUSED", "FINISHED",
    "POSTPONED", "SUSPENDED", "CANCELLED", "AWARDED",
}


def parse_timestamp(value, field):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field}: expected a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field}: invalid ISO-8601 timestamp {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field}: timezone offset is required")
    return parsed


def validate_fixtures(data):
    """Raise ValueError for blocking data-quality errors; return warnings."""
    if not isinstance(data, dict):
        raise ValueError("root: expected an object")
    for field in ("provider", "updatedAt", "dateFrom", "dateTo", "count", "matches"):
        if field not in data:
            raise ValueError(f"{field}: required field is missing")
    if data.get("schemaVersion") != 1:
        raise ValueError("schemaVersion: expected version 1")
    if data["provider"] != "football-data.org":
        raise ValueError("provider: unsupported provider")
    parse_timestamp(data["updatedAt"], "updatedAt")
    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        jsonschema.validate(data, schema, format_checker=jsonschema.FormatChecker())
    except jsonschema.ValidationError as exc:
        raise ValueError(f"JSON Schema: {exc.message}") from exc
    except OSError as exc:
        raise ValueError(f"JSON Schema file unavailable: {exc}") from exc
    if not isinstance(data["matches"], list):
        raise ValueError("matches: expected an array")
    if not isinstance(data["count"], int) or data["count"] != len(data["matches"]):
        raise ValueError("count: must equal the number of matches")

    seen = set()
    warnings = []
    for index, match in enumerate(data["matches"]):
        prefix = f"matches[{index}]"
        if not isinstance(match, dict):
            raise ValueError(f"{prefix}: expected an object")
        match_id = match.get("id")
        if match_id is None or str(match_id).strip() == "":
            raise ValueError(f"{prefix}.id: required")
        if str(match_id) in seen:
            raise ValueError(f"{prefix}.id: duplicate match id {match_id}")
        seen.add(str(match_id))
        parse_timestamp(match.get("utcDate"), f"{prefix}.utcDate")

        competition = match.get("competition")
        if not isinstance(competition, dict) or not competition.get("name") or not competition.get("code"):
            raise ValueError(f"{prefix}.competition: name and code are required")
        for side in ("homeTeam", "awayTeam"):
            team = match.get(side)
            if not isinstance(team, dict) or team.get("id") is None or not team.get("name"):
                raise ValueError(f"{prefix}.{side}: id and name are required")
        if match["homeTeam"]["id"] == match["awayTeam"]["id"]:
            raise ValueError(f"{prefix}: home and away team must differ")

        status = match.get("status")
        if not isinstance(status, str) or not status:
            raise ValueError(f"{prefix}.status: required")
        if status not in KNOWN_STATUSES:
            warnings.append(f"{prefix}.status: unknown status {status!r}")

        score = match.get("score") or {}
        full_time = score.get("fullTime") or {}
        for key in ("home", "away"):
            value = full_time.get(key)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                raise ValueError(f"{prefix}.score.fullTime.{key}: expected a non-negative integer or null")
    return warnings


def main(argv=None):
    path = Path(argv[1]) if argv and len(argv) > 1 else DEFAULT_DATA
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        warnings = validate_fixtures(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"DATA VALIDATION FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"DATA VALIDATION PASSED: {len(data['matches'])} matches")
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
