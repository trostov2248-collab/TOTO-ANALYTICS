import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from backfill_history import fetch_season, save_atomically


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return self.body


def provider_match(match_id=1, status="FINISHED"):
    return {
        "id": match_id, "utcDate": "2023-08-12T14:00:00Z", "status": status,
        "matchday": 1,
        "competition": {"name": "Premier League", "code": "PL"},
        "homeTeam": {"id": 10, "name": "Home FC"},
        "awayTeam": {"id": 20, "name": "Away FC"},
        "score": {"winner": "HOME_TEAM", "fullTime": {"home": 2, "away": 0}},
    }


class HistoricalBackfillTests(unittest.TestCase):
    def test_requires_token(self):
        with self.assertRaisesRegex(RuntimeError, "TOKEN"):
            fetch_season("", "PL", 2023)

    def test_finished_only_is_default_and_payload_validates(self):
        payload = {"competition": {"name": "Premier League", "code": "PL"},
                   "matches": [provider_match(), provider_match(2, "SCHEDULED")]}
        opener = lambda request, timeout: FakeResponse(payload)
        result = fetch_season("secret", "PL", 2023, opener=opener)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["matches"][0]["status"], "FINISHED")
        self.assertTrue(result["archive"]["finishedOnly"])
        self.assertEqual(result["dateFrom"], "2023-08-12")

    def test_can_include_non_finished_when_explicit(self):
        payload = {"competition": {"name": "Premier League", "code": "PL"},
                   "matches": [provider_match(), provider_match(2, "SCHEDULED")]}
        opener = lambda request, timeout: FakeResponse(payload)
        result = fetch_season("secret", "PL", 2023, opener=opener, include_non_finished=True)
        self.assertEqual(result["count"], 2)
        self.assertFalse(result["archive"]["finishedOnly"])

    def test_empty_response_is_not_a_valid_archive(self):
        opener = lambda request, timeout: FakeResponse({"matches": []})
        with self.assertRaisesRegex(RuntimeError, "No matching fixtures"):
            fetch_season("secret", "PL", 2023, opener=opener)

    def test_rejects_competition_mismatch_in_response(self):
        payload = {"competition": {"name": "La Liga", "code": "PD"},
                   "matches": [provider_match()]}
        opener = lambda request, timeout: FakeResponse(payload)
        with self.assertRaisesRegex(RuntimeError, "competition"):
            fetch_season("secret", "PL", 2023, opener=opener)

    def test_rejects_invalid_competition_and_season(self):
        with self.assertRaises(ValueError):
            fetch_season("secret", "../PL", 2023)
        with self.assertRaises(ValueError):
            fetch_season("secret", "PL", 1800)

    def test_atomic_save_creates_json(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "archive.json"
            save_atomically({"count": 1}, path)
            self.assertEqual(json.loads(path.read_text())["count"], 1)
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_existing_archive_is_preserved_unless_force_is_explicit(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.json"
            path.write_text('{"trusted": true}\n', encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "--force"):
                save_atomically({"trusted": False}, path)
            self.assertEqual(json.loads(path.read_text())["trusted"], True)
            save_atomically({"trusted": False}, path, overwrite=True)
            self.assertEqual(json.loads(path.read_text())["trusted"], False)


if __name__ == "__main__":
    unittest.main()
