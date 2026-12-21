import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from fetch_matches import fetch_fixtures, save_atomically


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class FetchFixturesTests(unittest.TestCase):
    def test_missing_token_fails(self):
        with self.assertRaisesRegex(RuntimeError, "FOOTBALL_DATA_TOKEN"):
            fetch_fixtures("")

    def test_valid_payload_is_normalized(self):
        payload = {"matches": [{
            "id": 123, "utcDate": "2026-12-22T10:00:00Z", "status": "TIMED",
            "competition": {"name": "League", "code": "L1"},
            "homeTeam": {"id": 1, "name": "Home"},
            "awayTeam": {"id": 2, "name": "Away"},
            "score": {}
        }]}
        result = fetch_fixtures(
            "test-token",
            opener=lambda request, timeout: FakeResponse(payload),
            now=datetime(2026, 12, 21, tzinfo=timezone.utc)
        )
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["matches"][0]["id"], 123)
        self.assertEqual(result["schemaVersion"], 1)

    def test_empty_matches_array_is_valid(self):
        result = fetch_fixtures(
            "test-token",
            opener=lambda request, timeout: FakeResponse({"matches": []}),
            now=datetime(2026, 12, 21, tzinfo=timezone.utc)
        )
        self.assertEqual(result["matches"], [])

    def test_invalid_payload_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "matches array"):
            fetch_fixtures("test-token", opener=lambda request, timeout: FakeResponse({}))

    def test_atomic_save_replaces_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "fixtures.json"
            save_atomically({"count": 0, "matches": []}, output)
            self.assertEqual(json.loads(output.read_text())["count"], 0)
            self.assertFalse(output.with_suffix(".json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
