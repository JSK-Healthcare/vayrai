# Priority 1 — commercial readiness evidence and incident runbook
Reviewed 13 December 2026. This register is not independent legal, tax, security or financial certification.

| Workstream | Observed evidence | Release evidence still required |
|---|---|---|
| Live payment | Production PayPal preflight: provider_configuration_verified_not_end_to_end. Connected merchant report 1–13 Dec: 0 transactions, refreshed 19:59:59 UTC. | First independently authorised paid sale: match subscription, sale ID, currency, gross, fees, net, settlement, invoice and exactly one local receipt. |
| Renewals/recovery | Signed webhook handling; new synthetic lifecycle regression, no actual money. | Observe genuine provider renewal/retry, exact entitlement and delivery; no manual captures without separate approval. |
| Cancellation/refunds | Signed cancellation and original-sale refund matching, test coverage. | Provider-side cancellation/refund observations and accounting evidence; no unrequested refund. |
| Statutory/tax | Owner-managed global policy; review docs/commercial-tax-and-reconciliation-review.md. | Qualified adviser assessment, entity/tax status, jurisdiction-specific indirect tax/nexus, processor terms and approved records. Owner-managed policy is not clearance. |
| Security | Restricted production database role and recent worker heartbeat; CI regression and dependency audit configured. | Independent penetration/security review of checkout, customer isolation, secrets, webhooks, backups and authentication; remediate and retest findings. |
| Recovery | 12 Dec: encrypted 44-table / 16-row snapshot, isolated temporary-table comparison passed; offsite email accepted. | Owner confirms offline archive/key separation, fresh restore with full schema and current rows in isolated environment; timed failover and recovery validation. |

## Recovery and incident procedure
1. Record incident scope, time, release SHA and service status. If customer funds or data are at risk, authorised operator pauses new checkout and unsafe outbound processing; preserve signed webhook ingestion and logs.
2. Verify the most recent encrypted backup's timestamp, digest, schema version and recoverability. Never copy keys into logs, email, tickets or source code.
3. Restore only into a separate restricted recovery database/service. Validate schema, foreign keys, row counts, encrypted records, tenant boundaries, payment receipt idempotency and pending worker state. Never replay real payment, mail or publishing events during restore.
4. Record measured recovery-point and recovery-time results. Proposed internal targets (not certified): RPO <=24 hours, RTO <=4 hours. Escalate if tests exceed these targets.
5. Reconcile all provider transactions/events since the backup against the restored ledger before any customer traffic is switched. Preserve deduplication and avoid two active payment/worker writers.
6. Obtain owner approval for cutover. Verify HTTPS, health, worker, database permissions, and read-only customer access on the recovery service. Switch traffic only after passing the checks. Maintain rollback to the prior known-good service where safe.
7. Document incident, customer notification and legally required reporting obligations, actual RPO/RTO, evidence, and follow-up fixes. Do not describe an isolated row restore as a full failover.
8. Repeat isolated restore tests after schema changes and on a periodic schedule, with owner review of offsite storage.

## References
- https://developer.paypal.com/docs/subscriptions/reference/webhooks/
- https://developer.paypal.com/subscriptions/payment-failure-retry
- https://www.sars.gov.za/legal-counsel/interpretation-rulings/interpretation-notes/in-21-40/
- https://www.irs.gov/businesses/international-businesses/foreign-corporation-form-1120-f-filing-responsibilities
- https://inforegulator.org.za/

Do not set a statutory approval, live reconciliation or independent review flag merely because this checklist or synthetic tests exist.
