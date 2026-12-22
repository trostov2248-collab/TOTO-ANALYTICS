# Historical match archive

The live fixture job requests only a rolling date window. Historical model research must use a separate archive and must not overwrite `data/fixtures.json`.

## Download one competition season

Install the development dependencies and set `FOOTBALL_DATA_TOKEN` in your local shell (never commit it):

```bash
python -m pip install -r requirements-dev.txt
export FOOTBALL_DATA_TOKEN="your-token"
python scripts/backfill_history.py --competition PL --season 2023
```

The example requests the 2023/24 Premier League season by its start year. The default output is `data/history/PL-2023.json`. The command:
- requests one competition and one season per invocation;
- stores completed matches only by default;
- validates the normalized snapshot against the project schema;
- refuses to write an empty archive;
- writes atomically and never changes the public rolling fixture JSON.

To include non-finished fixtures explicitly, pass `--include-non-finished`. A custom destination can be supplied with `--output path/to/file.json`.

## Coverage and credentials

Provider access is authoritative: a valid token does not guarantee that every competition/season is available on its subscription. HTTP errors are surfaced; the script does not try to bypass provider restrictions. Start with one competition-season and inspect the returned count before planning a bulk import. Respect provider rate limits and terms; run separate requests deliberately rather than scheduling an unbounded sweep.

The script is a local archive downloader, not a hosted workflow. No API token, database URL, or database service is created by this change. Historical JSON files are research inputs and should not be committed unless their redistribution rights and repository size have been reviewed.

## Next data-quality gates

Before using an archive for model evaluation:
1. Confirm competition and season coverage and reconcile match counts against the provider.
2. Check duplicate IDs across season files and detect postponed/rescheduled fixtures.
3. Build chronological walk-forward evaluation using only information available before each kickoff.
4. Save each forecast before kickoff and report Brier score, log loss, calibration, sample size, and a simple baseline.
5. Keep competitions/seasons with insufficient coverage out of model training and evaluation.

No forecasts are published to the public site by this downloader.


## Chronological model evaluation

After downloading and validating an archive, run a leakage-safe chronological evaluation:

```bash
python scripts/evaluate_walk_forward.py data/history/PL-2023.json --output reports/PL-2023-evaluation.json
```

For each finished match, the evaluator trains only on finished matches in the same competition with a strictly earlier kickoff timestamp. Matches at the same kickoff time are excluded to avoid using results that would not have been known. It reports multiclass 1X2 Brier score and log loss, alongside a historical-frequency baseline, plus evaluated/skipped sample counts.

This is a first diagnostic, not a claim of model quality: a single season is a small sample, the current Poisson model is uncalibrated, and the baseline is calculated from the same pre-match history. Evaluate multiple seasons with a proper time split before making production decisions. No forecast output is published by this tool.
