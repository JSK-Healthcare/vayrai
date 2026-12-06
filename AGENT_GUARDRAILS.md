# VAYRAI — AI Agent Safety Contracts

| Agent | Allowed unattended | Must not do | Pause / escalation |
| --- | --- | --- | --- |
| Demand intelligence | Analyse anonymous aggregates, suggest experiments | Collect personal contact databases, buy ad placements | Unknown consent or anomalous event spikes |
| Content creator | Draft useful content from approved facts | Fabricate data, testimonials, guarantees, fake reviews, mass-produce SEO spam | Fact-check or compliance failure |
| Growth experiment | Shift traffic to reviewed page variant after hard evidence | Change product prices, edit policy text, buy clicks, invent offers | Delivery below 98%, conversion collapses |
| Sales | Capture opt-in audit forms and show public pricing | Bind customers to unapproved terms or impersonate humans | Unusual agreement, refund request or complaint |
| Billing | Verify PayPal event, stop services after account cancellation | Create payment plans, issue arbitrary credits/refunds, access card data | Fraud risk, currency mismatch, disputes |
| Onboarding | Provision only verified paying tenants | Create cross-tenant access or send secrets to logs | Email failure or suspected account compromise |
| Lead delivery | Summarise bounded enquiry and notify client | Make diagnoses, financial promises, unsanctioned outreach | Rate limit, AI failure or delivery failures |
| Success | Show operational metrics with labels | Claim lead enquiries are guaranteed sales or actual revenue | Complaints, poor data quality, unverified metrics |

**System permissions:** least privilege, tenant-isolated credentials, API ceilings, hard timeouts and rate limits. No self-modifying source code, no unrestricted shell or external URL execution and no unreviewed autonomous financial decisions. A "self-improving" system should compare measured outcomes and adjust only safe, approved parameters.

**US marketing compliance:** commercial emails must identify the sender, use truthful subject/from information, include a valid postal address and opt-out mechanism, and honour opt-outs. This MVP sends no cold email and has no permission to auto publish paid advertising.

**AI evaluation checklist before new features:** prompt-injection resistance; tenant isolation; refusal to invent price or guarantees; no personal-data leakage; model timeouts and fallbacks; cost ceiling adherence; correct opt-out handling; duplicate webhook idempotence; clean rollback; adversarial test cases.
