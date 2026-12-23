import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.evaluate_walk_forward import evaluate, load_archives


def match(mid, day, home, away, hg, ag):
    return {
        "id": mid, "utcDate": f"2024-01-{day:02d}T15:00:00Z",
        "status": "FINISHED", "competition": {"code": "TST"},
        "homeTeam": {"id": home, "name": f"Team {home}"},
        "awayTeam": {"id": away, "name": f"Team {away}"},
        "score": {"fullTime": {"home": hg, "away": ag}},
    }


class WalkForwardTests(unittest.TestCase):
    def test_empty_history_reports_no_metrics(self):
        report = evaluate([], min_history=2)
        self.assertEqual(report["evaluated_matches"], 0)
        self.assertIsNone(report["brier_score_1x2"])

    def test_uses_only_strictly_prior_matches(self):
        rows = []
        # Six prior matches give each test fixture teams the required home/away splits.
        # Both sides score in the archive so the Poisson goal averages are usable.
        for i in range(1, 7):
            rows.append(match(i, i, 1 if i % 2 else 3, 2 if i % 2 else 4,
                              2 if i % 2 else 1, 1 if i % 2 else 0))
        rows.append(match(7, 7, 1, 2, 2, 0))
        report = evaluate(rows, min_history=4)
        self.assertEqual(report["evaluated_matches"], 1)
        self.assertEqual(report["skipped_matches"], 6)
        self.assertIsNotNone(report["brier_score_1x2"])
        self.assertIsNotNone(report["historical_frequency_baseline_brier_1x2"])
        for metric in ("brier_score_btts", "log_loss_btts",
                       "historical_frequency_baseline_brier_btts",
                       "brier_score_over_2_5", "log_loss_over_2_5",
                       "historical_frequency_baseline_brier_over_2_5"):
            self.assertIsNotNone(report[metric])
        for metric in ("brier_score_btts", "brier_score_over_2_5"):
            self.assertGreaterEqual(report[metric], 0)
            self.assertLessEqual(report[metric], 1)

    def test_same_kickoff_matches_do_not_enter_history(self):
        rows = [match(i, 1, 1 if i % 2 else 3, 2 if i % 2 else 4, 1, 0)
                for i in range(1, 7)]
        rows.append(match(7, 1, 1, 2, 2, 0))
        report = evaluate(rows, min_history=1)
        self.assertEqual(report["evaluated_matches"], 0)
        self.assertEqual(report["skipped_matches"], 7)

    def test_loads_multiple_archives_and_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.json"
            second = Path(directory) / "second.json"
            first.write_text(json.dumps({"matches": [match(1, 1, 1, 2, 1, 0)]}), encoding="utf-8")
            second.write_text(json.dumps({"matches": [match(2, 2, 1, 2, 0, 0)]}), encoding="utf-8")
            self.assertEqual([m["id"] for m in load_archives([second, first])], [2, 1])
            second.write_text(json.dumps({"matches": [match(1, 2, 1, 2, 0, 0)]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate match id"):
                load_archives([first, second])


if __name__ == "__main__":
    unittest.main()
