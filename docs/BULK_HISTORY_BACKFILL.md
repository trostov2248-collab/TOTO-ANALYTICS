# Bulk historical backfill

Use the GitHub Actions workflow **Bulk historical backfill** to download several
football-data.org season archives in one manually started run.

1. Open **Actions → Bulk historical backfill → Run workflow**.
2. Enter comma-separated competition codes and season start years. Example:
   - competitions: `PL`
   - seasons: `2022,2023,2024`
3. Start the workflow and inspect every download/validation step.
4. Download the `historical-bulk-<run id>` artifact from the completed run.

Safety and limits:

- Maximum 3 competitions × 3 seasons (9 archives) per run.
- Requests run sequentially with a 6-second pause to reduce API rate-limit pressure.
- Every archive is written only to the workflow runner and validated before upload.
- Archives are uploaded as a 14-day artifact; they are not committed to `main`.
- The workflow does not modify `fixtures.json`, publish forecasts, or deploy the site.
- Failed or empty provider responses stop the run; no partial success is reported as complete.
- The collector verifies that the provider's competition identity matches the requested competition.
- Existing archive files are never replaced silently. The CLI requires `--force` to overwrite a file;
  inspect and preserve the previous artifact before using that option.
- The existing `FOOTBALL_DATA_TOKEN` Actions secret is required. Never paste the token into workflow inputs or chat.
