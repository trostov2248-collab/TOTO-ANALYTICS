# TOTO ANALYTICS — target architecture

## Current Foundation boundary

Keep the static HTML/CSS/JavaScript site and JSON fixture snapshot. Harden ingestion, validation, status rendering, tests, and GitHub Pages deployment before introducing a server runtime.

## Target platform

- Frontend: Next.js / React for match centre, competition pages, team profiles, analytics, forecasts, and user features.
- API: FastAPI with versioned REST endpoints and explicit response schemas.
- Storage: PostgreSQL for competitions, teams, matches, match snapshots, forecasts, model versions, and ingestion runs.
- Cache and background work: Redis plus a worker queue when workload requires it.
- Data pipeline: provider adapters, normalization, validation, deduplication, ingestion, and freshness monitoring.
- Analytics: Elo and Poisson baseline models first; evaluate Dixon–Coles and ML only after reliable historical data exists.
- Observability: structured logs, error reporting, pipeline health, and data freshness dashboards.

## Forecast governance

Every published forecast must record model version, generation timestamp, input-data cutoff, probabilities, and eventual outcome. Backtests must use only information available before kickoff. Report proper scoring rules (Brier score and log loss), calibration, sample size, and evaluation period. Never imply certainty.

## Provider strategy

football-data.org remains the current fixture/results source. Before adding xG, lineups, injuries, or odds, compare coverage, historical depth, update latency, licensing, redistribution rights, and total cost. Do not display unsupported metrics.

## Migration sequence

1. Harden current JSON pipeline and UI.
2. Start PostgreSQL ingestion and preserve snapshots.
3. Build versioned API and migrate read paths.
4. Add auditable baseline forecasting and backtesting.
5. Add provider-backed advanced statistics.
6. Add accounts, favourites, alerts, and administration.
