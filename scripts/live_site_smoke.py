"""Public VAYRAI smoke check. No credentials, no customer data, no billing.
Only the existing synthetic customer-reply pilot is POSTed with consent.
"""
import json,re,sys
import httpx
BASE="https://vayrai-nexus-preview.onrender.com"
DOMAIN="https://www.vayrai.com"
PAGES={
 "/":"VAYRAI<br><em>AI-powered</em><br>business growth.",
 "/test-centre":"Open and test",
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
TASKS=("assistant","strategy","creative","assessment","research","operations","social_campaign","sales_review","executive_review")
def main():
    with httpx.Client(timeout=httpx.Timeout(55,connect=10),follow_redirects=False,trust_env=False) as c:
        a,b=check(c,BASE);d,e=check(c,DOMAIN)
        results=[]
        def verify(name,fn):
            try:ok=bool(fn())
            except (httpx.HTTPError,ValueError,KeyError,TypeError):ok=False
            results.append(ok)
            print("VAYRAI_FUNCTION name="+name+" result="+("pass" if ok else "fail"),flush=True)
        def health():
            r=c.get(DOMAIN+"/health");j=r.json()
            return r.status_code==200 and j["status"]=="ok" and j["subscription_usd"]==300 and j["subscription_plan"]=="professional" and j["live_payment_enabled"] is False
        verify("health_price_no_live_payment",health)
        for path in ("/portal","/portal/operations","/internal/launch/readiness"):
            verify("private_block_"+path,lambda path=path:c.get(DOMAIN+path).status_code==403)
        verify("checkout_blocked",lambda:c.post(DOMAIN+"/subscribe").status_code==403)
        verify("arbitrary_prompt_blocked",lambda:c.post(DOMAIN+"/intelligence/try",headers={"Origin":DOMAIN},data={"task":"invalid","consent":"yes"}).status_code==422)
        verify("no_consent_blocked",lambda:c.post(DOMAIN+"/intelligence/try",headers={"Origin":DOMAIN},data={"task":"assistant","consent":"no"}).status_code==422)
        for kind in ("report","creative","calendar","json"):
            def exported(kind=kind):
                r=c.get(DOMAIN+"/workforce/export",params={"kind":kind,"industry":"services","objective":"growth","channel":"website"})
                if r.status_code!=200 or len(r.content)<100:return False
                if kind=="json":
                    j=r.json()
                    return len(j.get("tasks",[]))==7 and j.get("external_actions")==0 and j.get("state")=="awaiting_review"
                if kind=="creative":return "<svg" in r.text
                if kind=="calendar":return "," in r.text and len(r.text.splitlines())>=3
                return "VAYRAI" in r.text
            verify("mission_export_"+kind,exported)
        for country,name in (("ZA","South Africa"),("US","United States"),("GB","United Kingdom")):
            verify("research_"+country,lambda country=country,name=name:(lambda r:r.status_code==200 and "World Bank ↗</a>" in r.text and name+" — digital market context" in r.text)(c.get(DOMAIN+"/research",params={"kind":"market","selection":country})))
        ai_pass=0
        for task in TASKS:
            try:
                r=c.post(DOMAIN+"/intelligence/try",headers={"Origin":DOMAIN},data={"task":task,"consent":"yes"})
                ok=r.status_code==200 and "Structured output validated" in r.text and "Reported generation cost: $0.00" in r.text
                state="cached" if ok and "Shared AI-generated example" in r.text else "generated" if ok else "unavailable"
            except httpx.HTTPError:ok=False;state="unavailable"
            ai_pass+=int(ok)
            print("VAYRAI_LIVE_TASK task="+task+" result="+state,flush=True)
        print(f"VAYRAI_SITE_SUMMARY render_pass={a} render_fail={b} domain_pass={d} domain_fail={e}",flush=True)
        print(f"VAYRAI_FUNCTION_SUMMARY passed={sum(results)} failed={len(results)-sum(results)} ai_pass={ai_pass} ai_total={len(TASKS)}",flush=True)
        return int(bool(b+e or not all(results) or ai_pass!=len(TASKS)))
if __name__=="__main__":sys.exit(main())
