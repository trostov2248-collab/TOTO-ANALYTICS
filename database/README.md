# PostgreSQL data model

This is a design artifact for the next platform phase; Foundation does not provision a database.

- \`competitions\`: provider-backed competition catalogue.
- \`teams\`: provider-backed team catalogue.
- \`matches\`: latest known state of each fixture, upserted by \`external_id\`.
- \`match_snapshots\`: append-only history of kickoff, status, and score changes.
- \`data_ingestion_runs\`: operational history of source imports.

All event times use \`TIMESTAMPTZ\`; the application stores UTC instants and applies the configured display timezone at presentation time. Keep provider identifiers as text to avoid coupling the database to one provider's numeric ID format.

When ingestion is implemented, write the current match and its snapshot in one transaction. Avoid inserting an identical snapshot when no tracked fields changed. Backfill history only from a licensed historical source; current fixture snapshots cannot reconstruct past states.
