"""VAYRAI -> PostHog privacy-preserving server-side pageview bridge.

Opt-in and configuration required, with a fixed event vocabulary. No third-party
client script, personal identity, email, IP address, query string, or raw URL is
forwarded. This does not install the hog management CLI.
"""
import hashlib
import os
import re
import httpx

PUBLIC_PAGE_EVENTS = {
    "/": "vayrai_homepage_view",
    "/assessment": "vayrai_assessment_page_view",
    "/subscription": "vayrai_pricing_page_view",
    "/growth-director": "vayrai_growth_director_view",
    "/growth-director/insights": "vayrai_growth_insights_view",
    "/guides/business-automation": "vayrai_automation_guide_view",
}
HOSTS = frozenset({"https://us.i.posthog.com", "https://eu.i.posthog.com"})
VISITOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{20,100}$")

def configured():
    return (
        os.getenv("POSTHOG_ENABLED", "false").lower() == "true"
        and os.getenv("POSTHOG_PRIVACY_REVIEWED", "false").lower() == "true"
        and os.getenv("PRIVACY_TERMS_APPROVED", "false").lower() == "true"
        and os.getenv("NEXUS_PUBLIC_DEMO_ONLY", "false").lower() != "true"
        and bool(re.fullmatch(r"phc_[A-Za-z0-9_-]{10,220}", os.getenv("POSTHOG_PROJECT_TOKEN", "")))
        and os.getenv("POSTHOG_HOST", "") in HOSTS
    )

def page_payload(path, visitor):
    if path not in PUBLIC_PAGE_EVENTS or not VISITOR_ID_PATTERN.fullmatch(visitor or ""):
        raise ValueError("Unsupported page or invalid anonymous visitor ID")
    anonymous_hash = hashlib.sha256(("vayrai:posthog:" + visitor).encode()).hexdigest()
    return {
        "token": os.environ["POSTHOG_PROJECT_TOKEN"],
        "event": PUBLIC_PAGE_EVENTS[path],
        "properties": {
            "distinct_id": "anonymous:" + anonymous_hash,
            "page_category": path,
            "$process_person_profile": False,
        },
    }

async def record_pageview(path, visitor, client=None):
    """Send only anonymized, consented events; never fail open."""
    if not configured():
        return False
    payload = page_payload(path, visitor)
    endpoint = os.environ["POSTHOG_HOST"] + "/i/v0/e/"
    try:
        if client is not None:
            response = await client.post(endpoint, json=payload)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(4, connect=2), follow_redirects=False) as session:
                response = await session.post(endpoint, json=payload)
        return 200 <= response.status_code < 300
    except (httpx.HTTPError, ValueError, TypeError):
        return False
