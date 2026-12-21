# TOTO ANALYTICS Intelligence — Phase 1

## Included
- Transparent home/away Poisson baseline using completed matches from the same competition.
- Minimum-history gates: inadequate data yields a skipped fixture, never a fabricated probability.
- Local preview command writing data/forecasts-preview.json; not wired into the public website.
- Forecast model/version and evaluation tables for future auditable backtests.
- Unit tests for probability normalization, invalid inputs, and insufficient history.

## Run locally
\`\`\`bash
python -m unittest discover -s tests/python -v
python scripts/validate_data.py
python scripts/build_forecasts.py
\`\`\`

The preview is experimental and uncalibrated. The current fixtures window is short; the minimum-history gate will likely skip most or all matches.

## PostgreSQL bootstrap
1. Provision PostgreSQL outside GitHub Pages.
2. Apply database/schema.sql.
3. Apply database/migrations/002_forecast_governance.sql.
4. Install the optional driver: python -m pip install -r requirements-db.txt.
5. Set DATABASE_URL in a trusted environment or protected deployment secret.
6. Run python scripts/import_postgres.py.

This importer is idempotent for canonical competition/team/match rows. Each run appends an observation to match_snapshots. It does not fetch historical seasons.

## Model definition
For each competition, estimate home/away scoring baselines from completed matches. Team home/away attack and defence rates are shrunk toward league averages with a five-match prior. Independent Poisson scorelines are aggregated into 1X2, BTTS, and over-2.5 probabilities.

## Release gates
- No calibration or walk-forward backtest has been completed.
- No player, lineup, injury, xG, odds, rest-days, or schedule-strength inputs.
- Independent Poisson does not model low-score correlation.
- Do not publish forecast cards until a historical dataset, leakage-safe evaluation, calibration report, and model monitoring exist.
