# PostgreSQL staging integration

This branch does NOT change the active SQLite runtime, worker, billing or public site. The isolated `vayrai_runtime_stage` schema in the VAYRAI Supabase staging project has 44 tables with RLS and no API-role grants. The previously established seven-table `vayrai_private` schema remains separate.

## Rehearsal

The production Render service already has the project's server-side connection URI and official CA file. The migration tool requires the exact VAYRAI project, session pooler and verify-full TLS. Never print or copy secrets into GitHub.

After review, merge and deploy the helper code with billing and worker external actions disabled. In Render Shell, run:

```bash
python -m scripts.migrate_sqlite_stage "$(ls -t /var/data/backups/vayrai-*.sqlite3 | head -n 1)"
```

Default is rollback, after matching columns and all rows for all 44 tables. It refuses a nonempty target or existing source identity rows until sequence reconciliation is implemented. It does not overwrite source or target. Only after a successful rehearsal and a fresh controlled snapshot should the operator consider the explicit staging-only --commit option.

The adapter exposes a SQLite-shaped row and execute interface. It maps audited upserts, positional binds and explicit write transactions; it does not perform DDL. It remains unconnected to the active runtime. Before integrating it, audit all SQL statements, error handling/transaction behavior, concurrency, startup/seed behavior, health/backup checks, and all 44 table columns and constraints. Add integration tests against actual PostgreSQL, including tenant isolation, payment replay, quota enforcement, job leases, rollback and worker recovery. Do not rely on unit tests or successful connectivity alone for production cutover.

Keep the production SQLite database and backups intact. Require an off-site recovery rehearsal, isolated sandbox subscription lifecycle, legal/privacy reviews, and explicit commercial activation gates before enabling real payments or external customer actions. No additional hosting or AI costs are authorized.
