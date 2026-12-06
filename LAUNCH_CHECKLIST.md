# VAYRAI — release gates

## A. Brand and organisation
- [ ] Verify `vayrai.com` is registrable on Afrihost and screen US trademarks.
- [ ] Register business and document actual legal merchant entity and address.
- [ ] Provision private email domain, verified sender and responsible support contact.

## B. Production-grade operations (BLOCKERS)
- [ ] Set permanent hosting, TLS, persistent backed-up database and health alerts.
- [ ] Security assessment: authentication, sessions, CSRF, tenant isolation, logging and penetration tests.
- [ ] Upgrade temporary 32-day entitlement logic to reconciled PayPal billing state; implement refunds/chargeback handling and support escalation.
- [ ] Configure PayPal sandbox credentials; create matching monthly billing plans and verify webhook event formats; test the full lifecycle.
- [ ] Add account self-service cancellation, billing history and receipt access.
- [ ] Configure SMTP and deliverability: SPF, DKIM, DMARC, verified sender, bounce handling.
- [ ] Complete official Terms, Privacy, DPA, refund and cancellation policies and retention process.
- [ ] Test unhappy paths: fake payments, replayed events, failed renewals, paused service, spam spikes, quota exhaustion, AI API errors.
- [ ] Add durable job queue, retry/dead-letter queue and alerting for message failures.
- [ ] Document incident owner and emergency shutdown process.

## C. US marketing funnel
- [ ] Create genuine and non-deceptive demo content, opt-in acquisition landing page, tracking disclosures and analytics.
- [ ] No purchased mailing lists or unsupervised email blasts. Add legally compliant subscription preferences and opt-out before any automated outreach.
- [ ] Run a real pilot with test customers, payment authorisations and independent security review.

## D. Launch gate
Do not set `PAYPAL_MODE=live` or start selling subscriptions until sections A-C have been independently checked. Routine lead delivery can be automated; legal and payment accountability cannot be abandoned.
