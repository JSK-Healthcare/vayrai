# Commercial launch requirements
## TLS
Download the database CA in Supabase Database Settings > SSL Configuration. Add its PEM contents in Render Environment > Secret Files as supabase-ca.crt. The probe uses /etc/secrets/supabase-ca.crt with verify-full; do not bypass TLS. Rotate any disclosed database password.
## Billing
Verify the PayPal live business account and app. Set PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET, PAYPAL_PLAN_PRO, PAYPAL_WEBHOOK_ID securely, using sandbox credentials for sandbox tests and live credentials for live configuration checks. Set APP_BASE_URL to the verified HTTPS origin. Register its /paypal/webhook URL and the events in paypal_preflight.EVENTS. With PAYPAL_PREFLIGHT_ENABLED=true, startup preflight authenticates and reads plan/webhook configuration only; no subscriptions or charges. Keep checkout off during checks.
## Release gates
Complete the PostgreSQL adapter and remaining migrations, restore verification, tenant isolation, SMTP delivery, worker heartbeat, sandbox payment/renewal/cancellation/refund/replay reconciliation, legal identity and final privacy/terms, tax/market review and security review. Do not mark flags true without real evidence. No one-time payment-link workaround.
