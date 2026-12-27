"""Opt-in release evidence from independent GitHub runner, no payments or customer writes."""
import os
import ssl
import urllib.request
import urllib.error
import json
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("GITHUB_HEAD_REF") != "commercial-security-evidence-20261212",
    reason="Independent live release audit only")

ORIGIN = "https://www.vayrai.com"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def read(path):
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req = urllib.request.Request(ORIGIN + path, headers={"User-Agent":"VAYRAI-release-security-audit/1.0"})
    try:
        with opener.open(req, timeout=12) as response:
            return response.status, response.headers, response.read(2000000)
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read(10000)

@pytest.mark.parametrize("path", ["/", "/health", "/subscription", "/terms", "/privacy", "/data-processing"])
def test_https_security_headers(path):
    status, h, body = read(path)
    assert status == 200
    assert h.get("X-Content-Type-Options","").lower() == "nosniff"
    assert h.get("X-Frame-Options","").upper() == "DENY"
    assert h.get("Referrer-Policy","").lower() == "no-referrer"
    assert "frame-ancestors 'none'" in h.get("Content-Security-Policy","")
    assert "max-age=" in h.get("Strict-Transport-Security","")
    assert body

@pytest.mark.parametrize("path", ["/portal", "/portal/studio", "/portal/workforce", "/portal/nexus", "/portal/operations", "/internal/launch/readiness"])
def test_unauthenticated_private_routes_denied(path):
    status, h, body = read(path)
    assert status in (401,403,404)
    assert "no-store" in h.get("Cache-Control","")
    assert "noindex" in h.get("X-Robots-Tag","")

def test_current_release_is_closed():
    status, h, body = read("/health")
    assert status == 200
    data = json.loads(body)
    assert data["database_backend"] == "postgres_commercial"
    assert data["paypal_mode"] == "live"
    assert data["subscription_usd"] == 300
    assert data["live_payment_enabled"] is False
