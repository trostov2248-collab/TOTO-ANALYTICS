# Historical archive audit

Run a read-only inventory of local season archives before selecting data for model research:

```bash
python scripts/audit_history.py --directory data/history
python scripts/audit_history.py --directory data/history --output reports/history-coverage.json
```

The audit scans only top-level `*.json` files in the chosen directory. Each candidate is passed through the same fixture/schema validator used by the collector. The report lists valid competition-season files, match counts and date bounds, invalid files, and match IDs repeated across different archives.

Exit status is non-zero when any archive is invalid or a match ID appears in multiple archive files. A missing directory is reported as an empty inventory so a fresh checkout can be audited without creating archive data.

This is a coverage inventory, not proof that the provider returned every match in a season. Compare counts and date ranges with provider coverage before evaluation; inspect postponements and season boundaries separately. The command never downloads data, changes archive files, writes to the public fixtures snapshot, or publishes reports to the website. Keep generated reports and historical archives out of public deployment unless explicitly reviewed.
