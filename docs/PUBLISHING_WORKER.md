# VAYRAI controlled publishing pilot

Status: staging code, not live. No profile ownership, tokens, OAuth grant, platform approval, paid hosting or posting has been verified.

## Architecture

Existing web service retains its database on a single attached persistent disk (/var/data/vayrai.db). Do NOT attach independent SQLite files to two services or move the existing database without a backup and migration plan. A separate Render background worker runs python -m scripts.publish_worker. It claims approved brand posts through a narrow HTTPS API rather than opening the web database. This worker does not process the existing local growth-agent queue. Managed PostgreSQL migration and a dedicated worker for all other jobs remain future work.

Web service: DATABASE_PATH=/var/data/vayrai.db, PUBLISH_WORKER_SECRET (random 32+ characters shared only with worker), AUTONOMY_OPS_SECRET (different operator-only value), SOCIAL_PUBLISH_ENABLED=false, VAYRAI_LINKEDIN_ORG and/or VAYRAI_BLUESKY_DID. Keep existing gates unchanged. Configure verified official profile URLs using existing SOCIAL_*_URL variables.

Worker: VAYRAI_WORKER_API_URL=https://<verified-web-host>, PUBLISH_WORKER_SECRET, SOCIAL_PUBLISH_ENABLED=false. Provider credentials on the worker only:
- LinkedIn: VAYRAI_LINKEDIN_ORG (urn:li:organization:<id>), LINKEDIN_ACCESS_TOKEN (approved w_organization_social permission), LINKEDIN_API_VERSION (supported YYYYMM).
- Bluesky: VAYRAI_BLUESKY_DID (did:plc account on bsky.social), BLUESKY_HANDLE, BLUESKY_APP_PASSWORD (revocable app password, not account password).

Use Render environment settings, never GitHub or chat. LinkedIn requires approved developer product access, organization role and OAuth grant; token renewal is manual in this pilot. Bluesky pilot is text-only. Other providers and per-customer OAuth are not implemented.

## Pilot workflow

Operator authenticates via x-vayrai-autonomy-key; POST /internal/brand-publishing/queue with platform, caption, scheduled_for (ISO timestamp with timezone), approve_exact_public_post=true. The target is frozen from verified configuration. GET /internal/brand-publishing/jobs checks actual receipts and review states. POST /internal/brand-publishing/jobs/{id}/cancel cancels an unclaimed job. Only explicit approved content can be claimed. The worker has its own restricted secret and no operator key. At most three claims per UTC day (including review/uncertain cases). Missing receipt or uncertain request is held for manual reconciliation; never automatically repost. The global autonomy kill switch and database emergency stop block future claims; already in-flight requests may complete.

Before enabling: verify profile ownership; configure secrets; backup and restore test; test queue, deduplication, cancellation, kill switch, worker restart, receipt reconciliation and access controls in staging. Review platform policies and publishing limits. Obtain approval for a real test post. Do not enable paid subscriptions or claim subscriber posting until separate tenant OAuth, revocation, account isolation and production testing are complete.

References: https://render.com/docs/disks ; https://render.com/docs/background-workers ; https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api ; https://docs.bsky.app/docs/tutorials/creating-a-post
