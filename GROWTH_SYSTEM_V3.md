# VAYRAI Growth System v3 — build demand from measured value

## The objective

Make VAYRAI an industry-agnostic, self-service recurring-revenue service for US businesses. High aspirations are goals, not forecasts or assurances. The first sellable outcome is **a reliable lead intake and owner notification workflow**, not an unbounded autonomous marketing consultancy.

## Acquisition flywheel

1. **Discover** — preapproved, genuinely useful automation articles published to VAYRAI's own website on a limited schedule. `/insights`, `/feed.xml` and `/sitemap.xml` help discovery once the domain is live and search engines index it. These routes do not automatically create visitors.
2. **Capture** — consent-based `/#audit` form with industry and selected goal; no purchased lists and no contact scraping.
3. **Qualify** — prepare an honest preliminary automation checklist. Optional AI recommendation only after separate opt-in and API/legal readiness; no claims of having scanned a website.
4. **Deliver** — worker sends a transactional response when SMTP and launch gates are enabled. Separately opted-in contacts may confirm a three-message educational sequence; every follow-up provides a stable one-click unsubscribe, while unconfirmed contacts receive no marketing. Uncertain delivery is flagged for investigation rather than blindly resent.
5. **Convert** — prospect views fixed $199 and $399 USD subscription offers and voluntarily enters checkout. Ads budget is **$0 by default**.
6. **Provision** — only a verified matching PayPal subscription payment event can activate a tenant, subject to its paid entitlement and production readiness checks.
7. **Deliver service** — paying client sets email/booking preferences, provides consent-conscious enquiry form, and receives durable lead alerts.
8. **Learn** — track real audit conversion, verified gross webhook payments, service delivery errors, active tenant estimate, incident rates and private customer ratings. Improve only preapproved website message allocation when evidence justifies it.

**Missing still:** social media accounts / official platform APIs, automatic third-party posting, actual organic search traffic, referral-partner relationships, promotional outreach authorisation, verified PayPal credentials and real customer accounts. The app cannot materialise customers or purchase distribution with $0 spending.

## Evidence thresholds for autonomous optimisation

The inherited `growth.optimize` is deliberately conservative:

- At least 150 unique visitors in **each** homepage group in a 30-day window.
- At least 10 genuine audit conversions in the apparent winner.
- Non-overlapping 95% Wilson confidence intervals for a promotion.
- At most one shift of an experiment from 50/50 to 80/20; no unlimited exploration.
- Reverts to 50/50 and pauses if the winning arm's post-promotion rate declines by more than 50% with at least 150 subsequent visits.
- Pauses optimisation if customer notification delivery becomes unreliable after enough failures.
- Does not change prices, advertising spend, policy, API permissions, website creative or code.

## Customer success feedback loop

Paid customers may submit one private 1–5 satisfaction rating per month. After five ratings in 30 days, an average under 3 triggers an operational incident. This provides real information rather than fake social proof. Ratings and notes are not auto-published as testimonials.

## Illustrative milestone targets (not forecasts)

| Stage | Acquisition objective | Quality constraint |
|---|---|---|
| Pilot | 1–3 paying US business accounts | Verify PayPal and client notification end-to-end |
| 90 days post-launch | 10 active subscriptions | No uncontrolled email sends, spending or cross-tenant leakage |
| Six months | 30 retained customers | Delivery reliability measured and incidents escalated |
| One year | 100 active subscriptions | Review architecture, support burden, churn and margin before expansion |

Do not run growth campaigns when technical incident rates or payment complaints are unresolved. Marketing can only amplify an already reliable product.

## How to scale intelligently

- Begin with one service and repeatable onboarding; don't sell bespoke unbounded AI agent development under $199/month.
- Keep fixed plan limits: 75 client enquiries/month for Starter and 250 for Growth.
- Add CRM/calendar/social integrations one by one after scope, authorisation, and vendor costs are verified.
- For each integration, define: consent source, allowed endpoints, token scope, per-tenant quotas, precise failure mode, opt-out/revocation, and measurable success.
- Introduce a separate premium voice product only when telephony costs, call recording/consent and reliability are known.

## A growth company does not mean a self-modifying black box

The system's intelligence can analyse verified operational data and suggest hypotheses. It should not automatically rewrite its own logic, change legal statements or impersonate humans. Safe continuous improvement is **measure → compare → bounded change → monitor → rollback**.
