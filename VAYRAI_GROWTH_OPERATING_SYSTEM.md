# VAYRAI — Growth Operating System
## A high-demand, measurable, self-improving US subscription business
**Current status:** Local engineering prototype. No deployed domain, production payments, autonomous publishing, ads or client acquisition are active.

### Our ambition
VAYRAI aims to become an exceptionally trusted, easy-to-buy growth automation provider for US small businesses across industries. "Best in the industry" is an aspiration, not an established position. Earning that reputation requires validated customer outcomes, retention and honest evidence—not only automation or high volumes of AI content.

### The product promise
**Capture customer enquiries reliably, route them quickly and reduce missed opportunities.** Starting products: AI Starter ($199/mo; 75 monthly enquiries) and AI Growth ($399/mo; 250 monthly enquiries), paid monthly. No revenue or lead guarantee. Usage is capped. Advertiser budgets, phone agents and unrestricted outbound messaging are **not included**.

### North-star metric
**Weekly value-realising paid accounts** = distinct paying accounts that have captured at least one legitimate customer enquiry in the last 7 days (requires production implementation of a privacy-safe tenant usage report; currently not computed by this starter).

### Goals: deliberately ambitious, not forecasts
| Period | Demand / paid growth goals | Customer quality gates |
| --- | --- | --- |
| First 30 days live | 300 relevant site visits, 12 consented audit requests, 1–3 paying customers | Zero fabricated testimonials; no unauthorised spend; real checkout testing |
| First 90 days live | 3,000 relevant visits, 90 audit requests, 10 paying customers | ≥98% successful configured lead email notifications; ≥80% of payers complete onboarding |
| First 180 days live | 30 paying customers, ≥$7,000 monthly billed subscriptions | ≥95% month-to-month logo retention target, measured on an eligible cohort; low disputes |
| One-year aspiration | 100 paying customers with strong reviews and independently verifiable results | Security, privacy, support, churn and unit economics reviewed before expanding |

**Reminder:** These depend on traffic, product-market fit, conversion and service reliability. With only a free website and no active distribution, they may be missed. The code does not produce traffic by itself.

### The eight-agent organisation: responsibility and boundaries
1. **Demand Intelligence Agent** — learns from *aggregate*, consented website traffic, audit requests and verified payment events; flags segments and messages worth testing. No external scraping of personal contacts or lead purchases.
2. **Creative Agent** — drafts educational assets, landing-page variants and marketing content; uses approved product facts. Current status: playbook only; no auto publishing.
3. **Experiment Agent** — tests two fixed, reviewed landing-page messages; with substantial evidence may shift exposure from 50/50 to 80/20. Current status: implemented in `app/growth.py`.
4. **Sales Agent** — handles incoming, opt-in questions, plan selection, and payment checkout. Current status: audit intake and PayPal checkout framework; autonomous personalised responses not connected.
5. **Onboarding Agent** — provisions a paid account only after a verified PayPal webhook and delivers a private setup link by email. Current status: prototype code; real billing and email credentials absent.
6. **Service Delivery Agent** — processes inbound client leads and creates bounded summaries and notifications. Current status: implemented behind payment and usage checks; no client deployments.
7. **Success Agent** — monitors activation, delivery reliability and churn and offers permitted product assistance. Current status: notification metrics instrumented; lifecycle recommendations and automated follow-up unbuilt.
8. **Risk Agent** — refuses unapproved changes, limits spend, detects poor email delivery and pauses growth experiments. Current status: implemented safety gates for first experiment; complete fraud/security monitoring needs production infrastructure.

### Continuous improvement flywheel
1. **Observe**: Only first-party anonymous landing impressions, opt-in audit requests, verified PayPal subscription payments and operational lead-notification success/failure.
2. **Evaluate**: Review each variant's 30-day consented audit conversion. No raw personal data is copied into the analytics ledger.
3. **Test**: Two *pre-written and reviewed* home-page headlines/CTA variations. Existing visitor stays in the assigned group for 30 days, reducing experiment cross-over.
4. **Promote**: Never before 150 unique visitors/variant, 10 successful audit requests in the winner, and disjoint 95% Wilson score confidence intervals; automatically moves to an 80/20 split (not 100/0).
5. **Guardrail**: If email delivery drops below 98% with at least three observed failures, pause the experiment. If post-promotion conversion halves after 150 additional winner views, automatically roll back to 50/50 and pause.
6. **Learn**: Keep an immutable log of changes and prevent repeated auto-promotions of the same test. Future experiments should be versioned, reviewed, separately measured and rerun.

