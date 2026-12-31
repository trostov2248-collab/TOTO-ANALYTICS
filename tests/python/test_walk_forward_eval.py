import json
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from walk_forward_eval import evaluate, load_matches, score_predictions, score_binary_predictions, calibration_summary, stratified_metrics, wilson_interval


def match(match_id, kickoff, home, away):
    return {
        "id": match_id,
        "kickoff": datetime.fromisoformat(kickoff.replace("Z", "+00:00")),
        "competition": "PL",
        "season": 2022,
        "outcome": "H" if home > away else "A" if home < away else "D",
        "btts": home > 0 and away > 0,
        "over_2_5": home + away >= 3,
    }


class WalkForwardTests(unittest.TestCase):
    def test_first_prediction_uses_smoothed_prior_not_current_result(self):
        rows = [match("1", "2022-08-01T12:00:00Z", 3, 0)]
        result = evaluate(rows)
        self.assertEqual(result[0]["history_matches"], 0)
        self.assertEqual(result[0]["prior_1x2"], {"H": 1 / 3, "D": 1 / 3, "A": 1 / 3})

    def test_simultaneous_matches_share_prior_and_do_not_leak_into_each_other(self):
        rows = [
            match("1", "2022-08-01T12:00:00Z", 3, 0),
            match("2", "2022-08-01T12:00:00Z", 0, 2),
            match("3", "2022-08-02T12:00:00Z", 1, 1),
        ]
        result = evaluate(rows)
        self.assertEqual(result[0]["prior_1x2"], result[1]["prior_1x2"])
        self.assertEqual(result[0]["history_matches"], 0)
        self.assertEqual(result[1]["history_matches"], 0)
        self.assertEqual(result[2]["history_matches"], 2)
        self.assertAlmostEqual(result[2]["prior_1x2"]["H"], 2 / 5)
        self.assertAlmostEqual(result[2]["prior_1x2"]["A"], 2 / 5)
        self.assertAlmostEqual(result[2]["prior_1x2"]["D"], 1 / 5)

    def test_future_outcome_cannot_change_earlier_prediction(self):
        prefix = [match("1", "2022-08-01T12:00:00Z", 2, 0)]
        extended = prefix + [match("2", "2022-08-03T12:00:00Z", 0, 4)]
        self.assertEqual(evaluate(prefix)[0]["prior_1x2"], evaluate(extended)[0]["prior_1x2"])

    def test_wilson_interval_is_bounded_and_wider_for_small_samples(self):
        small = wilson_interval(1, 1)
        large = wilson_interval(100, 100)
        self.assertGreaterEqual(small["lower"], 0.0)
        self.assertLessEqual(small["upper"], 1.0)
        self.assertGreater(small["upper"] - small["lower"],
                           large["upper"] - large["lower"])
        self.assertIsNone(wilson_interval(0, 0))

    def test_accuracy_metrics_include_wilson_interval(self):
        rows = [
            {"actual": "H", "prior_1x2": {"H": .8, "D": .1, "A": .1}},
            {"actual": "A", "prior_1x2": {"H": .1, "D": .1, "A": .8}},
        ]
        metrics = score_predictions(rows, "prior_1x2")
        self.assertEqual(metrics["accuracy"], 1.0)
        self.assertEqual(metrics["accuracy_confidence_interval_95"], wilson_interval(2, 2))

    def test_metrics_compare_to_uniform_baseline(self):
        rows = [
            {"actual": "H", "prior_1x2": {"H": .8, "D": .1, "A": .1},
             "uniform_1x2": {"H": 1/3, "D": 1/3, "A": 1/3}},
        ]
        self.assertEqual(score_predictions(rows, "prior_1x2")["accuracy"], 1.0)
        self.assertLess(score_predictions(rows, "prior_1x2")["log_loss"],
                        score_predictions(rows, "uniform_1x2")["log_loss"])

    def test_binary_markets_use_only_strictly_earlier_matches(self):
        rows = [
            match("1", "2022-08-01T12:00:00Z", 2, 1),
            match("2", "2022-08-01T12:00:00Z", 0, 0),
            match("3", "2022-08-02T12:00:00Z", 1, 0),
        ]
        result = evaluate(rows)
        self.assertEqual(result[0]["prior_btts"], 0.5)
        self.assertEqual(result[1]["prior_btts"], 0.5)
        self.assertEqual(result[0]["prior_over_2_5"], 0.5)
        self.assertEqual(result[2]["history_matches"], 2)
        self.assertAlmostEqual(result[2]["prior_btts"], 2 / 4)
        self.assertAlmostEqual(result[2]["prior_over_2_5"], 2 / 4)

    def test_binary_metrics_include_reliability_bins(self):
        rows = [
            {"btts": True, "prior_btts": 0.8},
            {"btts": False, "prior_btts": 0.2},
        ]
        metrics = score_binary_predictions(rows, "prior_btts", "btts")
        self.assertEqual(metrics["accuracy"], 1.0)
        self.assertEqual(metrics["accuracy_confidence_interval_95"], wilson_interval(2, 2))
        self.assertEqual(len(metrics["calibration"]["bins"]), 2)
        self.assertAlmostEqual(metrics["calibration"]["expected_calibration_error"], 0.2)

    def test_empty_calibration_is_reported_as_unavailable(self):
        result = calibration_summary([])
        self.assertIsNone(result["expected_calibration_error"])
        self.assertEqual(result["bins"], [])

    def test_stratified_metrics_keep_competitions_and_seasons_separate(self):
        rows = [
            {"competition": "PL", "season": 2022, "actual": "H",
             "prior_1x2": {"H": 0.8, "D": 0.1, "A": 0.1},
             "uniform_1x2": {"H": 1/3, "D": 1/3, "A": 1/3},
             "btts": True, "prior_btts": 0.8, "uniform_btts": 0.5,
             "over_2_5": True, "prior_over_2_5": 0.8, "uniform_over_2_5": 0.5},
            {"competition": "PD", "season": 2022, "actual": "A",
             "prior_1x2": {"H": 0.1, "D": 0.1, "A": 0.8},
             "uniform_1x2": {"H": 1/3, "D": 1/3, "A": 1/3},
             "btts": False, "prior_btts": 0.2, "uniform_btts": 0.5,
             "over_2_5": False, "prior_over_2_5": 0.2, "uniform_over_2_5": 0.5},
        ]
        result = stratified_metrics(rows)
        self.assertEqual(set(result), {"PD:2022", "PL:2022"})
        self.assertEqual(result["PL:2022"]["matches"], 1)
        self.assertEqual(result["PD:2022"]["matches"], 1)
        self.assertEqual(result["PL:2022"]["sample_size"]["status"], "below_minimum")
        self.assertIn("descriptive", result["PL:2022"]["sample_size"]["warning"])
        self.assertEqual(result["PL:2022"]["metrics"]["expanding_prior_1x2"]["accuracy"], 1.0)
        self.assertEqual(result["PD:2022"]["metrics"]["btts"]["expanding_prior"]["accuracy"], 1.0)

    def test_stratified_sample_size_threshold_is_explicit(self):
        row = {
            "competition": "PL", "season": 2022, "actual": "H",
            "prior_1x2": {"H": 0.8, "D": 0.1, "A": 0.1},
            "uniform_1x2": {"H": 1/3, "D": 1/3, "A": 1/3},
            "btts": True, "prior_btts": 0.8, "uniform_btts": 0.5,
            "over_2_5": True, "prior_over_2_5": 0.8, "uniform_over_2_5": 0.5,
        }
        result = stratified_metrics([dict(row) for _ in range(30)])
        sample_size = result["PL:2022"]["sample_size"]
        self.assertEqual(sample_size["minimum_matches_for_interpretation"], 30)
        self.assertEqual(sample_size["status"], "meets_minimum")
        self.assertIsNone(sample_size["warning"])

    def test_duplicate_ids_across_archives_are_rejected(self):
        archive = {
            "schemaVersion": 1, "provider": "football-data.org", "providerUrl": "https://www.football-data.org/",
            "updatedAt": "2026-12-01T00:00:00Z", "dateFrom": "2022-08-01",
            "dateTo": "2022-08-01", "count": 1,
            "matches": [{
                "id": 1, "utcDate": "2022-08-01T12:00:00Z", "status": "FINISHED",
                "competition": {"name": "Premier League", "code": "PL"},
                "homeTeam": {"id": 10, "name": "Home"},
                "awayTeam": {"id": 20, "name": "Away"},
                "score": {"fullTime": {"home": 1, "away": 0}},
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "one.json", Path(tmp) / "two.json"
            first.write_text(json.dumps(archive), encoding="utf-8")
            second.write_text(json.dumps(archive), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate match id"):
                load_matches([first, second])


if __name__ == "__main__":
    unittest.main()
