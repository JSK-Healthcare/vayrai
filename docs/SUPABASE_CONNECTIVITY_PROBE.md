# Staging connectivity probe

When SUPABASE_DATABASE_URL is present, the web service runs a read-only background check at startup using the Shared Pooler session endpoint (5432), with certificate and hostname verification. It checks the seven private tables and RLS flags without reading customer rows or writing to PostgreSQL. It logs a fixed VAYRAI_SUPABASE_PROBE status, never the URI or error details. No public endpoint exposes the result. Missing or invalid configuration does not interrupt SQLite startup.

This supersedes the previous statement that the environment variable is entirely unused: it is now used only for connectivity testing, not application persistence. The production SQLite database, payment configuration, and worker remain unchanged. The worker does not need a database URI until its adapter is ready. Before any production cutover, use a least-privilege application role, complete all schema and query migrations, and test isolation, backups and restoration.
