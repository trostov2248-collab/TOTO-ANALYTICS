# Multi-season walk-forward evaluation

The evaluation runner reads one or more validated historical season archives
and writes a local JSON report. It does not change the public fixtures feed,
website, or forecast behaviour.

## Run

```bash
python scripts/walk_forward_eval.py data/history/PL-2022.json data/history/PL-2023.json data/history/PL-2024.json --output reports/walk-forward.json
```

Pass archives from different competitions/seasons as separate arguments. The
runner validates each archive using the repository fixture validator, rejects
duplicate match IDs across inputs, and evaluates completed matches with valid
full-time scores.

## Leakage controls

- Matches are ordered by their UTC kickoff timestamp.
- Every fixture with the same kickoff timestamp is predicted as one batch.
- Only completed matches with a strictly earlier kickoff contribute to the
  expanding prior. Outcomes from the current timestamp and all future matches
  are excluded.
- The report records each prediction's prior-history count for auditability.

## Markets, baselines, and metrics

The runner evaluates 1X2, BTTS (both teams to score), and Over 2.5 goals.
For 1X2 it compares an expanding global home/draw/away frequency prior with a
constant uniform 1/3–1/3–1/3 baseline. For BTTS and Over 2.5 it compares
Laplace-smoothed expanding event frequencies with a constant 0.5 baseline.
All expanding priors use only matches with strictly earlier kickoffs.

Each market reports accuracy with a two-sided 95% Wilson score interval, Brier score, and log loss. The interval quantifies binomial sampling uncertainty for accuracy only; it is not an interval for probability calibration or a season-level significance test. It also reports
10-bin reliability summaries and expected calibration error (ECE): 1X2
calibration is calculated one-vs-rest for home/draw/away; binary markets use
the predicted probability of the positive event. Lower Brier, log loss, and
ECE are better; higher accuracy is better. Calibration bins should be treated
as descriptive, especially when bin counts are small.

The Brier score for 1X2 is the mean sum of three squared probability errors
(range 0–2); binary Brier scores are mean squared probability errors (range
0–1).

The report also includes `stratified_metrics`, keyed by competition and
season (for example, `PL:2022`). Each group reports its own sample count and
the same 1X2, BTTS, and Over 2.5 metrics against the corresponding simple
baseline. These are diagnostic slices: the expanding priors still use all
strictly earlier matches in the supplied archives, so the slice measures
performance within a competition-season without pretending that training was
restricted to that slice. Every group includes a `sample_size` assessment:
fewer than 30 matches is labelled `below_minimum` with a warning that metrics
are descriptive only; 30 or more is labelled `meets_minimum`. This is a
reporting guardrail, not a statistical guarantee or a substitute for
confidence intervals and independent multi-season replication.

These are reference baselines, not production models. They do not yet include
team-strength features, bookmaker odds, margin removal, uncertainty intervals,
or robust season-by-season significance analysis. Do not interpret them as
evidence of predictive edge until a sufficiently broad archive has been
collected and independently evaluated.
