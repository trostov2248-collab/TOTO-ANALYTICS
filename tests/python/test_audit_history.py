import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_history import audit_archives


def archive(match_id, code, season):
    return {
        "schemaVersion": 1,
        "provider": "football-data.org",
        "providerUrl": "https://www.football-data.org/",
        "updatedAt": "2026-12-20T12:00:00Z",
        "dateFrom": "2023-08-01",
        "dateTo": "2024-05-20",
        "count": 1,
        "matches": [{
            "id": match_id, "utcDate": "2023-08-12T14:00:00Z", "status": "FINISHED",
            "competition": {"name": "Competition", "code": code, "area": None},
            "homeTeam": {"id": 10, "name": "Home", "crest": None},
            "awayTeam": {"id": 20, "name": "Away", "crest": None},
            "score": {"winner": "HOME_TEAM", "fullTime": {"home": 2, "away": 0}, "halfTime": {}},
        }],
        "archive": {"competitionCode": code, "seasonStartYear": season, "finishedOnly": True},
    }


class AuditHistoryTests(unittest.TestCase):
    def test_reports_sorted_season_coverage_without_modifying_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "PL-2023.json"
            second = root / "PD-2022.json"
            first.write_text(json.dumps(archive(1, "PL", 2023)), encoding="utf-8")
            second.write_text(json.dumps(archive(2, "PD", 2022)), encoding="utf-8")
            before = first.read_bytes(), second.read_bytes()

            report = audit_archives(root)

            self.assertEqual(report["filesScanned"], 2)
            self.assertEqual(report["validFiles"], 2)
            self.assertEqual(
                [(item["competitionCode"], item["seasonStartYear"]) for item in report["seasons"]],
                [("PD", 2022), ("PL", 2023)],
            )
            self.assertEqual((first.read_bytes(), second.read_bytes()), before)

    def test_detects_duplicate_match_ids_across_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "PL-2023.json").write_text(json.dumps(archive(7, "PL", 2023)), encoding="utf-8")
            (root / "PD-2023.json").write_text(json.dumps(archive(7, "PD", 2023)), encoding="utf-8")

            report = audit_archives(root)

            self.assertEqual(report["crossArchiveDuplicateIds"], [
                {"matchId": "7", "files": ["PD-2023.json", "PL-2023.json"]}
            ])

    def test_keeps_invalid_archives_out_of_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "broken.json").write_text("{not json", encoding="utf-8")

            report = audit_archives(root)

            self.assertEqual(report["validFiles"], 0)
            self.assertEqual(report["seasons"], [])
            self.assertEqual(report["invalidFiles"][0]["file"], "broken.json")

    def test_missing_directory_is_an_empty_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = audit_archives(Path(tmp) / "missing")
            self.assertEqual(report["filesScanned"], 0)
            self.assertEqual(report["invalidFiles"], [])


if __name__ == "__main__":
    unittest.main()
