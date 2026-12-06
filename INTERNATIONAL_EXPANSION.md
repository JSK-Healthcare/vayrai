# VAYRAI international English-first expansion — v4

## Operational promise

A single accessible English-language site serves prospects worldwide; the United States remains the primary acquisition market. The free audit request accepts all listed English-speaking markets plus an **Other** option. Visitors self-report business country. Paid-market eligibility is NOT automatically asserted for every country: billing remains disabled until explicit market review and the configured PayPal account's actual support are verified.

## Market priorities

- **Tier 1: USA** — primary US-focused copy, acquisition strategy and a **70% target** for qualified audit requests (objective only; do not invent results).
- **Tier 2: Canada, United Kingdom, Australia, New Zealand, Ireland** — English support; paid activation is disabled until reviewed separately.
- **Tier 3: South Africa, Singapore, India, Philippines, Nigeria, Kenya, Ghana, Jamaica, Trinidad and Tobago, Malta, Botswana, Namibia, Zambia, Zimbabwe, Uganda, Rwanda, Barbados, Bahamas, Belize, Guyana** — accept opt-in enquiries, evaluate supported billing/consumer rules independently.
- **Other** — English-language enquiry route for the wider world. Review availability and payment support before a paid offer is presented.

No market ranking asserts the countries' exclusive language or marketing legality. The selection list is not exhaustive; the Other field prevents exclusion.

## Consent and privacy

- Analytics cookies and conversion measurement are **off by default** until a user opts in. A strictly necessary preference cookie remembers a user who declines so the banner does not reappear every page view. Without opt-in, the visitor sees variant A and no conversion event is stored.
- Marketing email is **separate, optional, double opt-in and unsubscribe-enabled**. No purchased leads or unsolicited campaigns.
- Enquiries are not shared across tenants. Do not generate country-specific case studies or claims without genuine data.
- Locale: English content, USD prices. Don't claim local-currency billing, local offices, regional tax handling, or verified payment coverage.
- Configure transparent business identity, representative legal information, data processing and subprocessor list before launch.

## Country-specific compliance review before paid launch

Review with qualified counsel and payment/tax specialists: US CAN-SPAM (if commercial email is used), Canada's CASL and provincial privacy rules, UK's PECR/UK GDPR, Ireland/EU GDPR and ePrivacy requirements, Australia's Spam Act/Privacy Act, New Zealand's Unsolicited Electronic Messages Act, and relevant rules elsewhere. Conservatively use **affirmative permission for promotional email in all markets** and always respect unsubscribes. This is not a substitute for jurisdiction-specific advice.

## Market toggles

- `ENABLED_PAID_MARKETS=US` (default). No live billing without existing payment readiness gates.
- `INTERNATIONAL_MARKETS_REVIEWED=false` (default). Set true ONLY when market-specific data, billing, tax, refunds and messaging requirements have been reviewed.
- `PAYPAL_MARKETS_VERIFIED=false` (default). Set true ONLY after verifying merchant/country eligibility, currency support, test charges and recurring renewal behavior.
- Example **after actual verification**: `ENABLED_PAID_MARKETS=US,CA,GB,AU,NZ,IE` plus both review flags true. Do not turn these flags on solely to make a launch checklist appear green.

## Acquisition workflow after deploy

1. Publish genuinely useful general-English resources and country-neutral service explanations. US first in approved messaging, not fake US office claims.
2. Receive opt-in audit request with country and goal. Avoid third-party marketing emails unless separately confirmed.
3. Create truthful preliminary workflow checklist. Email only through configured and lawful transactional channel.
4. Direct qualified prospects to USD subscription checkout only if their self-reported market is approved and the payment environment has been verified.
5. Track real US vs global audit requests and verified subscriptions in the **private** scorecard. Compare conversion rates only after adequate sample sizes; don't invent a winning market.
6. Review data protection and retention under production privacy policies; monitor disputes, suppression lists and request errors.

## Technical acceptance checks

`PYTHONPATH=. pytest -q tests/` tests the international market router, explicit country capture, fail-closed regional checkout, analytics consent, and existing business safeguards. `PYTHONPATH=. python -m scripts.preflight` must still fail on unconfigured local deployment.

Public market information page: `/markets`; discoverable via site navigation and sitemap after a verified HTTPS domain is configured.
