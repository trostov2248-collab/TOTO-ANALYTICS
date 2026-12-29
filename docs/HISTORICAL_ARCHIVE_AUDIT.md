# Historical archive audit

Run a read-only inventory of local season archives before selecting data for model research:

```bash
python scripts/audit_history.py --directory data/history
python scripts/audit_history.py --directory data/history --output reports/history-coverage.json
```

The audit scans only top-level `*.json` files in the chosen directory. Each candidate is passed through the same fixture/schema validator used by the collector. It reports competition-season coverage, match counts and date bounds, invalid files, and match IDs repeated across different archives.

In addition to schema checks, every match must carry the competition code declared by its archive, and each kickoff date must fall within the archive's declared inclusive `dateFrom` / `dateTo` range. Reversed date ranges are rejected. This prevents a mixed-competition or truncated/mislabelled archive from silently appearing as valid coverage.

Exit status is non-zero when any archive is invalid, the directory is missing or contains no top-level JSON archives, or a match ID appears in multiple archive files. The JSON report includes `directoryExists` so automation can distinguish an unavailable archive directory from a valid but empty inventory.

This is a coverage inventory, not proof that the provider returned every match in a season. Compare counts and date ranges with provider coverage before evaluation; inspect postponements and season boundaries separately. The command never downloads data, changes archive files, writes to the public fixtures snapshot, or publishes reports to the website. Keep generated reports and historical archives out of public deployment unless explicitly reviewed.
