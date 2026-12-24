# Multi-season walk-forward evaluation

The first evaluation runner establishes a conservative, reproducible 1X2 baseline.
It reads one or more validated historical season archives and writes a private
local JSON report; it does not change the public fixtures feed, website, or
forecast behaviour.

## Run

```bash
python scripts/walk_forward_eval.py data/history/PL-2022.json data/history/PL-2023.json data/history/PL-2024.json --output reports/walk-forward-1x2.json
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
- The initial prior is uniform through Laplace smoothing.
- The report records each prediction's prior-history count for auditability.

## Baselines and metrics

The expanding prior predicts the historical global home/draw/away outcome
frequencies with Laplace smoothing (alpha defaults to 1). It is compared with
a constant uniform 1/3–1/3–1/3 baseline. Both report accuracy, multiclass
Brier score (mean sum of three squared probability errors; range 0–2), and
log loss. Lower Brier/log loss are better; higher accuracy is better.

This is a deliberately simple reference baseline, not a production model.
It does not yet include team-strength features, bookmaker odds, calibration
curves, BTTS/totals markets, or uncertainty intervals. Do not interpret these
metrics as evidence of predictive edge until enough independent seasons have
been evaluated and market baselines are added.
