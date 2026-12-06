# VAYRAI — Domain-to-Launch Runbook

## Phase 0 — Work now, before a domain

- Keep the approved VAYRAI name and navy/blue/turquoise/teal/green visual direction.
- Run the app in preview mode, test website on desktop/mobile, confirm wording and standard offers.
- Review `docs/SAFETY_ENGINE_V3.md` and the existing draft terms/privacy text.
- Confirm the legal entity and whether VAYRAI will be registered as a separate company.
- Review `docs/GROWTH_SYSTEM_V3.md` for which automated actions are actually supported.
- Run `PYTHONPATH=. pytest -q tests/` and `PYTHONPATH=. python -m scripts.preflight`.

## Phase 1 — After acquiring the .com domain on Afrihost

- Confirm domain availability and US marketing-related trademark conflicts before purchase.
- Point Afrihost DNS to a Python-capable application host; DNS records depend on the chosen provider.
- Use an HTTPS/TLS reverse proxy with WAF/rate-limiting; keep the app server bound privately.
- Host with **persistent database storage** and valid automatic backups. Static Netlify hosting alone cannot run this Python application and SQLite worker.
- Set a valid `APP_BASE_URL=https://...`, production secret values and appropriate monitored admin access.
- Keep `/internal/*` off the public internet or behind a strict private network and access controls.
- Verify the published public pages, sitemap, feed, forms, email deliverability and content against the real legal information.

## Phase 2 — Subscription and identity

- Create a dedicated verified VAYRAI PayPal Business merchant account, not the JSK Healthcare shop's account.
- Create PayPal sandbox application, two matching monthly USD plans ($199/$399), and webhook ID.
- Test real billing event specimens per https://developer.paypal.com/docs/subscriptions/reference/webhooks/ .
- **Replace the inherited +32-day entitlement fallback** with a reconciliation procedure tied to the actual subscription billing calendar and status. Until then, do not enable live charge collection.
- Implement and verify reliable self-service cancellation and refunds appropriate to the contract. Require idempotent, end-to-end tests and accurate end-of-term handling.
- Review magic-link/session security and change to secure authenticated sessions before handling production customers.
- Verify receipt/invoice identity, FX handling, refund and chargeback evidence, South African tax/VAT treatment and applicable US sales taxes.

## Phase 3 — First autonomous pilot

- Configure SMTP and verify sender domain through SPF, DKIM and DMARC.
- Enable only one capability at a time using feature switches and record the result.
- Start with `AUTONOMY_ENABLED=true`, `AUTONOMY_KILL_SWITCH=false`, keeping other external side effects OFF.
- Test an actual consented free-audit signup, stored report, opt-in AI behaviour and delivery.
- If educational nurturing is enabled, separately test explicit checkbox consent, confirmation, every unsubscribe link, the verified physical sender address, suppression of previously unsubscribed contacts, and daily sending caps. No cold outreach is implemented.
- Test client lead notifications for an active sandbox tenant and ensure an expired/cancelled tenant receives none.
- Confirm no duplicate emails after worker interruption and successful identification of uncertain outcomes.
- Enable reviewed organic content after legal approval. Four articles are staged at weekly intervals, not bulk-published.
- Use `PYTHONPATH=. python -m scripts.worker --loop --interval 60` only on the provisioned persistent host.

## Phase 4 — Gradual autonomous acquisition

- Publish VAYRAI's useful content, submit the sitemap via verified Search Console ownership, and track actual first-party visitor-to-audit conversions.
- Grow through lawful opt-in channels and referrals. Do not purchase traffic or spam businesses without a separately authorised, compliant campaign plan.
- Use the built-in A/B optimiser only after both sides have enough genuine traffic and audit conversions.
- Track customer satisfaction, notification reliability, real payments and churn before scaling onboarding.

## Hard STOP conditions

- Any unexpected payment status, disputed payment, leaked secret, missing consent, cross-tenant access, unverified AI claim, email delivery uncertainty or unexpectedly high cost triggers a stop on the affected agent.
- Use the authenticated `/internal/autonomy/emergency-stop` control to pause new jobs immediately; `AUTONOMY_KILL_SWITCH=true` also blocks jobs after service configuration reload and `BILLING_CHECKOUT_ENABLED=false` to stop new checkout attempts.
- Do not set `LEGAL_APPROVED`, `PRIVACY_TERMS_APPROVED` or `PAYPAL_BILLING_RECONCILED` true unless the underlying review was genuinely completed.

## Environment variables

See `.env.example`. Credentials belong in the hosting secret manager. Never upload `.env` or post keys into ChatGPT. Run `scripts.preflight` after configuring secrets; it names outstanding categories but does not display values.

## Operational cost reality

The code has no licence charge from this artifact. The Afrihost domain, application host, transactional email, PayPal fees and AI usage are not necessarily free. Select free tiers only if persistent storage, reliability, terms and payment acceptance needs are supported. Avoid premium tools until the first paying customer demonstrates demand.
