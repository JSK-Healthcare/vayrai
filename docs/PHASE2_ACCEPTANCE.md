# Phase 2 acceptance gates
Production remains unchanged. No provider is activated by this branch.
Before activation, independently verify account-level hard billing limits, commercial terms, model IDs and quota windows for Gemini, Groq, OpenRouter, Cloudflare and any additional provider. A free model label alone is insufficient. No paid fallback.
## Required integration
Use existing model_router facts_for and consent gates before caching or inference. Do not share tenant data across accounts. Preserve existing global request caps and emergency stop. Reserve worst-case token usage atomically in the production database, including concurrent workers, and account for provider-specific units (including Cloudflare neurons).
Use measured task-specific quality and latency, not invented benchmark scores. Cache only validated public inputs and outputs with versioned keys and expiration. Keep private intelligence encrypted and tenant scoped.
Creative review flags require evidence, not model self-attestation. Verify actual media dimensions, duration, accessibility, rights and claims before release.
Daily reporting must distinguish reservations, actual provider usage, verified invoices, generated assets and published assets. Never infer zero charges from missing billing data.
## Release gates
Run offline unit tests, concurrency tests, PostgreSQL integration, existing full regression suite and mocked provider failure tests. Verify free-tier account limits before live inference. Coordinate with Phase 1 before merge or deployment.
Current state: policy primitives and unit tests committed; runtime wiring, provider verification and full acceptance pending.
