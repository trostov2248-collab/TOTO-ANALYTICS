import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from analytics.poisson import InsufficientHistoryError, predict_match, probabilities_from_lambdas

def sample_history():
    rows = []
    for i in range(24):
        rows.append({
            "id": i + 1, "status": "FINISHED", "competition": {"code": "TST"},
            "homeTeam": {"id": 1 if i % 2 == 0 else 3, "name": "Home"},
            "awayTeam": {"id": 2 if i % 2 == 0 else 4, "name": "Away"},
            "score": {"fullTime": {"home": 1 if i % 3 else 2, "away": 1 if i % 4 else 0}}
        })
    return rows

class PoissonTests(unittest.TestCase):
    def test_probabilities_sum_to_one(self):
        p = probabilities_from_lambdas(1.55, 1.1)
        self.assertAlmostEqual(p["home"] + p["draw"] + p["away"], 1.0, places=8)
        for value in p.values():
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 1)

    def test_invalid_lambdas_rejected(self):
        with self.assertRaises(ValueError):
            probabilities_from_lambdas(0, 1.2)

    def test_insufficient_history_rejected(self):
        fixture = {"competition": {"code": "TST"}, "homeTeam": {"id": 1}, "awayTeam": {"id": 2}}
        with self.assertRaises(InsufficientHistoryError):
            predict_match([], fixture)

    def test_prediction_has_audit_limitations(self):
        fixture = {"competition": {"code": "TST"},
                   "homeTeam": {"id": 1, "name": "Home"},
                   "awayTeam": {"id": 2, "name": "Away"}}
        result = predict_match(sample_history(), fixture)
        self.assertEqual(result["model"], "poisson-home-away-v1")
        self.assertEqual(result["history_matches"], 24)
        self.assertTrue(result["limitations"])
        self.assertAlmostEqual(sum(result["probabilities"][k]
                                   for k in ("home", "draw", "away")), 1.0, places=5)

if __name__ == "__main__":
    unittest.main()
