#!/usr/bin/env python3
"""VAYRAI domain + PayPal sandbox preflight (read-only except OAuth token request).
Run locally using Python 3. No third-party packages required.
Never stores or prints secrets. Does not create subscriptions, plans or payments.
"""
import argparse
import base64
import getpass
import json
import re
import socket
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

SANDBOX = "https://api-m.sandbox.paypal.com"
DOMAIN = "https://vayrai.com"
EVENTS = {
    "PAYMENT.SALE.COMPLETED", "PAYMENT.SALE.REFUNDED",
    "PAYMENT.SALE.REVERSED", "BILLING.SUBSCRIPTION.CANCELLED",
    "BILLING.SUBSCRIPTION.SUSPENDED", "BILLING.SUBSCRIPTION.EXPIRED",
    "BILLING.SUBSCRIPTION.PAYMENT.FAILED",
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def domain_check():
    ok = True
    for host in ("vayrai.com", "www.vayrai.com"):
        try:
            addresses = sorted({r[4][0] for r in socket.getaddrinfo(host,443,socket.AF_INET)})
            print(host, "IPv4:", ", ".join(addresses))
            # Default certificate validation is required; public GET only.
            with build_opener().open("https://" + host + "/nexus", timeout=20) as r:
                body = r.read(250000).decode("utf-8",errors="replace")
                good = r.status == 200 and "VAYRAI" in body and "NEXUS" in body
                print("  HTTPS/NEXUS:", "PASS" if good else "CHECK")
                ok = ok and good
        except (OSError, URLError, HTTPError):
            print("  HTTPS/DNS check failed; inspect DNS and Render verification.")
            ok = False
    return ok

def api(path, token=None, credentials=None):
    if not path.startswith("/v1/"):
        raise ValueError("Unexpected API path")
    headers = {"Accept":"application/json"}
    data = None
    if credentials:
        headers["Authorization"] = "Basic " + base64.b64encode(
            (credentials[0]+":"+credentials[1]).encode()).decode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode({"grant_type":"client_credentials"}).encode()
    else:
        headers["Authorization"] = "Bearer " + token
    with build_opener(NoRedirect()).open(Request(SANDBOX+path,data=data,headers=headers),timeout=25) as r:
        return json.load(r)

def plan_check(plan, expected):
    cycles = plan.get("billing_cycles", [])
    regular = [c for c in cycles if c.get("tenure_type")=="REGULAR"]
    if len(cycles)!=1 or len(regular)!=1 or plan.get("status")!="ACTIVE":
        return False
    c = regular[0]
    freq = c.get("frequency",{})
    price = c.get("pricing_scheme",{}).get("fixed_price",{})
    try:
        return (freq.get("interval_unit")=="MONTH" and freq.get("interval_count")==1
            and c.get("total_cycles")==0 and price.get("currency_code")=="USD"
            and Decimal(str(price.get("value")))==Decimal(expected))
    except (InvalidOperation,ValueError,TypeError):
        return False

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain-only",action="store_true")
    args=parser.parse_args()
    dns_ok=domain_check()
    if args.domain_only:return 0 if dns_ok else 1
    print("\nRead-only PayPal SANDBOX checks. Use sandbox credentials only.")
    client=getpass.getpass("Sandbox Client ID: ").strip()
    secret=getpass.getpass("Sandbox Client Secret: ").strip()
    starter=input("Starter sandbox plan ID (P-...): ").strip()
    growth=input("Growth sandbox plan ID (P-...): ").strip()
    webhook=input("Sandbox webhook ID: ").strip()
    if not client or not secret or not all(re.fullmatch(r"P-[A-Za-z0-9]+",x) for x in (starter,growth)) or starter==growth or not re.fullmatch(r"[A-Za-z0-9-]+",webhook):
        print("Missing or invalid configuration.");return 1
    try:
        token=api("/v1/oauth2/token",credentials=(client,secret))["access_token"]
        print("Sandbox authentication: PASS")
        checks=[]
        for name,ident,expected in (("Starter",starter,199),("Growth",growth,399)):
            good=plan_check(api("/v1/billing/plans/"+ident,token=token),expected)
            print(name, "active USD monthly recurring plan:", "PASS" if good else "CHECK")
            checks.append(good)
        hook=api("/v1/notifications/webhooks/"+webhook,token=token)
        subscribed={e.get("name") for e in hook.get("event_types",[])}
        url_ok=hook.get("url")==DOMAIN+"/paypal/webhook"
        events_ok=EVENTS<=subscribed or "*" in subscribed
        print("Webhook URL:", "PASS" if url_ok else "CHECK")
        print("Required webhook events:", "PASS" if events_ok else "CHECK")
        if not events_ok:print("Missing events:", ", ".join(sorted(EVENTS-subscribed)))
        print("No subscriptions, payments or account settings changed.")
        return 0 if dns_ok and all(checks) and url_ok and events_ok else 1
    except HTTPError as e:
        print("Sandbox request failed: HTTP", e.code, "(check sandbox app credentials and IDs).")
    except (URLError,OSError,ValueError,KeyError,TypeError):
        print("Sandbox preflight failed; verify configuration and internet access.")
    return 1

if __name__=="__main__":
    raise SystemExit(main())
