"""Read-only public release smoke checks. Never submits forms or makes payments.

Run: python -m scripts.commercial_smoke --origin https://vayrai.com
A pass verifies public transport and basic pages only, not commercial approval.
"""
import argparse
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request

MAX_BODY = 2_000_000
REQUIRED_HEADERS = ("Content-Security-Policy", "X-Content-Type-Options",
                    "X-Frame-Options", "Referrer-Policy")


def check_origin(origin):
    parsed = urllib.parse.urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        raise ValueError("Use an HTTPS origin without credentials, path or query")
    return origin.rstrip("/")


class SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if new.scheme != "https" or new.netloc != old.netloc:
            raise urllib.error.URLError("Cross-origin or insecure redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def run(origin, timeout=20):
    origin = check_origin(origin)
    opener = urllib.request.build_opener(
        SameOriginRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    checks = {}
    for path in ("/", "/health", "/subscription", "/privacy", "/terms"):
        try:
            req = urllib.request.Request(origin + path, headers={"User-Agent": "VAYRAI-release-smoke/1.0"})
            with opener.open(req, timeout=timeout) as response:
                body = response.read(MAX_BODY + 1)
                status = response.status
                missing = [name for name in REQUIRED_HEADERS if not response.headers.get(name)]
                ok = status == 200 and not missing and 0 < len(body) <= MAX_BODY
                if path == "/subscription":
                    text = body.decode("utf-8", errors="replace")
                    ok = ok and ("300" in text) and ("Professional" in text)
                checks[path] = {"passed": ok, "status": status, "missing_security_headers": missing}
        except (OSError, ValueError, urllib.error.URLError) as error:
            checks[path] = {"passed": False, "error_type": type(error).__name__}
    return {"public_smoke_passed": all(item["passed"] for item in checks.values()),
            "commercial_readiness_verified": False, "checks": checks,
            "scope": "Read-only HTTPS, public routes, basic pricing and response headers. No payment or customer-data tests."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args()
    if not 0 < args.timeout <= 60:
        parser.error("Timeout must be between 0 and 60 seconds")
    try:
        report = run(args.origin, args.timeout)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return 0 if report["public_smoke_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
