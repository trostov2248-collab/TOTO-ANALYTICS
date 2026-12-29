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
            self.assertTrue(report["directoryExists"])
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

    def test_rejects_mixed_competition_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = archive(9, "PL", 2023)
            data["matches"][0]["competition"]["code"] = "PD"
            (root / "mixed.json").write_text(json.dumps(data), encoding="utf-8")
            report = audit_archives(root)
            self.assertEqual(report["validFiles"], 0)
            self.assertIn("does not match archive code", report["invalidFiles"][0]["error"])

    def test_rejects_matches_outside_declared_date_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = archive(10, "PL", 2023)
            data["dateFrom"] = "2023-09-01"
            (root / "outside.json").write_text(json.dumps(data), encoding="utf-8")
            report = audit_archives(root)
            self.assertEqual(report["validFiles"], 0)
            self.assertIn("outside archive range", report["invalidFiles"][0]["error"])

    def test_rejects_reversed_date_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = archive(11, "PL", 2023)
            data["dateFrom"], data["dateTo"] = "2024-01-01", "2023-01-01"
            (root / "reversed.json").write_text(json.dumps(data), encoding="utf-8")
            report = audit_archives(root)
            self.assertEqual(report["validFiles"], 0)
            self.assertIn("dateFrom must not be later", report["invalidFiles"][0]["error"])

    def test_missing_directory_is_reported_as_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = audit_archives(Path(tmp) / "missing")
            self.assertFalse(report["directoryExists"])
            self.assertEqual(report["filesScanned"], 0)
            self.assertIn("does not exist", report["invalidFiles"][0]["error"])

    def test_empty_directory_is_reported_as_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = audit_archives(Path(tmp))
            self.assertTrue(report["directoryExists"])
            self.assertEqual(report["filesScanned"], 0)
            self.assertIn("no top-level JSON", report["invalidFiles"][0]["error"])


if __name__ == "__main__":
    unittest.main()
