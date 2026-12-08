-- VAYRAI Supabase staging schema, phase 1. NOT a production cutover.
-- This is an explicitly private, server-access-only PostgreSQL schema.
-- Review before running in Supabase SQL Editor. It does not import SQLite data.
-- Do not expose these tables through PostgREST / API exposed schemas.

BEGIN;

CREATE SCHEMA IF NOT EXISTS vayrai_private;
REVOKE ALL ON SCHEMA vayrai_private FROM PUBLIC, anon, authenticated;
-- Keep privileges on new objects private by default.
ALTER DEFAULT PRIVILEGES IN SCHEMA vayrai_private
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA vayrai_private
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated;

CREATE TABLE IF NOT EXISTS vayrai_private.tenants (
    id text PRIMARY KEY,
    email text NOT NULL,
    business text NOT NULL,
    plan text NOT NULL,
    subscription_id text UNIQUE,
    status text NOT NULL DEFAULT 'pending',
    paid_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    portal_token_hash text UNIQUE,
    portal_token_expires_at timestamptz,
    public_id text UNIQUE,
    notify_email text,
    booking_url text,
    business_faq text NOT NULL DEFAULT '',
    paused boolean NOT NULL DEFAULT false,
    country_code char(2) NOT NULL DEFAULT 'US',
    CONSTRAINT tenant_email_nonempty CHECK (length(trim(email)) > 3),
    CONSTRAINT tenant_business_nonempty CHECK (length(trim(business)) > 0)
);

CREATE TABLE IF NOT EXISTS vayrai_private.audit_requests (
    id text PRIMARY KEY,
    email text NOT NULL,
    website text NOT NULL,
    business text NOT NULL,
    consent boolean NOT NULL,
    country_code char(2) NOT NULL DEFAULT 'US',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS vayrai_private.leads (
    id text PRIMARY KEY,
    tenant_id text NOT NULL REFERENCES vayrai_private.tenants(id),
    name text NOT NULL,
    email text NOT NULL,
    question text NOT NULL,
    summary text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS vayrai_private_leads_by_tenant
    ON vayrai_private.leads(tenant_id, created_at DESC);

CREATE TABLE IF NOT EXISTS vayrai_private.webhook_events (
    id text PRIMARY KEY,
    received_at timestamptz NOT NULL DEFAULT now()
);

-- This table is an immutable payment evidence ledger in the future PG adapter.
-- Never grant entitlement from a client POST or browser redirect.
CREATE TABLE IF NOT EXISTS vayrai_private.payment_receipts (
    id text PRIMARY KEY,
    tenant_id text NOT NULL REFERENCES vayrai_private.tenants(id),
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    received_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS vayrai_private_receipts_by_tenant
    ON vayrai_private.payment_receipts(tenant_id, received_at DESC);

-- The growth director's private planning state is not a public customer API.
CREATE TABLE IF NOT EXISTS vayrai_private.growth_director_cycles (
    run_day date PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL,
    audience text NOT NULL,
    topic text NOT NULL,
    metrics_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    recommendations_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    outbound_actions integer NOT NULL DEFAULT 0 CHECK (outbound_actions >= 0)
);

CREATE TABLE IF NOT EXISTS vayrai_private.growth_director_drafts (
    id text PRIMARY KEY,
    run_day date NOT NULL REFERENCES vayrai_private.growth_director_cycles(run_day),
    channel text NOT NULL,
    headline text NOT NULL,
    body text NOT NULL,
    state text NOT NULL DEFAULT 'awaiting_review',
    published_at timestamptz,
    UNIQUE(run_day, channel)
);

-- If any object is accidentally exposed through a future API configuration,
-- neither anon nor authenticated can access rows without explicit policies.
ALTER TABLE vayrai_private.tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.audit_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.webhook_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.payment_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.growth_director_cycles ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_private.growth_director_drafts ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA vayrai_private FROM PUBLIC, anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA vayrai_private FROM PUBLIC, anon, authenticated;

COMMIT;

-- STOP HERE: do not run an automatic SQLite data import or activate subscriptions.
-- A separate audited adapter, backup/restore test, permission audit, and
-- staged data reconciliation are required before any production cutover.
