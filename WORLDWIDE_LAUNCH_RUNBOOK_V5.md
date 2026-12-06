# VAYRAI — Worldwide launch runbook (v5)

## What can launch when

- **Public website and opt-in audits:** can be made reachable worldwide once a real HTTPS hostname, hosting, published privacy policy and business contact are configured.
- **Live USD subscriptions:** blocked until VAYRAI PayPal Business credentials, plan IDs, webhook verification, recurring renewal/cancellation tests, security review and market-specific checks are complete.
- **No live activation is being asserted.** Domain registration, hosting and merchant configuration are user-owned services and have not yet been completed.

## Global market model

- English site and 249 ISO country codes plus an Other option for enquiries.
- USA primary acquisition market, target 70% of qualified requests from US businesses.
- $199 and $399 per month in USD; no automatic FX or local tax calculation.
- Countries are grouped for interface convenience only. A country appearing in the list says NOTHING about legal or merchant billing eligibility.
- Payment enablement is intersection of **verified PayPal buyer country codes** and **compliance-approved codes** minus blocked codes. Do not use wildcard values or pretend a single review suffices globally.
- At the point of subscription, the system creates a PayPal approval request only if an eligible country and a fully configured payment environment are present. PayPal may still reject a buyer and no account should activate on a redirect alone.

## Necessary owner actions

1. Register the domain through Afrihost, verify US brand usage, and point DNS to secure hosting.
2. Connect a dedicated, verified merchant PayPal Business account and create USD recurring plans. Store all credentials only in hosting secrets.
3. Verify the actual supported buyer markets, refund obligations, billing terms, applicable tax collection and privacy law with appropriate advisers. Populate the two country approval lists; exclude unsupported markets.
4. Set up reliable transactional email and authentication; carry out penetration test, backups, restoration, and incident notification tests.
5. Replace the inherited 32-day subscription payment heuristic with provider-reconciled paid-through dates before any real payments. Reconcile renewals, reversals and subscription status server-side.
6. Test Sandbox subscription approval, initial charge, renewal, cancellation, suspension, reversal, invalid webhook, wrong currency, wrong plan and cross-tenant data access.
7. Run `PYTHONPATH=. pytest -q tests/`; run `PYTHONPATH=. python -m scripts.preflight`; the latter MUST be green from actual evidence before going live.

## First go-live environment template (values illustrative, NOT approval)

```ini
APP_BASE_URL=https://your-owned-domain.com
APP_ENV=production
PRIMARY_MARKET=US
PAID_MARKET_MODE=verified_global
PAYPAL_BUYER_MARKETS_VERIFIED=US,CA,GB,AU,NZ,IE
COMPLIANCE_PAID_MARKETS_APPROVED=US,CA,GB,AU,NZ,IE
BLOCKED_PAID_MARKETS=
INTERNATIONAL_MARKETS_REVIEWED=false
PAYPAL_MARKETS_VERIFIED=false
BILLING_CHECKOUT_ENABLED=false
PAYPAL_MODE=sandbox
```

These example country codes are NOT a representation that those jurisdictions are verified or supported. Do not copy them into a production approval without completing the review.

## Commercial marketing controls

Consent-first mailing in all countries; do not send purchased-list campaigns. No fake location pages, fake case studies, or misleading results. Daily email limit and AI usage limits remain active.

## Explicit gap before accepting real money

The pre-existing webhook handling uses a temporary 32-day paid entitlement from each sale notification. This is **not production-grade billing reconciliation**. No user country claim proves actual payer residence. Fix and independently test these gaps prior to enabling live billing.
