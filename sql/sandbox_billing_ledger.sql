-- Isolated PayPal sandbox evidence only. No live customer tables or secrets.
CREATE ROLE vayrai_sandbox_ledger NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE SCHEMA vayrai_sandbox_billing;
REVOKE ALL ON SCHEMA vayrai_sandbox_billing FROM PUBLIC, anon, authenticated, service_role;
CREATE TABLE vayrai_sandbox_billing.subscriptions (
  id text PRIMARY KEY CHECK (id ~ '^I-[A-Za-z0-9-]{1,90}$'),
  plan text NOT NULL CHECK (plan = 'professional'),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE vayrai_sandbox_billing.events (
  event_id text PRIMARY KEY CHECK (length(event_id) BETWEEN 1 AND 120),
  kind text NOT NULL CHECK (length(kind) BETWEEN 1 AND 100),
  subscription_id text,
  sale_id text,
  payment_valid boolean NOT NULL DEFAULT false,
  received_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON vayrai_sandbox_billing.events(subscription_id);
CREATE INDEX ON vayrai_sandbox_billing.events(sale_id);
ALTER TABLE vayrai_sandbox_billing.subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE vayrai_sandbox_billing.events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA vayrai_sandbox_billing FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA vayrai_sandbox_billing TO vayrai_sandbox_ledger;
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA vayrai_sandbox_billing TO vayrai_sandbox_ledger;
CREATE POLICY sandbox_sub_read ON vayrai_sandbox_billing.subscriptions FOR SELECT TO vayrai_sandbox_ledger USING (true);
CREATE POLICY sandbox_sub_insert ON vayrai_sandbox_billing.subscriptions FOR INSERT TO vayrai_sandbox_ledger WITH CHECK (true);
CREATE POLICY sandbox_event_read ON vayrai_sandbox_billing.events FOR SELECT TO vayrai_sandbox_ledger USING (true);
CREATE POLICY sandbox_event_insert ON vayrai_sandbox_billing.events FOR INSERT TO vayrai_sandbox_ledger WITH CHECK (true);
