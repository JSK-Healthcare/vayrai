# VAYRAI — Worldwide English, US-First Foundation v5

**Your Growth. Automated.**  
US-facing, general-industry, blue/teal/turquoise/green branded self-service AI lead automation platform.

## What exists today

A locally executable FastAPI application based on the earlier VAYRAI Growth OS, now upgraded with:

- **Self-service acquisition funnel**: free automation-review request, explicit data-processing consent, optional separate AI recommendation opt-in, packaged USD subscription tiers, and client onboarding.
- **Durable, auditable agent worker**: SQLite-backed tasks, idempotency keys, processing caps, expired-worker detection, review/dead-letter states, circuit-like restrictions, and an emergency kill switch. Existing business-critical actions are not delegated to an unconstrained AI model.
- **Opt-in Audit Agent**: prepares an accurate preliminary automation opportunity checklist from the prospect's submitted information. It explicitly states that no website was inspected. Optional OpenAI Responses API recommendation is OFF until an eligible account, consent, legal basis, and spend controls are configured. Opt-in report emails are transactional and gated.
- **Client Delivery Agent**: customer lead intake produces a durable notification task instead of sending email from the website request. Only active paid customer accounts can receive client notifications, and uncertain send results are not blindly retried.
- **Consent-based Nurture Agent**: separate optional marketing consent, double opt-in, up to three reviewed educational messages spaced one week apart, stable one-click unsubscribe links, real physical sender address requirement and a configurable daily cap. Cold email is not implemented.
- **Content Agent**: a small, editorially reviewed library of four original general-industry automation guides, with a maximum of one publication per week after launch authorization. It does not fabricate testimonials, create spammy location pages or post to third-party platforms.
- **Learning Agent**: anonymous A/B homepage experiment, evidence-gated promotion to an 80/20 allocation, automatic performance rollback, and bounded growth recommendations based on aggregate observations. The model cannot rewrite production code or invent results.
- **Quality & Success Agent**: real client feedback (max one rating per month), delivery failure incidents, private status, and incident list. It pauses uncertain work for reconciliation.
- **Operations Agent**: private worker CLI, operational readiness check, single-host Compose example, expiring 24-hour portal access links, user-access request route, and gated privacy retention process.
- **Brand**: approved VAYRAI color direction; responsive homepage with integrated growth visuals, plus a clean SVG favicon/mark.

This package **does not** include a domain purchase, hosted service, active AI account, business email, legal approval, PayPal credentials, booked clients, live prospecting, or live payment capture. It is a tested application foundation — not a running business.

## Run locally without payments

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate               # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
# Preview mode is the default. Do NOT turn on live-payments switches.
uvicorn app.main:app --reload
# http://127.0.0.1:8000
```

`.env` is a template. Environment variables must be exported to the process; an `.env` file alone is not loaded by `uvicorn` automatically. To use `.env` with Docker Compose, `compose.yml` uses `env_file`. To use `.env` locally, use your shell's approved secrets workflow or run `uvicorn --env-file .env` with the optional `python-dotenv` dependency installed.

## Test and preflight

```bash
PYTHONPATH=. pytest -q tests/
PYTHONPATH=. python -m scripts.worker --once
PYTHONPATH=. python -m scripts.preflight
```

The worker does nothing externally by default. The preflight check **must fail** on a fresh environment because domain, security, payment and legal prerequisites are missing. Even when all preflight flags are true, they represent attestations — independent real-world verification is still required.

## Hosted architecture (after domain acquisition)

```text
Afrihost domain DNS
  → TLS reverse proxy / WAF
     → VAYRAI FastAPI web app → persistent database
     → VAYRAI worker → durable tasks + measured growth cycle
       ├── Consent-based prospect audit → optional bounded AI → transactional email
       ├── Verified payment → self-service client provisioning
       ├── Paid client lead form → isolated lead record → verified client inbox
       ├── Preapproved useful content → /insights and /feed.xml
       └── Real performance → scorecard → preapproved A/B traffic adjustment
