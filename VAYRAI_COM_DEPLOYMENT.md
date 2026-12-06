# vayrai.com: domain registration → safe VAYRAI deployment

**Domain owner:** VAYRAI founder, registered at Afrihost on 6 December 2026 (user-confirmed).  
**Target canonical website:** https://vayrai.com  
**Current status:** Domain registration confirmed by owner; live hosting, DNS linkage, SSL certificate and payment gateway NOT verified.

## 1. Choose and provision Python web hosting

The application is **FastAPI** (Python) with a background worker and stateful database. A static HTML-only host cannot run this full system. Use a supported Python service (e.g., Render Web Service or an equivalent platform); provide persistent storage, backups and worker infrastructure. The included `compose.yml` is for a single-host pilot with persistent SQLite, NOT a proven scalable production deployment. For real scale plan managed PostgreSQL + durable queue; review the existing code before accepting live payments. A shared SQLite file on two different hosting instances is unsafe and may lose customer data. The service must be deployed before the provider can furnish exact DNS targets.

**Do not deploy with live checkout enabled.** Begin with an isolated staging hostname provided by the host, HTTPS, and no real customer data. Do not publish the current `/internal` management routes without proper private access restrictions, authentication and security assessment.

## 2. Afrihost DNS: add only the records supplied by the deployed host

In [Afrihost ClientZone](https://clientzone.afrihost.com/), find `vayrai.com` → Hosting → Hosting Settings → DNS Editor. Afrihost documents this flow at https://help.afrihost.com/entry/how-to-manage-dns-records-via-clientzone/.

- Set the apex/root `@` A/ALIAS/ANAME record to the **exact root-domain target shown by the hosting provider**.
- Set the `www` CNAME to the **exact `www` target shown by the hosting provider**, and configure canonical redirect at the host. Some hosts require separate verification records.
- Do **not** guess IP addresses, edit name servers, delete MX/email, SPF, DKIM, DMARC or overwrite unrelated TXT records. Preserve pre-existing DNS records.
- Add both `vayrai.com` and `www.vayrai.com` in the host's custom-domain panel. Verify ownership there and wait for the host to issue TLS certificate. Prefer apex as the canonical URL.
- After DNS is active, check `https://vayrai.com/`, `https://www.vayrai.com/`, TLS, redirects, `robots.txt`, `sitemap.xml`, `/health`, enquiry and privacy links.

Provider guides: https://render.com/docs/custom-domains and https://render.com/docs/configure-other-dns. These are examples, **not DNS targets** for a deployment that does not yet exist.

## 3. Domain-specific environment

Use `.env.vayrai.com.example` to configure the host's private environment; it deliberately leaves all billing, AI, marketing and outbound communication off. Use high-entropy private secrets and actual production legal/support details; never put them in Git or send them via chat.

`APP_BASE_URL=https://vayrai.com` is the target. It **does not** prove the site is live.

For local app execution use the original `.env.example` and `http://localhost:8000` until the host is provisioned; the production template is not automatically loaded.

## 4. Mandatory gates before accepting subscriptions

- App security review, robust sign-in, private management routes and monitoring.
- Persistent encrypted data store, backups and tested restoration.
- Legal entity, privacy policy, subscription terms and support contacts verified and placed on the site.
- Dedicated PayPal Business integration, sandbox approval and webhook signature verification.
- Provider-based entitlement reconciliation for renewals, refunds, cancellations and failures; **current 32-day paid entitlement fallback in v5 is not production-grade**.
- Tax, consumer, international payment eligibility and privacy assessment market by market.
- Transactional email provider with verified domain, SPF/DKIM/DMARC and reliable bounce/complaint processing.
- Launch with no AI marketing spend or cold outreach. Keep autonomy kill switch enabled until strict smoke and end-to-end tests pass.

Run `PYTHONPATH=. pytest -q tests/` and `PYTHONPATH=. python -m scripts.preflight` in a correctly configured environment. Fresh environment preflight is designed to FAIL safely.

## 5. Current blocker

The domain has been acquired but no connection to a hosting provider or Afrihost DNS account is available through this conversation. Neither DNS changes nor website deployment have been executed. Connect a Python hosting service, deploy a **safe staging** service and obtain its actual DNS target before altering Afrihost records. No payment can be activated from registration alone.
