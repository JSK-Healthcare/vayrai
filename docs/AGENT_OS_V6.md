# VAYRAI Growth OS v6 — deployment and operating boundaries

## Implemented
- Nine specialist **draft-only** agents: market intelligence, audience positioning, SEO opportunity, content studio, social planning, lead qualification, conversion optimisation, retention, safety/brand review.
- A two-stage pipeline that queues a private playbook, generates proposed tasks, then performs a quality review. All results remain **awaiting human review**. No external actions are executed.
- Private authenticated operator endpoints, bounded payloads, request cap of 10 per UTC day, existing idempotency/retries/incidents/emergency stop, and queue reporting.
- Public agent overview at /agent-os, enhanced homepage services, social share links, and optional VERIFIED social profile links configured in environment variables.

## Not enabled in this preview
No live model API, web scanning, social account posting, account creation, paid advertising, CRM connectors, bulk email, customer outreach, autonomous pricing changes, or direct financial spending. Outputs are structured proposals from supplied data, not verified findings. Existing paid plans have not been modified or silently expanded.

## How to operate privately (persistent hosting required)
1. Use a persistent backed-up database and an always-on **single** private worker process. The Render free web preview currently uses ephemeral storage, and no standalone worker has been enabled.
2. Configure a unique 32+ character AUTONOMY_OPS_SECRET. Never expose it in a browser or public repository.
3. When the environment, data retention, privacy, and emergency procedures are verified, deliberately set AUTONOMY_KILL_SWITCH=false and AUTONOMY_ENABLED=true for internal testing only; leave all outbound sending/publishing/payments disabled.
4. POST /internal/agents/playbooks (private X-Vayrai-Autonomy-Key header) with JSON {business, audience, objective, website, channels}. Supported objectives: lead_capture, qualified_enquiries, bookings, content_visibility, retention. Up to six supported channels.
5. Run a worker cycle: python -m scripts.worker --once, using the same durable database. A private trusted scheduler or --loop can be used only after operations and resource limits are reviewed.
6. Read the private GET /internal/agents/playbooks/{id} result. Review claims, compliance and source evidence. **No publishing approval or connector execution endpoint exists**, by design.

## Social links
Set verified profile URL environment variables SOCIAL_FACEBOOK_URL, SOCIAL_INSTAGRAM_URL, SOCIAL_LINKEDIN_URL, SOCIAL_X_URL, SOCIAL_TIKTOK_URL, SOCIAL_YOUTUBE_URL, SOCIAL_THREADS_URL, SOCIAL_PINTEREST_URL, SOCIAL_WHATSAPP_URL, SOCIAL_REDDIT_URL, SOCIAL_BLUESKY_URL, SOCIAL_SNAPCHAT_URL.
Never fabricate VAYRAI account handles. Public sharing buttons for LinkedIn, Facebook, X, WhatsApp, Telegram, Pinterest and Reddit are separate from official profile links. Set PUBLIC_SITE_URL to the tested HTTPS domain to generate correct share URLs.

## Required before public commercial launch
Confirm country/payment legal requirements, exact packages, signed privacy terms, backup and database persistence, platform permissions and privacy restrictions, quality assurance, support pathways, and the ability to halt/resume safely. No claims of guaranteed growth, traffic, leads, or bookings.