```

`compose.yml` is a **single-VPS testing and pilot reference**: it binds its web port to localhost and requires a proper TLS reverse proxy. SQLite is suitable only for a single reliable host with a persistent local volume. Before significant volume or any multi-node deployment, migrate to managed PostgreSQL and a robust message queue with backups, encryption and structured monitoring.

## Roles and permissions

| Agent | Automatically performs after enabled | Prohibited by code / policy |
|---|---|---|
| Acquisition | Capture consented website requests; queue preliminary audits | Buy lead lists; send unsolicited cold campaigns |
| Audit intelligence | Generate bounded, factual guidance from opted-in inputs | Claim website inspection; browse arbitrary URLs; guarantee results |
| Content | Publish one preapproved article per week when scheduled | Generate masses of unreviewed SEO pages |
| Sales funnel | Present fixed plan prices, initiate PayPal approval only when verified configuration is in place | Alter prices, issue unauthorized invoices or discounts |
| Onboarding | Release account setup links only after verified paid entitlements | Provision accounts merely on checkout redirect |
| Client delivery | Store enquiry and notify verified paying tenant | Mix customer data; send without customer consent; guess facts |
| Growth learning | Optimise allocation between two preapproved messages after sufficient real evidence | Rewrite site copy, sign contracts, buy ads or change code |
| Quality | Track failures, sentiment and incident health; pause uncertain tasks | Conceal failure or invent satisfaction data |

## Emergency controls

- `AUTONOMY_KILL_SWITCH=true`: stop all agent worker activity.
- `AUTONOMY_ENABLED=false`: preview-only worker.
- `BILLING_CHECKOUT_ENABLED=false`: no PayPal checkout requests.
- `AUDIT_EMAIL_ENABLED=false`: no automatic external audit emails.
- `CLIENT_LEAD_DELIVERY_ENABLED=false`: no client lead notification emails.
- `CONTENT_AUTOPUBLISH_ENABLED=false`: no automatic public content release.
- `OPTIN_CONFIRMATION_ENABLED=false` / `NURTURE_EMAIL_ENABLED=false`: no double opt-in invitations or educational marketing emails. Set a stable private `MARKETING_OPT_OUT_SECRET` before configuring these features, and retain it across deployments.
- `AI_AUDIT_ENABLED=false`: no external AI calls for prospects.
- `GROWTH_AUTO_OPTIMIZE=false`: no automatic A/B allocation updates.
- `LEGAL_APPROVED=false` / `PRIVACY_TERMS_APPROVED=false`: legal launch gates remain closed.

**Do not post API keys or PayPal secrets into a chat.** Use hosting secrets or a trusted private environment. Never commit `.env`.

## Where to go next

Read these in order: `docs/LAUNCH_RUNBOOK_V3.md`, `docs/GROWTH_SYSTEM_V3.md`, `docs/SAFETY_ENGINE_V3.md`. Also review `docs/LAUNCH_CHECKLIST.md` and `docs/GROWTH_DEPLOYMENT.md` inherited from v2 for limitations.

**Not production certified.** Open findings include actual PayPal subscription reconciliation (the inherited 32-day fallback must be replaced with the real verified billing calendar), cancellation/refund handling, third-party security review, durable delivery guarantees beyond single-host SQLite, session-based portal authentication, and a real private incident escalation route. The 24-hour magic links are an improvement but not a substitute for a complete production authentication system.

## NEW v4: English-speaking markets worldwide (US primary)

- English-language pages accessible internationally, including without location sharing.
- Explicit self-reported business country in lead and signup forms; US first by default.
- Worldwide country directory (249 ISO 3166-1 countries plus Other for enquiries), with US-first acquisition and English content.
- Private aggregated US vs global funnel reporting and 70% US audit-share goal (target, not forecast).
- Regional paid subscriptions **fail closed**. Only preapproved country codes become eligible after international privacy/payment/tax review. All preview-mode checkout remains disabled.
- Consent-first anonymous analytics in all jurisdictions: without explicit consent, no analytics cookies or growth events. Visitors may revoke consent in Privacy.
- Same USD pricing internationally; no false local office, exchange-rate, tax-collection or guaranteed PayPal availability claims.
- No unsolicited cold-email system. Approved opt-in workflows remain unchanged.

Read `docs/INTERNATIONAL_EXPANSION.md`. Default config in `.env.example`. Tests include opt-in measurement, international enquiry capture and country-based billing constraints.

- Added `/markets` page and sitemap entry to communicate staged availability; a necessary preference cookie remembers analytics opt-out without tracking conversions.


## NEW v5 — worldwide English and global verified subscriptions

- **The site and free audit are open in English worldwide**, with 249 country options plus Other, without guessing visitor location.
- **The USA remains the primary marketing market**, but customers in other countries can apply. USD monthly prices remain fixed.
- **Global billing market coverage is *configurable*, not asserted**: `PAID_MARKET_MODE=verified_global` requires verified country codes in BOTH `PAYPAL_BUYER_MARKETS_VERIFIED` and `COMPLIANCE_PAID_MARKETS_APPROVED`, and removes `BLOCKED_PAID_MARKETS`. A wildcard is rejected; missing or unapproved markets cannot pay.
- `INTERNATIONAL_MARKETS_REVIEWED` and `PAYPAL_MARKETS_VERIFIED` must reflect completed due diligence, not mere consent to launch.
- PayPal still decides whether each buyer can approve a subscription. Checkout redirect cannot activate the account; only a verified paid event can. Country is user-reported and **not proof of payer location**.
- **The configuration is pre-launch.** No live domain, hosting, PayPal credentials, or global tax/legal clearance was supplied. The code cannot lawfully and reliably activate live payments globally by itself.
- See `docs/WORLDWIDE_LAUNCH_RUNBOOK_V5.md` for precise steps and payment acceptance test matrix.

## NEW v5.1 — vayrai.com registered by owner

Owner confirms `vayrai.com` was registered through Afrihost. Domain-specific environment template: `.env.vayrai.com.example`. Afrihost/hosting deployment instructions: `docs/VAYRAI_COM_DEPLOYMENT.md`. Live DNS, hosting, email and billing are **not** connected or verified.
