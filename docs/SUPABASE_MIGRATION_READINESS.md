# VAYRAI — Supabase PostgreSQL deployment plan

**Status: schema prepared in GitHub; NOT provisioned, migrated, or activated.**
The current FastAPI runtime is still SQLite. The operator must not treat a
new Supabase project or an imported table as proof the whole app is using
Postgres. No PayPal production entitlements may be switched on during this work.

## 1. Connect Supabase

Install/authorize the **Supabase** ChatGPT app using Settings -> Plugins or
the previous Supabase connection suggestion. Authorization is a separate
user action. If you prefer, visit https://supabase.com/dashboard, register an
account and create a project in the dashboard. The project is NOT yet created
by this repository.

For a new project:
- Name it `vayrai-staging` (separate from production, so do not add customers).
- Choose a database region near the Render deployment (currently Virginia,
  US), considering data residency and your applicable customer privacy rules.
- Use a unique strong database password, enable MFA, and keep provider access
  and payment identity details private.
- Choose a plan consciously; free service limits, quotas and backup
  availability depend on the actual current account/plan. Do not buy paid
  compute or storage without approval.

Official: https://supabase.com/docs/guides/database/connecting-to-postgres

## 2. Configure a private, server-only database schema

Inspect `supabase/migrations/20261208_000001_vayrai_private_core.sql`.
It creates seven initial tables under `vayrai_private`, not `public`:
tenants, audit_requests, leads, webhook_events, payment_receipts,
growth_director_cycles, and growth_director_drafts.

The migration explicitly blocks `anon`, `authenticated`, and `PUBLIC`
access, and enables RLS. Keep `vayrai_private` **out of the exposed schemas**
in Supabase API settings. A Postgres owner or bypass-RLS credential must
remain server-only. Never embed a secret/service-role key in browser code.

Run the reviewed migration against the **staging** project first, in the
Supabase SQL Editor. There is no automatic live migration. Review the
project's Database > Tables and Security Advisor afterwards.

## 3. Obtain the actual PostgreSQL connection string

In Supabase Dashboard -> your project -> **Connect**, copy a suitable
PostgreSQL URI. For long-lived Render connections, Supabase documents
session pooling or a direct connection; the direct hostname is IPv6-only
on some configurations, so the pooled URI can be preferable where IPv4
is required. Confirm the actual connectivity and TLS settings for the
chosen region and compute plan.

Never paste database credentials into a chat, GitHub commit, screen
recording, public website, or a generated URL. Store the connection string
only in Render service **Environment** or a vetted secrets manager.
If adding an environment variable during staging, choose the
non-operative name `SUPABASE_DATABASE_URL`; the app currently ignores it.
**Do not** repurpose `DATABASE_PATH` to hold a PostgreSQL URI: current
source uses sqlite3.connect(DATABASE_PATH).

No Supabase auth redirect or service key is required for this
server-side schema staging.

## 4. Actual application migration (not yet implemented)

The codebase uses many SQLite-specific constructs in app/main.py,
app/autonomy.py, app/workforce.py, app/nexus.py and others:
- sqlite3.Row and positional question-mark SQL binds
- `PRAGMA` and `sqlite_master`
- `executescript`, `BEGIN IMMEDIATE`, `INSERT OR IGNORE`
- SQLite-specific idempotency / unique constraints
- local background jobs, audit logs and subscription ledger

Therefore the seven staging tables do not cover the full existing app
schema. A verified new PostgreSQL adapter and remaining migrations are
needed before any switch. Supabase Auth cannot silently replace existing
one-time portal access; that is a separate product/security migration.

Required sequence:
1. Inventory full SQLite schema + current row counts and identify PII.
2. Freeze writes for a controlled staging migration or implement verified
   dual-write/snapshot and catch-up; first preserve a recoverable backup.
3. Expand versioned PG migrations for every app module.
4. Implement a Postgres backend/queries and worker concurrency controls.
5. Enforce cross-tenant isolation and test payment/webhook idempotency.
6. Import staging data with reconciled row counts and masked test PII.
7. Perform backups, an actual restore test, TLS/connectivity, failure
   recovery and load tests.
8. Prove end-to-end signup, $300 billing **in PayPal sandbox**, cancellation,
   access expiry, audit workflows, customer deletion and data retention.
9. Only with explicit launch approval and payment readiness can production
   settings be changed.

## 5. Privacy and anonymity

Users can see VAYRAI branding without the founder appearing publicly.
Supabase project identity, service login, registered business data and
payment-provider verification can still require real information privately.

Do not flip `PRIVACY_TERMS_APPROVED`, `DATABASE_BACKUP_VERIFIED`,
`PAYPAL_WEBHOOK_TESTED`, `PAYPAL_BILLING_RECONCILED`, or payment-enablement
flags until the real checks have passed.

Official security references:
- https://supabase.com/docs/guides/database/postgres/row-level-security
- https://supabase.com/docs/guides/deployment/going-into-prod
- https://supabase.com/docs/guides/platform/backups
