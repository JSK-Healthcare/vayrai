# VAYRAI v7 — Subscription Content Studio and production architecture

## Delivered in the application
- Starter $199/month and Growth $399/month prices are unchanged.
- The portal contains a private Content Studio for active, unpaused, paid subscribers.
- Draft caps in the preview: 12/month Starter; 40/month Growth. These are editorial draft quotas, not live-post guarantees.
- The Studio creates platform-specific original captions and image/video creative briefs for LinkedIn, Facebook, Instagram, X, Threads, TikTok, YouTube and Pinterest.
- A post can move from draft to approved to calendar_planned, or return to draft. Calendar slots are NOT published social posts.
- Every content record belongs to one tenant, includes a review state and internal audit history.
- Optional model-assisted rewrite requires explicit click, consent, enabled AI integration and an available global/per-tenant budget.
- The public homepage and Content Studio showcase distinguish preview services, real connections, scheduling and delivery.

## Social account authorisation — outstanding
VAYRAI has no confirmed OAuth authorisation for any official Facebook, Instagram, LinkedIn, TikTok, YouTube or X account, and a profile link or ChatGPT plugin is not the same as an OAuth grant to this web service. Owners must approve official provider permissions through HTTPS OAuth with CSRF/PKCE, tenant isolation, encrypted token storage, expiry, rotation and revocation. Do not send credentials through chat or commit them to GitHub. Production posting is NOT implemented in this preview.

## Data storage — outstanding paid infrastructure
The existing application uses SQLite; a Render Postgres database cannot be attached just by setting DATABASE_URL. The current free web service has ephemeral SQLite files and must not process real paid client data.
- Immediate safe state: free staging with billing, outbound email, posting and paid ads OFF.
- Production state: migrate SQLite queries and schema to PostgreSQL, confirm data isolation, backups/restores and concurrency, then connect web AND background worker to one managed paid database.
- Attaching a persistent disk to only the web service can preserve SQLite for one instance but cannot share that DB safely with a separate worker.
- Free Render Postgres expires after 30 days with no managed backups.
- Obtain budget approval for paid database, web/worker compute, storage and AI/API usage before provisioning.

## Dedicated worker — not yet provisioned
The existing private worker command is: PYTHONPATH=. python -m scripts.worker --loop --interval 60.
A production worker needs a shared durable database, verified secrets, one worker process per queue, liveness monitoring, outbound permission gates, audit logs and a kill switch. Before enabling it, migrate to Postgres, test concurrent access and retry reconciliation, configure budget ceilings and restore procedures. Current staging retains AUTONOMY_KILL_SWITCH=true, AUTONOMY_ENABLED=false, AI_CONTENT_ENABLED=false, BILLING_CHECKOUT_ENABLED=false and no social posting.

## Connected publishing roadmap
1. Verify VAYRAI official social profiles and authorise Facebook Page/LinkedIn organisation through approved OAuth.
2. Add eligible Instagram professional, YouTube, TikTok and other platforms after their developer approval and scopes are verified.
3. Add separately licensed image/video generation and media storage. Require brand/claims/copyright checks before approval.
4. Use an outbox with immutable approved content hash, account ownership check, per-platform permissions and rate limits, scheduling, delivery receipt, provider post ID and an uncertainty state for timeouts.
5. Build attribution only from verified platform/website data, never invented sales or engagement.

## Differentiated advanced roadmap (not implemented)
Evidence-grounded competitor intelligence; opt-in customer-specific brand memory; multi-channel creative testing; agent-assisted SEO; first-party CRM revenue attribution; simulated customer journeys clearly labelled as hypothetical; multi-language content adaptation; video repurposing; and platform-ready autonomous publishing after permissions and human-defined limits.

## Release validation
Run pytest -q and monitor GitHub Actions. Check Render startup, /health, /agent-os, /content-studio, active/expired customer portal and private endpoints. Preserve existing billing and safety settings until a separate launch approval.
