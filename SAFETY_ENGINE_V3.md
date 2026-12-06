# VAYRAI Agent Safety and Self-Improvement Boundaries

## Machine-enforced controls in v3

- **Default-off switches:** no worker processing, external emails, public content publishing, AI API calls, or live billing without explicit configuration.
- **Two emergency stops:** `AUTONOMY_KILL_SWITCH=true` blocks agent cycles after environment reload/restart; the authenticated `/internal/autonomy/emergency-stop` endpoint sets a database stop immediately for subsequent jobs. No automatic reset endpoint is provided.
- **Approved task kinds:** only audit preparation, audit delivery, client lead delivery, approved-resource publication and daily monitoring are executable by the agent queue. Arbitrary tools, shell, ads and social posting are not part of the dispatcher.
- **Idempotent jobs:** uniqueness keys prevent repeat queue insertion; expired worker leases go to an investigation state rather than blind resending.
- **Delivery ambiguity:** email attempts enter `sending` before the external call. A failed/uncertain result enters review rather than automatic repeat. This trades perfect liveness for lower duplicate-send risk.
- **Per-customer isolation:** original lead records map to tenant IDs. Notification jobs look up the verified tenant and refuse inactive paid entitlements; records are not mixed between customers.
- **Verified subscription activation:** PayPal approval returns are NOT payment proof. The application verifies webhook signatures, matching subscription IDs, USD amount and plan price before activation. **The inherited entitlement calendar must still be reconciled to PayPal's actual billing state before live customers.**
- **AI scope:** optional Responses API analysis receives only separately opted-in business context, no prospect email. No tool access or arbitrary website inspection; outputs are bounded. External AI spending still needs budget caps at the provider.
- **Marketing email:** strict separate opt-in plus confirmation, maximum three prewritten educational emails, weekly separation, one-click permanent unsubscribe, verified physical postal address and hard per-day sending limit. No cold-email blasting. A stable 32+ character marketing secret is required; rotating it without a migration invalidates historical unsubscribe tokens.
- **Content:** no unreviewed public copy. Four evergreen articles are seeded for phased publication, limited to one per seven days, behind legal and publishing gates.
- **Growth:** audited conversion counts from pseudonymous identifiers. Conservative statistical winner test; rollback and pause for major performance degradation.
- **Privacy and retention:** audited intake consent, customer lead consent, per-prospect AI opt-in, scheduled deletion gated on an approved retention policy. Do not run deletion casually on existing live clients.
- **Customer access:** new portal links expire within 24h and can be reissued to active accounts. Production still needs session-based login, CSRF protection review and independent security assessment.
- **Operations visibility:** private scorecard, incident list, preflight failure reasons; no fabricated revenue results or promises.

## Prohibited unattended actions

Sending cold email, scraping private contacts, purchasing ads, modifying PayPal plans or subscription prices, guaranteeing client sales, publishing testimonials without permission, requesting third-party payment card data, accessing unapproved customer systems, auto-adjusting legal terms, running arbitrary shell/code, or modifying its own production source code.

## Owner-required exception handling

Even if routine workflows require no daily staff, there must be an accountable owner for unresolved disputes, chargebacks, fraud alerts, privacy incidents, legal notices, platform suspensions and unidentified outbound email outcomes. Such events are paused or flagged rather than concealed. Total zero-human legal responsibility is not a viable operating claim.

## Pre-launch adversarial verification

1. Test forged/duplicate/replayed PayPal events and mismatched amounts.
2. Test account login expiry, rotation, brute-force throttles, CSRF and browser session security.
3. Test cross-tenant reading and writing, SQL injection, XSS, rate limits and spam.
4. Verify outgoing mail authentication (SPF/DKIM/DMARC), bounce processing, no unintended repeats and real operational support.
5. Set real AI provider spending budgets; verify the quotas stop excessive API use.
6. Verify database backups, encryption, role-based access, retention and restoration.
7. Test business registration, PayPal account identity, export payments and refund/cancellation policy.
8. Verify the final legal/privacy statements for US clients, South African processing and relevant state law.
9. Conduct a sandbox paying-customer trial across initial payment, renewal, failed charge, cancellation, refund and disputed charge.
10. Run a full production-security review before enabling external customer data.

## Current limitations

A local test suite is not a security audit. No production host has been provisioned; no real external integrations are tested. SQLite and SMTP are starter-grade infrastructure. Do not set all flags to true solely to make preflight pass.
