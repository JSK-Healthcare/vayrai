# Commercial statutory, tax and payment release evidence — 2026-12-12

Status: reviewed, not approved for paid registration. No real charge authorized or taken in this review.

## Merchant and regulatory obligations
- JSK Healthcare (Pty) Ltd trading as VAYRAI, South African company registration 2018/601658/07, support@vayrai.com. Information Officer registration owner-confirmed; public notice, terms and processor terms deployed in PR29. Do not publish a residential address without explicit designation. Confirm the legal-service address, supplier disclosures and applicability of ECTA section 43/consumer legislation to the proposed strictly business service.
- POPIA: record sections 18–22 and 72 assessment, account-specific operator contract evidence, transfer destinations, safeguards, onward processors, retention and rights-request processes. Published provider DPAs are not proof of acceptance or lawful transfer. Disable optional customer-data AI and marketing until separately approved.
- SA corporate income tax: account for VAYRAI income/expenses in JSK's books and provisional/annual filings. Ordinary company rate 27% for applicable 2026/27 years; not a subscription tax rate. Obtain current SARS status and tax practitioner approval.
- SA VAT: export service zero-rating is conditional under VAT Act section 11(2)(l), subject to exceptions and documentary proof under section 11(3). Obtain current IN31 issue 5 evidence requirements. Do not treat foreign currency or customer declaration alone as proof. Record customer residency and actual supply/use, agreement, tax invoice, proof of payment; keep approved currency conversion and accounting trail. Confirm active VAT registration and classification; if standard-rated, do not use the existing zero-tax PayPal plan without changing price disclosure and payment reconciliation.
- US: classify SaaS/service and verify federal income tax sourcing, US trade/business/permanent establishment and treaty applicability; complete W-8BEN-E when required based on correct entity classification. US-state sales/use tax depends on nexus, state rules, service classification and exemptions; B2B status is not a blanket exemption. Review hosting and other physical/economic nexus facts, aggregate JSK sales, and state subscription rules. Approve each state in writing before enabling it; monitor gross sales and transactions and stop accepting subscriptions when tax treatment changes. Do not assume PayPal remits tax for VAYRAI.
- Checkout: disclose initial and recurring amount, cancellation mechanism and any applicable tax before approval; maintain affirmative consent, versioned contract, authority, email confirmation, accessible cancellation and statutory rights. Retain signed agreement and tax documentation.

## Reconciliation evidence
PayPal connected merchant transaction reporting queried 2026-12-01 through 2026-12-12 03:30 UTC; zero results, last refresh 2026-12-12 00:59:59 UTC. Restricted production database read-only count: 0 tenants, 0 payment receipts, 0 gross cents, 1 webhook event. This is an empty-ledger baseline, not an actual paid transaction. Live subscription-created notification matched provider record; no buyer approval/charge. Prior sandbox paid/refund and synthetic production lifecycle passed; do not misrepresent as live paid transaction.

## First authorized paid transaction acceptance criteria
1. Obtain lawful, informed approval from an independent buyer after statutory/tax release; no merchant self-payment, fabricated sale or charge by the operator.
2. Record signed PAYMENT.SALE.COMPLETED event; match local subscription ID, original merchant payment ID, amount USD 300.00, currency, timestamp and plan to provider transaction report.
3. Match gross, fee, net, settlement currency/conversion and refunds or reversals to the company ledger and tax invoice. Do not mark report as complete before PayPal reporting refresh covers transaction.
4. Check exactly one receipt, no duplicate entitlement extension, correct account access and delivered onboarding; compare subsequent cancellation and any independently authorized refund.
5. Keep checkout paused if approval, legal or tax controls fail. Do not set PAYPAL_BILLING_RECONCILED or OFFSITE_RECOVERY_VERIFIED solely from the empty-ledger baseline. Separate independently verified offline recovery key remains required.

## Authoritative references
- ECTA: https://www.gov.za/documents/electronic-communications-and-transactions-act
- SARS VAT guide: https://www.sars.gov.za/wp-content/uploads/Ops/Guides/Legal-Pub-Guide-VAT404-VAT-404-Guide-for-Vendors.pdf
- Current SARS interpretation notes including IN31 issue 5: https://www.sars.gov.za/legal-counsel/interpretation-rulings/interpretation-notes/in-21-40/
- SARS company rates: https://www.sars.gov.za/tax-rates/income-tax/companies-trusts-and-small-business-corporations-sbc/
- IRS foreign corporation obligations: https://www.irs.gov/businesses/international-businesses/foreign-corporation-form-1120-f-filing-responsibilities
- IRS W-8BEN-E instructions: https://www.irs.gov/instructions/iw8bene
- State sales tax guidance: https://www.streamlinedsalestax.org/for-businesses/remote-seller-faqs/remote-seller-state-guidance
- FTC subscription guidance: https://www.ftc.gov/news-events/news/press-releases/2026/05/shutterstock-pay-35-million-settle-ftc-allegations-over-illegal-subscription-cancellation-practices
- Information Regulator: https://inforegulator.org.za/
