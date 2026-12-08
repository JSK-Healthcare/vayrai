"""Public VAYRAI smoke check. No credentials, no customer data, no billing.
Only the existing synthetic customer-reply pilot is POSTed with consent.
"""
import json,re,sys
import httpx
BASE="https://vayrai-nexus-preview.onrender.com"
DOMAIN="https://www.vayrai.com"
PAGES={
 "/":"VAYRAI<br><em>AI-powered</em><br>business growth.",
 "/assessment":"assessment-form",
 "/intelligence/try":"ai-example-select",
 "/workforce":"command-deck",
 "/solutions":"Customer",
 "/nexus":"NEXUS",
 "/nexus/command":"cmd-grid",
 "/nexus/studio":"Studio",
 "/nexus/omni":"OMNI",
 "/nexus/lab":"Lab",
 "/agent-os":"Agent",
 "/content-studio":"Content",
 "/social":"social-platform-card",
 "/operations":"Five coordinated AI functions",
 "/research":"Retrieve World Bank data",
 "/growth-scorecard":"Growth",
 "/value":"roi-benefit",
 "/subscription":"$300",
}
ASSETS=("/static/aurora.css","/static/aurora-core.svg","/static/aurora-portrait.svg","/static/social-brands.svg","/static/assessment.js","/static/aurora-assistant.js","/static/ai-showcase.js","/static/value-calculator.js")
def check(c,base):
    passed=0;failed=0
    for path,marker in PAGES.items():
        try:
            r=c.get(base+path)
            ok=r.status_code==200 and marker in r.text
        except httpx.HTTPError:ok=False
        print("VAYRAI_SITE_SMOKE site="+("domain" if base==DOMAIN else "render")+" route="+path+" result="+("pass" if ok else "fail"),flush=True)
        passed+=int(ok);failed+=int(not ok)
    for path in ASSETS:
        try:
            r=c.get(base+path)
            ok=r.status_code==200 and len(r.content)>100
        except httpx.HTTPError:ok=False
        print("VAYRAI_SITE_ASSET site="+("domain" if base==DOMAIN else "render")+" route="+path+" result="+("pass" if ok else "fail"),flush=True)
        passed+=int(ok);failed+=int(not ok)
    return passed,failed
def main():
    with httpx.Client(timeout=httpx.Timeout(55,connect=10),follow_redirects=False,trust_env=False) as c:
        a,b=check(c,BASE);d,e=check(c,DOMAIN)
        try:
            r=c.get(BASE+"/research",params={"kind":"market","selection":"ZA"})
            evidence=r.status_code==200 and "World Bank ↗</a>" in r.text and "South Africa — digital market context" in r.text
            print("VAYRAI_SITE_RESEARCH result="+("pass" if evidence else "unavailable"),flush=True)
        except httpx.HTTPError:print("VAYRAI_SITE_RESEARCH result=unavailable",flush=True)
        # Existing approved fictional example only. If the process already generated it, return the cached sample.
        try:
            r=c.post(BASE+"/intelligence/try",headers={"Origin":BASE},data={"task":"assistant","consent":"yes"})
            generated=r.status_code==200 and "Structured output validated" in r.text and "Reported generation cost: $0.00" in r.text
            print("VAYRAI_SITE_AI result="+("validated_zero_cost" if generated else "unavailable"),flush=True)
        except httpx.HTTPError:print("VAYRAI_SITE_AI result=unavailable",flush=True)
        print(f"VAYRAI_SITE_SUMMARY render_pass={a} render_fail={b} domain_pass={d} domain_fail={e}",flush=True)
        return int(bool(b+e))
if __name__=="__main__":sys.exit(main())
