from types import SimpleNamespace
from urllib.parse import urlsplit
from app import ga4_public as ga

def request(url,cookies=None,method="GET",headers=None):
    return SimpleNamespace(url=urlsplit(url),method=method,cookies=cookies or {},headers=headers or {})

def test_ga4_consent_and_scope(monkeypatch):
    monkeypatch.setenv("GA4_MEASUREMENT_ID","G-1RMQWX459T")
    monkeypatch.setenv("GA4_PUBLIC_TRACKING_ENABLED","true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    base="https://www.vayrai.com"
    assert ga.tag(request(base+"/"))==""
    assert ga.tag(request(base+"/",{"va_analytics_consent":"yes"}))==""
    assert ga.tag(request(base+"/",{ga.COOKIE:"no"}))==""
    consent={ga.COOKIE:"yes"}
    for path in ga.PATHS:assert ga.tag(request(base+path,consent))=="G-1RMQWX459T"
    for path in ("/portal","/portal/reporting","/assessment","/subscription","/checkout","/owner/access","/internal","/?token=secret","/?email=a","/privacy"):
        assert ga.tag(request(base+path,consent))==""
    assert not ga.tag(request("https://example.com/",consent))
    assert not ga.tag(request(base+"/",consent,method="POST"))
    assert ga.preference_allowed(request(base+"/",headers={"origin":base,"sec-fetch-site":"same-origin"}))
    assert not ga.preference_allowed(request(base+"/",headers={"origin":"https://other.example","sec-fetch-site":"cross-site"}))
    monkeypatch.setenv("GA4_PUBLIC_TRACKING_ENABLED","false")
    assert not ga.tag(request(base+"/",consent))

def test_ga4_policy_is_restricted():
    p=ga.policy("default-src 'self'")
    assert "https://www.googletagmanager.com" in p and "https://www.google-analytics.com" in p
    assert "'unsafe-inline'" not in p and "*" not in p
