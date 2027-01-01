#!/usr/bin/env python3
"""Leakage-safe chronological evaluation of simple 1X2 baselines.

Predictions for every kickoff timestamp are produced before any result at that
timestamp is added to the training history. This makes simultaneous fixtures
share exactly the same information set.
"""
import argparse
import json
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_data import validate_fixtures

OUTCOMES = ("H", "D", "A")
UNIFORM = {key: 1 / 3 for key in OUTCOMES}
MIN_GROUP_MATCHES = 30


def parse_kickoff(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"kickoff timestamp must include timezone: {value!r}")
    return parsed


def load_matches(paths):
    matches = []
    seen_ids = set()
    for path in paths:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        validate_fixtures(data)
        archive = data.get("archive") or {}
        for match in data["matches"]:
            if match.get("status") != "FINISHED":
                continue
            score = (match.get("score") or {}).get("fullTime") or {}
            home, away = score.get("home"), score.get("away")
            if (not isinstance(home, int) or isinstance(home, bool) or home < 0
                    or not isinstance(away, int) or isinstance(away, bool) or away < 0):
                continue
            match_id = str(match["id"])
            if match_id in seen_ids:
                raise ValueError(f"duplicate match id across archives: {match_id}")
            seen_ids.add(match_id)
            matches.append({
                "id": match_id,
                "kickoff": parse_kickoff(match["utcDate"]),
                "competition": match["competition"]["code"],
                "season": archive.get("seasonStartYear"),
                "outcome": "H" if home > away else "A" if home < away else "D",
                "btts": home > 0 and away > 0,
                "over_2_5": home + away >= 3,
            })
    if not matches:
        raise ValueError("no finished matches with valid full-time scores were found")
    return sorted(matches, key=lambda item: (item["kickoff"], item["id"]))


def expanding_prior(counts, alpha=1.0):
    total = sum(counts.values())
    denominator = total + alpha * len(OUTCOMES)
    return {key: (counts[key] + alpha) / denominator for key in OUTCOMES}


def calibration_summary(observations, bins=10):
    """One-vs-rest reliability bins and expected calibration error."""
    grouped = [[] for _ in range(bins)]
    for probability, observed in observations:
        index = min(int(probability * bins), bins - 1)
        grouped[index].append((probability, float(observed)))
    total = len(observations)
    result = []
    ece = 0.0
    for index, values in enumerate(grouped):
        if not values:
            continue
        count = len(values)
        mean_probability = sum(item[0] for item in values) / count
        observed_frequency = sum(item[1] for item in values) / count
        ece += count / total * abs(mean_probability - observed_frequency)
        result.append({
            "bin": index,
            "count": count,
            "mean_predicted_probability": mean_probability,
            "observed_frequency": observed_frequency,
        })
    return {"expected_calibration_error": ece if total else None, "bins": result}


def multiclass_calibration(rows, probability_key):
    return {
        outcome: calibration_summary([
            (row[probability_key][outcome], row["actual"] == outcome) for row in rows
        ])
        for outcome in OUTCOMES
    }


def wilson_interval(successes, total, z=1.959963984540054):
    """Return a two-sided 95% Wilson score interval for a binomial proportion."""
    if total == 0:
        return None
    proportion = successes / total
    z_squared = z * z
    denominator = 1 + z_squared / total
    center = (proportion + z_squared / (2 * total)) / denominator
    margin = (z / denominator) * math.sqrt(
        proportion * (1 - proportion) / total + z_squared / (4 * total * total)
    )
    return {"lower": max(0.0, center - margin), "upper": min(1.0, center + margin)}


def score_binary_predictions(rows, probability_key, outcome_key):
    if not rows:
        return {"matches": 0, "accuracy": None, "accuracy_confidence_interval_95": None,
                "brier": None, "log_loss": None, "calibration": calibration_summary([])}
    correct = 0
    brier_total = 0.0
    log_loss_total = 0.0
    observations = []
    for row in rows:
        probability = row[probability_key]
        actual = bool(row[outcome_key])
        correct += (probability >= 0.5) == actual
        brier_total += (probability - float(actual)) ** 2
        clipped = min(max(probability, 1e-15), 1 - 1e-15)
        log_loss_total -= math.log(clipped if actual else 1 - clipped)
        observations.append((probability, actual))
    count = len(rows)
    return {
        "matches": count,
        "accuracy": correct / count,
        "accuracy_confidence_interval_95": wilson_interval(correct, count),
        "brier": brier_total / count,
        "log_loss": log_loss_total / count,
        "calibration": calibration_summary(observations),
    }


def score_predictions(rows, probability_key):
    if not rows:
        return {"matches": 0, "accuracy": None, "accuracy_confidence_interval_95": None,
                "brier": None, "log_loss": None,
                "calibration": multiclass_calibration([], probability_key)}
    correct = 0
    brier_total = 0.0
    log_loss_total = 0.0
    for row in rows:
        actual = row["actual"]
        probs = row[probability_key]
        predicted = max(OUTCOMES, key=lambda key: probs[key])
        correct += predicted == actual
        brier_total += sum((probs[key] - (1.0 if key == actual else 0.0)) ** 2 for key in OUTCOMES)
        log_loss_total -= math.log(max(probs[actual], 1e-15))
    count = len(rows)
    return {
        "matches": count,
        "accuracy": correct / count,
        "accuracy_confidence_interval_95": wilson_interval(correct, count),
        "brier": brier_total / count,
        "log_loss": log_loss_total / count,
        "calibration": multiclass_calibration(rows, probability_key),
    }


