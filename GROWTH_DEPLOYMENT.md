# Integrating the growth engine (development/staging)

1. Keep VAYRAI offline until actual domain, legal documents, merchant entity, support contact, security and production PayPal setup are approved.
2. Work from the included FastAPI application and follow the original README for Python dependencies and preview.
3. Configure a truly persistent `DATABASE_PATH` and use **one process** for SQLite staging. Do not use ephemeral data volumes for real customers.
4. Set `GROWTH_OPS_SECRET` to an unpredictable value **at least 32 characters long** (never commit secrets). To generate locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
5. Leave `GROWTH_AUTO_OPTIMIZE=false` until the privacy disclosure is completed and first-party analytics are accurately validated. Even when true, it can only adjust the two fixed headline/CTA variations.
6. Staging test: Open `/` in a browser. It assigns first-party anonymous cookies and counts one landing view per browser per experiment. Submit `/audit` with explicit consent and a valid website. Check a private aggregate status:
   `curl -H "x-vayrai-ops-key: YOUR_SECRET" https://YOUR-STAGING-HOST/internal/growth/status`
7. Test the cycle without making any optimisation change:
   `PYTHONPATH=. python scripts/daily_growth_cycle.py`
8. To run automatically, schedule that command **once per day** on a secure host with access to the same persistent DB. Production needs durable scheduling, monitoring and alerts; simply enabling an environment variable is not itself a running background task.
9. The built-in optimiser requires 150 unique visitors in each arm, at least 10 opt-in audits in the winner and non-overlapping 95% Wilson intervals. A winner receives at most 80% of new traffic; a serious decline or notification failure pauses or rolls it back.
10. Monitor compliance, backup/restore and real customer impact independently. The growth experiment counts do not constitute proof of total revenue, attribution or profit.

## Billing and messaging launch gates still mandatory

- PayPal sandbox subscription plan IDs and merchant identity; verified webhook signatures and lifecycle including cancellations, chargebacks, renewals and refunds.
- Verified sender, SPF/DKIM/DMARC, deliverability and durable notifications.
- Actual support/cancellation flows, short-lived logins and managed customer database with backup and retention controls.
- No automated external acquisition or paid ads are shipped in this package. Keep `BILLING_CHECKOUT_ENABLED=false` and `LEGAL_APPROVED=false` until independently confirmed.

## Existing API routes

- `GET /` — A/B hero page; only two reviewed variants.
- `POST /audit` — consented free-audit enquiry intake.
- `GET /internal/growth/status` — authenticated JSON business growth scorecard.
- `POST /internal/growth/optimize` — authenticated, bounded experiment decision.
- `GET /health` — preview readiness; do not expose secrets.
