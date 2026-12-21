#!/usr/bin/env python3
"""Idempotently import the current JSON snapshot into PostgreSQL.

Requires DATABASE_URL and: pip install -r requirements-db.txt
Apply database/schema.sql and database/migrations/002_forecast_governance.sql first.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.validate_data import validate_fixtures


def import_snapshot(data, connection):
    from psycopg.types.json import Jsonb

    warnings = validate_fixtures(data)
    with connection.transaction():
        with connection.cursor() as cur:
            cur.execute(
                """INSERT INTO data_ingestion_runs
                   (source, started_at, status, matches_received)
                   VALUES (%s, %s, 'running', %s) RETURNING id""",
                ("football-data.org", datetime.now(timezone.utc), len(data["matches"])),
            )
            run_id = cur.fetchone()[0]
            saved = 0
            for match in data["matches"]:
                comp = match["competition"]
                cur.execute(
                    """INSERT INTO competitions (external_id, code, name, country)
                       VALUES (%s, %s, %s, %s)
                       ON CONFLICT (external_id) DO UPDATE SET
                         code=EXCLUDED.code, name=EXCLUDED.name,
                         country=EXCLUDED.country, updated_at=NOW()
                       RETURNING id""",
                    (str(comp["code"]), comp["code"], comp["name"], comp.get("area")),
                )
                competition_id = cur.fetchone()[0]
                team_ids = {}
                for side in ("homeTeam", "awayTeam"):
                    team = match[side]
                    cur.execute(
                        """INSERT INTO teams (external_id, name, crest_url)
                           VALUES (%s, %s, %s)
                           ON CONFLICT (external_id) DO UPDATE SET
                             name=EXCLUDED.name, crest_url=EXCLUDED.crest_url,
                             updated_at=NOW()
                           RETURNING id""",
                        (str(team["id"]), team["name"], team.get("crest")),
                    )
                    team_ids[side] = cur.fetchone()[0]
                score = (match.get("score") or {}).get("fullTime") or {}
                cur.execute(
                    """INSERT INTO matches
                       (external_id, competition_id, home_team_id, away_team_id,
                        kickoff_at, status, home_score, away_score, matchday, source_updated_at)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                       ON CONFLICT (external_id) DO UPDATE SET
                         competition_id=EXCLUDED.competition_id,
                         home_team_id=EXCLUDED.home_team_id, away_team_id=EXCLUDED.away_team_id,
                         kickoff_at=EXCLUDED.kickoff_at, status=EXCLUDED.status,
                         home_score=EXCLUDED.home_score, away_score=EXCLUDED.away_score,
                         matchday=EXCLUDED.matchday, source_updated_at=EXCLUDED.source_updated_at,
                         updated_at=NOW()
                       RETURNING id""",
                    (str(match["id"]), competition_id, team_ids["homeTeam"], team_ids["awayTeam"],
                     match["utcDate"], match["status"], score.get("home"), score.get("away"),
                     match.get("matchday"), data["updatedAt"]),
                )
                match_db_id = cur.fetchone()[0]
                cur.execute(
                    """INSERT INTO match_snapshots
                       (match_id, kickoff_at, status, home_score, away_score, source_payload)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (match_db_id, match["utcDate"], match["status"], score.get("home"),
                     score.get("away"), Jsonb(match)),
                )
                saved += 1
            cur.execute(
                """UPDATE data_ingestion_runs SET finished_at=%s, status='success',
                   matches_saved=%s WHERE id=%s""",
                (datetime.now(timezone.utc), saved, run_id),
            )
    return saved, warnings


def main():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is required; no database was contacted.", file=sys.stderr)
        return 2
    try:
        data = json.loads((ROOT / "data" / "fixtures.json").read_text(encoding="utf-8"))
        import psycopg
        with psycopg.connect(database_url) as connection:
            saved, warnings = import_snapshot(data, connection)
    except Exception as exc:
        print(f"POSTGRES IMPORT FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Imported {saved} fixture snapshots.")
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
