"""Explicit, separate consent for limited public Google Analytics collection."""
import os,re
ORIGINS={"https://www.vayrai.com","https://vayrai.com"}
PATHS=frozenset({"/","/workforce","/solutions","/operations","/value","/social","/markets"})
COOKIE="va_ga4_preference"
def measurement_id():
    v=os.getenv("GA4_MEASUREMENT_ID","")
    return v if os.getenv("GA4_PUBLIC_TRACKING_ENABLED")=="true" and re.fullmatch(r"G-[A-Z0-9]{6,20}",v) and os.getenv("NEXUS_PUBLIC_DEMO_ONLY","false")!="true" else ""
def eligible(request):
    return (request.method=="GET" and request.url.hostname in ("www.vayrai.com","vayrai.com") and request.url.path in PATHS and not request.url.query)
def tag(request):
    return measurement_id() if eligible(request) and request.cookies.get(COOKIE)=="yes" else ""
def preference_allowed(request):
    return request.headers.get("origin") in ORIGINS and request.headers.get("sec-fetch-site","same-origin") in ("same-origin","none")
def policy(value):
    return value+"; script-src 'self' https://www.googletagmanager.com; connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://analytics.google.com https://region1.analytics.google.com https://www.googletagmanager.com; img-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://www.googletagmanager.com"
