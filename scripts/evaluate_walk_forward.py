#!/usr/bin/env python3
"""Leakage-safe chronological evaluation for a single historical season archive."""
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


def evaluate(matches, min_history=20):
    ordered = sorted(matches, key=lambda m: (timestamp(m["utcDate"]), str(m.get("id", ""))))
    brier_sum = log_sum = baseline_brier_sum = baseline_log_sum = 0.0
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
        "note": "Single-archive chronological test; not calibrated; skipped fixtures are excluded. Compare only with adequate sample size."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="validated data/history/CODE-YEAR.json archive")
    parser.add_argument("--min-history", type=int, default=20)
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    if args.min_history < 1:
        parser.error("--min-history must be positive")
    try:
        data = json.loads(args.archive.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("matches"), list):
            raise ValueError("archive must contain a matches array")
        report = evaluate(data["matches"], args.min_history)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\\n"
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