def evaluate(matches, alpha=1.0):
    """Return one prediction per match, with no same-time or future leakage."""
    history = Counter()
    binary_history = {"btts": Counter(), "over_2_5": Counter()}
    predictions = []
    index = 0
    while index < len(matches):
        kickoff = matches[index]["kickoff"]
        end = index
        while end < len(matches) and matches[end]["kickoff"] == kickoff:
            end += 1
        prior = expanding_prior(history, alpha)
        binary_priors = {
            market: (counts[True] + alpha) / (sum(counts.values()) + 2 * alpha)
            for market, counts in binary_history.items()
        }
        for match in matches[index:end]:
            predictions.append({
                "match_id": match["id"],
                "kickoff": match["kickoff"].isoformat(),
                "competition": match["competition"],
                "season": match["season"],
                "actual": match["outcome"],
                "prior_1x2": dict(prior),
                "uniform_1x2": dict(UNIFORM),
                "btts": match["btts"],
                "over_2_5": match["over_2_5"],
                "prior_btts": binary_priors["btts"],
                "uniform_btts": 0.5,
                "prior_over_2_5": binary_priors["over_2_5"],
                "uniform_over_2_5": 0.5,
                "history_matches": sum(history.values()),
            })
        for match in matches[index:end]:
            history[match["outcome"]] += 1
            binary_history["btts"][match["btts"]] += 1
            binary_history["over_2_5"][match["over_2_5"]] += 1
        index = end
    return predictions


def stratified_metrics(predictions):
    """Score each competition-season independently to expose pooled-metric masking."""
    groups = {}
    for row in predictions:
        key = (row["competition"], row["season"])
        groups.setdefault(key, []).append(row)
    report = {}
    for (competition, season), rows in sorted(
        groups.items(), key=lambda item: (item[0][0], str(item[0][1]))
    ):
        key = f"{competition}:{season if season is not None else 'unknown'}"
        report[key] = {
            "competition": competition,
            "season": season,
            "matches": len(rows),
            "sample_size": {
                "minimum_matches_for_interpretation": MIN_GROUP_MATCHES,
                "status": "meets_minimum" if len(rows) >= MIN_GROUP_MATCHES else "below_minimum",
                "warning": None if len(rows) >= MIN_GROUP_MATCHES else (
                    f"Only {len(rows)} matches; treat metrics as descriptive, not reliable evidence."
                ),
            },
            "metrics": {
                "expanding_prior_1x2": score_predictions(rows, "prior_1x2"),
                "uniform_1x2": score_predictions(rows, "uniform_1x2"),
                "btts": {
                    "expanding_prior": score_binary_predictions(rows, "prior_btts", "btts"),
                    "uniform": score_binary_predictions(rows, "uniform_btts", "btts"),
                },
                "over_2_5": {
                    "expanding_prior": score_binary_predictions(rows, "prior_over_2_5", "over_2_5"),
                    "uniform": score_binary_predictions(rows, "uniform_over_2_5", "over_2_5"),
                },
            },
        }
    return report


def build_report(matches, predictions, alpha=1.0):
    return {
        "schemaVersion": 1,
        "evaluation": "expanding_chronological_walk_forward",
        "target_markets": ["1X2", "BTTS", "over_2_5"],
        "training_policy": (
            "Only FINISHED matches with kickoff strictly earlier than the evaluated "
            "kickoff are used; simultaneous kickoffs are evaluated as one batch."
        ),
        "baseline": f"expanding_global_outcome_frequency_laplace_alpha_{alpha:g}",
        "matches_loaded": len(matches),
        "matches_evaluated": len(predictions),
        "date_from": matches[0]["kickoff"].isoformat(),
        "date_to": matches[-1]["kickoff"].isoformat(),
        "stratified_metrics": stratified_metrics(predictions),
        "metrics": {
            "expanding_prior_1x2": score_predictions(predictions, "prior_1x2"),
            "uniform_1x2": score_predictions(predictions, "uniform_1x2"),
            "binary_markets": {
                "btts": {
                    "expanding_prior": score_binary_predictions(predictions, "prior_btts", "btts"),
                    "uniform": score_binary_predictions(predictions, "uniform_btts", "btts"),
                },
                "over_2_5": {
                    "expanding_prior": score_binary_predictions(predictions, "prior_over_2_5", "over_2_5"),
                    "uniform": score_binary_predictions(predictions, "uniform_over_2_5", "over_2_5"),
                },
            },
        },
        "predictions": predictions,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+", help="validated season archive JSON files")
    parser.add_argument("--alpha", type=float, default=1.0, help="Laplace smoothing strength (default: 1)")
    parser.add_argument("--output", help="write the full evaluation report to this JSON file")
    args = parser.parse_args(argv)
    if not math.isfinite(args.alpha) or args.alpha <= 0:
        parser.error("--alpha must be a finite positive number")
    try:
        matches = load_matches(args.archives)
        predictions = evaluate(matches, args.alpha)
        report = build_report(matches, predictions, args.alpha)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            temporary = output.with_suffix(output.suffix + ".tmp")
            temporary.write_text(rendered, encoding="utf-8")
            temporary.replace(output)
        print(json.dumps({"matches_loaded": report["matches_loaded"],
                          "matches_evaluated": report["matches_evaluated"],
                          "date_from": report["date_from"], "date_to": report["date_to"],
                          "metrics": report["metrics"]}, ensure_ascii=False, indent=2))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"WALK-FORWARD EVALUATION FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
