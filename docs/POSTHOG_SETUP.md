# VAYRAI PostHog setup — safe commercial analytics

## What the user-provided installer does

The official `https://posthog.com/install.sh` installs the **hog CLI**, which manages
PostHog projects from a developer workstation. It does not, by itself, install
PostHog's website tracking SDK or connect VAYRAI to a PostHog project.

If you want the CLI on a *trusted macOS/Linux workstation*, inspect the script
before running it (do not pipe arbitrary scripts into a shell):

```bash
curl -fsSL https://posthog.com/install.sh -o /tmp/posthog-install.sh
less /tmp/posthog-install.sh
sh /tmp/posthog-install.sh
hog auth login
```

Authentication may open a browser and requires a direct user approval. Never
commit hog credentials, personal API keys or generated authorization files.
For Windows, follow PostHog's official CLI installation documentation.

## What is already implemented in the VAYRAI FastAPI application

VAYRAI uses an optional **server-side** PostHog integration rather than the
visitor-facing JavaScript SDK. The browser runs only the local
`/static/posthog_optin.js`, and only after analytics consent has been
recorded. It posts a fixed page category to the same-origin
`POST /analytics/track` endpoint. The server:

- Validates an existing analytics-consent cookie and anonymous random ID.
- Restricts events to six reviewed, public landing-page categories.
- Hashes the visitor ID before forwarding it to PostHog.
- Forwards **no email, IP, personal name, full page URL, referrer, or query string**.
- Sends no event at all while the feature is disabled or policies remain unapproved.
- Never enables session replay, browser autocapture or form tracking.
- Does not send anything from isolated demo mode.

This is **event analytics only**. Features such as session replay, surveys,
analytics dashboards, error tracking, and feature flags require further
configuration or additional software. No transactions or conversions are
invented.

## Connect your PostHog Cloud project

1. Sign in at https://posthog.com and create a dedicated **VAYRAI** project.
2. In PostHog Project settings, find your **Project API key / project token**
   (typically starts with `phc_`). It is not a secret administrator API key.
3. Note the chosen ingestion region. Choose either US or EU Cloud and set
   the corresponding host below, **not** the user dashboard URL.
4. In Render > VAYRAI web service > Environment, add:

```dotenv
POSTHOG_PROJECT_TOKEN=phc_<the project token from your account>
POSTHOG_HOST=https://us.i.posthog.com
POSTHOG_ENABLED=false
POSTHOG_PRIVACY_REVIEWED=false
```

For an EU project, use `https://eu.i.posthog.com`. Only two exact hosts are
allowed, to prevent SSRF. Use Render's environment controls rather than
placing the token in repository source. The project token is public by nature,
but avoid copying any *secret* PostHog key into chat or source code.

5. Finalize VAYRAI's real legal entity, privacy disclosure, data-processing
   terms, analytics data retention and cross-border transfer details.
6. After that review is completed, mark `POSTHOG_PRIVACY_REVIEWED=true` and
   `PRIVACY_TERMS_APPROVED=true` only if they are factually accurate, and
   deliberately switch `POSTHOG_ENABLED=true`.
7. Test in a new private browser session. Before consent there should be no
   PostHog events; after selecting Accept analytics and navigating to an
   allowed page, a named `vayrai_*_view` event should appear in PostHog
   Activity. Check that refusing/revoking consent prevents subsequent events.
8. Confirm the project has appropriate spending limits, retention controls
   and permitted processing region. Do not turn on automatic data capture
   without additional review.

## No code installer on Render needed

Do **not** add `curl ... | sh` to Render's build command or start command.
Cloud analytics run through the configured HTTPS ingestion API. A CLI
installation on ephemeral Render containers would be discarded at redeploy
and would not connect event capture.

Sources: https://posthog.com/docs/getting-started/install
and https://posthog.com/docs/product-analytics/capture-events
and https://posthog.com/docs/product-analytics/schema-management
