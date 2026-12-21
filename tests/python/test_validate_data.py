import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_data import validate_fixtures


def sample():
    return {
        "schemaVersion": 1,
        "provider": "football-data.org",
        "providerUrl": "https://www.football-data.org/",
        "updatedAt": "2026-12-21T12:00:00+00:00",
        "dateFrom": "2026-12-20",
        "dateTo": "2026-12-28",
        "count": 1,
        "matches": [{
            "id": 1, "utcDate": "2026-12-22T17:00:00Z", "status": "TIMED",
            "competition": {"name": "Premier League", "code": "PL", "area": None},
            "homeTeam": {"id": 10, "name": "Home", "crest": None},
            "awayTeam": {"id": 20, "name": "Away", "crest": None},
            "score": {"winner": None, "fullTime": {}, "halfTime": {}}
        }]
    }


class ValidateFixturesTests(unittest.TestCase):
    def test_valid_fixture_passes(self):
        self.assertEqual(validate_fixtures(sample()), [])

    def test_missing_token_is_not_a_data_validation_success(self):
        with self.assertRaises(ValueError):
            validate_fixtures({})

    def test_duplicate_ids_are_rejected(self):
        data = sample()
        data["matches"].append(dict(data["matches"][0]))
        data["count"] = 2
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_fixtures(data)

    def test_missing_team_name_is_rejected(self):
        data = sample()
        data["matches"][0]["homeTeam"]["name"] = ""
        with self.assertRaisesRegex(ValueError, "homeTeam"):
            validate_fixtures(data)

    def test_future_match_without_score_is_valid(self):
        self.assertEqual(validate_fixtures(sample()), [])

    def test_negative_score_is_rejected(self):
        data = sample()
        data["matches"][0]["score"]["fullTime"] = {"home": -1, "away": 0}
        with self.assertRaisesRegex(ValueError, "non-negative"):
            validate_fixtures(data)

    def test_unknown_status_is_warning_not_crash(self):
        data = sample()
        data["matches"][0]["status"] = "NEW_PROVIDER_STATUS"
        warnings = validate_fixtures(data)
        self.assertTrue(any("unknown status" in warning for warning in warnings))

    def test_timestamp_requires_timezone(self):
        data = sample()
        data["matches"][0]["utcDate"] = "2026-12-22T17:00:00"
        with self.assertRaisesRegex(ValueError, "timezone"):
            validate_fixtures(data)


if __name__ == "__main__":
    unittest.main()