**Important caveat**: Landing-page A/B significance is not causal proof about long-term retention or revenue. Small samples, bot traffic, shifting sources and selection bias can mislead. The promotion algorithm is deliberately conservative.

### What is *never* changed by the self-improvement engine
- Subscription prices, discounts, payment plans, refunds, banking settings or account ownership.
- Paid advertising budgets or campaign permissions; starting budget is **$0**.
- Bulk commercial emails, automated cold messaging, social posting or purchased contact lists.
- The wording of legal promises, guarantees, testimonials, refund policies or privacy notices.
- Access to customer data across tenant boundaries; deletion/retention rules; AI model permissions.
- Live production credentials, external integrations or deployment settings.

### Execution pattern
- Application records events as real activities occur.
- Private scheduler runs `PYTHONPATH=. python scripts/daily_growth_cycle.py` once a day on the same persistent database volume.
- `GROWTH_AUTO_OPTIMIZE=true` permits only the bounded A/B traffic decision.
- Private monitoring API: GET `/internal/growth/status` and POST `/internal/growth/optimize`, authenticated with an `x-vayrai-ops-key` matching a secret of at least 32 characters.
- Default is **no automatic optimisation** until consent/privacy and production analytics are validated.
- Experiment data automatically purged after 90 days when daily cycle runs. Raw enquiry and customer data require separate operational retention and deletion work.

### The customer-demand strategy — across industries, but focused on one pain
**Sell the same problem solution in multiple sectors**: missing enquiries and slow response times. Create independent use-case pages for services, professional firms, property businesses and small online merchants only after verifying accuracy and regulatory boundaries.
- **Inbound:** one strong demo, useful cross-industry how-to pages, genuine proof, SEO and partner referrals; no mass AI-generated SEO spam.
- **Offer:** Free automation opportunity review → self-service $199 or $399 subscription → configuration → tracked real usage.
- **Conversion:** Explain exact supported workflows and restrictions, transparent prices, easy cancellation, credible actual screenshots.
- **Retention:** Make missed-lead reduction visible with labelled operational measurements; never promise or fabricate revenue uplift.
- **Distribution:** Only add authorised paid ads after demonstrated conversion and a separately approved hard daily budget.

### Weekly scorecard (initial vs future metrics)
**Already instrumented:** 30-day anonymous view counts by message; consented audit submissions by message; audit conversion rate; verified-payment gross event totals; delivered/failed lead alerts; experiment decisions.
**Not yet instrumented:** acquisition-source attribution, qualified-lead classification, onboarding completion, live MRR reconciliation, churn/retention, customer-satisfaction survey, organic search impressions, actual sales revenue at customer companies. Never display these as observed metrics before integrations are built.

### Quality standards to earn demand
1. Accurate product claims and honest demos; no fabricated reviews, results, case studies or "as seen on" badges.
2. Payment-verified access, customer cancellation pathways, transparent use limits, fast response, low downtime.
3. Privacy-aware and secure: consent notices, US email law, POPIA and relevant US state law; privacy-safe aggregates.
4. Cost discipline: monthly variable costs must remain comfortably below gross subscription revenue; AI API usage and messages capped.
5. Accountability: abnormal payments, privacy incidents, disputed promises and security incidents pause affected workflows and require a responsible owner.

### Pre-launch work that this package **does not** solve
Verify VAYRAI name and `vayrai.com` availability, register legal entity and merchant account, obtain production host/SSL/backups and managed database, add real authentication and self-service cancellation, reconcile PayPal refunds/renewals, configure email, approve final legal policies, review US marketing compliance, commission security review, run complete live-like sandbox tests, choose compliant organic acquisition channels, and arrange incident escalation to an accountable person.
