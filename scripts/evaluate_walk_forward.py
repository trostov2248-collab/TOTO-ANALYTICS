#!/usr/bin/env python3
"""Leakage-safe chronological evaluation across one or more historical archives."""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analytics.poisson import InsufficientHistoryError, predict_match


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def outcome(match):
    score = (match.get("score") or {}).get("fullTime") or {}
    home, away = score.get("home"), score.get("away")
    if not isinstance(home, int) or isinstance(home, bool) or not isinstance(away, int) or isinstance(away, bool):
        return None
    return "home" if home > away else "away" if away > home else "draw"


def load_archives(paths):
    """Load and combine archives, rejecting duplicate match IDs."""
    matches = []
    seen_ids = set()
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("matches"), list):
            raise ValueError(f"{path}: archive must contain a matches array")
        for match in data["matches"]:
            if not isinstance(match, dict):
                raise ValueError(f"{path}: each match must be an object")
            match_id = match.get("id")
            if match_id is not None:
                if match_id in seen_ids:
                    raise ValueError(f"duplicate match id across archives: {match_id}")
                seen_ids.add(match_id)
            matches.append(match)
    return matches


def evaluate(matches, min_history=20):
    ordered = sorted(matches, key=lambda m: (timestamp(m["utcDate"]), str(m.get("id", ""))))
    brier_sum = log_sum = baseline_brier_sum = baseline_log_sum = 0.0
    btts_brier = btts_log = btts_base_brier = btts_base_log = 0.0
    over_brier = over_log = over_base_brier = over_base_log = 0.0
    evaluated = skipped = 0
    for fixture in ordered:
        actual = outcome(fixture)
        if fixture.get("status") not in {"FINISHED", "AWARDED"} or actual is None:
            continue
        kickoff = timestamp(fixture["utcDate"])
        # Strictly earlier kickoffs only: same-time matches cannot leak into training.
        history = [m for m in ordered
                   if m.get("status") in {"FINISHED", "AWARDED"}
                   and timestamp(m["utcDate"]) < kickoff
                   and outcome(m) is not None
                   and (m.get("competition") or {}).get("code") ==
                       (fixture.get("competition") or {}).get("code")]
        try:
            prediction = predict_match(history, fixture, min_league_matches=min_history)
        except (InsufficientHistoryError, ValueError):
            skipped += 1
            continue
        p = prediction["probabilities"]
        keys = ("home", "draw", "away")
        brier_sum += sum((p[k] - (1.0 if actual == k else 0.0)) ** 2 for k in keys)
        log_sum += -math.log(max(1e-15, p[actual]))
        counts = {k: sum(1 for m in history if outcome(m) == k) for k in keys}
        denom = len(history)
        baseline = {k: counts[k] / denom for k in keys}
        baseline_brier_sum += sum((baseline[k] - (1.0 if actual == k else 0.0)) ** 2 for k in keys)
        baseline_log_sum += -math.log(max(1e-15, baseline[actual]))

        score = (fixture.get("score") or {}).get("fullTime") or {}
        actual_btts = int(score["home"] > 0 and score["away"] > 0)
        actual_over = int(score["home"] + score["away"] >= 3)
        p_btts = min(1 - 1e-15, max(1e-15, p["btts"]))
        p_over = min(1 - 1e-15, max(1e-15, p["over_2_5"]))
        history_scores = [((m.get("score") or {}).get("fullTime") or {}) for m in history]
        btts_rate = sum(1 for x in history_scores if x.get("home", 0) > 0 and x.get("away", 0) > 0) / denom
        over_rate = sum(1 for x in history_scores if x.get("home", 0) + x.get("away", 0) >= 3) / denom
        btts_rate = min(1 - 1e-15, max(1e-15, btts_rate))
        over_rate = min(1 - 1e-15, max(1e-15, over_rate))
        btts_brier += (p_btts - actual_btts) ** 2
        btts_log += -(actual_btts * math.log(p_btts) + (1 - actual_btts) * math.log(1 - p_btts))
        btts_base_brier += (btts_rate - actual_btts) ** 2
        btts_base_log += -(actual_btts * math.log(btts_rate) + (1 - actual_btts) * math.log(1 - btts_rate))
        over_brier += (p_over - actual_over) ** 2
        over_log += -(actual_over * math.log(p_over) + (1 - actual_over) * math.log(1 - p_over))
        over_base_brier += (over_rate - actual_over) ** 2
        over_base_log += -(actual_over * math.log(over_rate) + (1 - actual_over) * math.log(1 - over_rate))
        evaluated += 1
    return {
        "model": "poisson-home-away-v1",
        "evaluated_matches": evaluated,
        "skipped_matches": skipped,
        "min_history_matches": min_history,
        "brier_score_1x2": round(brier_sum / evaluated, 6) if evaluated else None,
        "log_loss_1x2": round(log_sum / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_brier_1x2": round(baseline_brier_sum / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_log_loss_1x2": round(baseline_log_sum / evaluated, 6) if evaluated else None,
        "brier_score_btts": round(btts_brier / evaluated, 6) if evaluated else None,
        "log_loss_btts": round(btts_log / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_brier_btts": round(btts_base_brier / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_log_loss_btts": round(btts_base_log / evaluated, 6) if evaluated else None,
        "brier_score_over_2_5": round(over_brier / evaluated, 6) if evaluated else None,
        "log_loss_over_2_5": round(over_log / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_brier_over_2_5": round(over_base_brier / evaluated, 6) if evaluated else None,
        "historical_frequency_baseline_log_loss_over_2_5": round(over_base_log / evaluated, 6) if evaluated else None,
        "note": "Chronological evaluation across supplied archives; not calibrated; skipped fixtures are excluded. Compare only with adequate sample size."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+",
                        help="one or more validated data/history/CODE-YEAR.json archives, in any order")
    parser.add_argument("--min-history", type=int, default=20)
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    if args.min_history < 1:
        parser.error("--min-history must be positive")
    try:
        matches = load_archives(args.archives)
        report = evaluate(matches, args.min_history)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
        return 0
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        print(f"EVALUATION FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
