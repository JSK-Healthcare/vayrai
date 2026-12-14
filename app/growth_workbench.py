"""Tenant-private growth intelligence: bounded aggregate imports and review-first plans.
No personal records, third-party credentials, model calls, spending or outbound actions.
Existing encrypted evidence storage is reused; no production schema migration.
"""
import json,re,math
from datetime import timedelta
from decimal import Decimal,InvalidOperation
from . import enterprise_evidence as ev,growth_scorecard as gs,tenant_autopilot,workforce
SOURCES={
 "ga4":("Google Analytics 4",("sessions","engaged_sessions","key_events")),
 "gsc":("Google Search Console",("impressions","clicks")),
 "shopify":("Shopify",("orders","revenue_minor","refund_minor")),
 "woocommerce":("WooCommerce",("orders","revenue_minor","refund_minor")),
 "crm":("CRM",("new_leads","qualified_leads","won_deals","opt_outs")),
 "campaign":("Campaign economics",("impressions","clicks","leads","new_customers","revenue_minor","delivery_cost_minor","spend_minor")),
}
MARKETS={
 "ZA":("South Africa","English","en-ZA","ZAR"),
 "US":("United States","English","en-US","USD"),
 "GB":("United Kingdom","English","en-GB","GBP"),
 "AU":("Australia","English","en-AU","AUD"),
 "DE":("Germany","German","de-DE","EUR"),
 "FR":("France","French","fr-FR","EUR"),
 "ES":("Spain","Spanish","es-ES","EUR"),
 "BR":("Brazil","Portuguese","pt-BR","BRL"),
}
COPY={
 "en":("Learn more","Explore your options","Ask for information"),
 "de":("Mehr erfahren","Entdecken Sie Ihre Möglichkeiten","Informationen anfragen"),
 "fr":("En savoir plus","Découvrez vos options","Demander des informations"),
 "es":("Más información","Explore sus opciones","Solicitar información"),
 "pt":("Saiba mais","Explore suas opções","Solicitar informações"),
}
MONEY={"shopify","woocommerce","campaign"}
CURRENCIES=set(gs.CURRENCIES)-{"OTHER"}|{"BRL"}
def eligible(c,t):return tenant_autopilot.eligible(c,t)
def key(source):
    if source not in SOURCES:raise ValueError("Unknown data source")
    return "growth-"+source
def counts(source,values):
    if source not in SOURCES or not isinstance(values,dict) or set(values)!=set(SOURCES[source][1]):raise ValueError("Invalid aggregate fields")
    out={}
    for k,v in values.items():
        if type(v) is not int or not 0<=v<=10**12:raise ValueError("Use non-negative whole counts or minor currency units")
        out[k]=v
    if source=="ga4" and out["engaged_sessions"]>out["sessions"]:raise ValueError("Engaged sessions cannot exceed sessions")
    if source=="gsc" and out["clicks"]>out["impressions"]:raise ValueError("Check click and impression counts")
    if source=="crm" and not out["won_deals"]<=out["qualified_leads"]<=out["new_leads"]:raise ValueError("Use a single lead cohort")
    if source=="campaign" and not out["new_customers"]<=out["leads"]<=out["clicks"]<=out["impressions"]:raise ValueError("Use one attributable campaign cohort")
    return out
def save(c,t,source,week,currency,values,consent):
    if consent is not True or not eligible(c,t):raise ValueError("Explicit consent and eligible workspace required")
    week=gs.check_week(week);values=counts(source,values)
    if source in MONEY and currency not in CURRENCIES:raise ValueError("Select the report currency")
    data={"source":source,"week":week,"currency":currency if source in MONEY else None,"values":values,"provenance":"subscriber_reported","schema":1}
    ev.save(c,t,key(source),json.dumps(data,separators=(",",":"),sort_keys=True))
def remove(c,t,source):
    if not eligible(c,t):raise ValueError("Workspace unavailable")
    c.execute("DELETE FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,ev.ident(t,key(source))))
def records(c,t):
    if not eligible(c,t):raise ValueError("Workspace unavailable")
    result={}
    for k in SOURCES:
        r=ev.get(c,t,key(k))
        if not r:continue
        d=json.loads(r["body"])
        if d.get("source")!=k or d.get("schema")!=1 or d.get("provenance")!="subscriber_reported":raise ValueError("Evidence integrity failed")
        d["values"]=counts(k,d["values"])
        result[k]=d
    return result
def ratio(n,d,scale=1):
    return round(n/d*scale,2) if d else None
def measures(source,v):
    if source=="ga4":return {"Engagement rate (%)":ratio(v["engaged_sessions"],v["sessions"],100),"Key events per session":ratio(v["key_events"],v["sessions"])}
    if source=="gsc":return {"Search click-through rate (%)":ratio(v["clicks"],v["impressions"],100)}
    if source in ("shopify","woocommerce"):return {"Reported revenue less refunds (minor units)":v["revenue_minor"]-v["refund_minor"],"Average order revenue (minor units)":ratio(v["revenue_minor"],v["orders"])}
    if source=="crm":return {"Lead qualification (%)":ratio(v["qualified_leads"],v["new_leads"],100),"Qualified-to-won (%)":ratio(v["won_deals"],v["qualified_leads"],100),"Recorded opt-outs":v["opt_outs"]}
    if source=="campaign":
        return {"CTR (%)":ratio(v["clicks"],v["impressions"],100),"Lead conversion (%)":ratio(v["leads"],v["clicks"],100),"Customer acquisition cost (minor units)":ratio(v["spend_minor"],v["new_customers"]),"Revenue / marketing spend":ratio(v["revenue_minor"],v["spend_minor"]),"Contribution after stated costs (minor units)":v["revenue_minor"]-v["delivery_cost_minor"]-v["spend_minor"]}
    raise ValueError("Unknown source")
def roadmap(data,objective,industry):
    if objective not in workforce.OBJECTIVES or industry not in workforce.INDUSTRIES:raise ValueError("Invalid business preference")
    tasks=["Record a comparable baseline and confirm customer permissions."]
    if "gsc" not in data:tasks.append("Import Search Console aggregate search evidence and run a website diagnostic.")
    elif data["gsc"]["values"]["impressions"]>=500 and measures("gsc",data["gsc"]["values"])["Search click-through rate (%)"]<2:tasks.append("Review search snippets and page relevance; test a title change against a baseline.")
    if "crm" not in data:tasks.append("Import aggregate CRM cohort outcomes and review opt-outs.")
    if "campaign" in data:
        v=data["campaign"]["values"]
        m=measures("campaign",v)
        if m["Contribution after stated costs (minor units)"]<0:tasks.append("Investigate negative measured contribution; keep spend unchanged pending review.")
        elif v["clicks"]>=100 and v["new_customers"]>=10:tasks.append("Test one creative variation with the same budget; compare attributable results.")
        else:tasks.append("Collect a larger comparable campaign cohort before drawing conclusions.")
    else:tasks.append("Collect campaign spend, revenue and attributable conversions before recommending budget changes.")
    focus={"growth":"Review one acquisition channel and one enquiry bottleneck.","campaign":"Prepare one controlled creative experiment.","operations":"Review lead triage and one recurring task.","profit":"Review recorded costs and contribution."}.get(objective,"Review the selected business objective.")
    return [{"period":"Days 1–30","actions":tasks},{"period":"Days 31–60","actions":[focus,"Prepare approved localized creative and use the existing private workforce to produce a reviewed draft."]},{"period":"Days 61–90","actions":["Compare equivalent completed periods in the same currency; document limitations.","Retain only changes supported by measured outcomes. Require explicit approval before spending or publishing."]}]
def localize(market):
    if market not in MARKETS:raise ValueError("Unsupported market")
    name,lang,locale,currency=MARKETS[market]
    return {"market":name,"language":lang,"locale":locale,"currency":currency,"calls_to_action":COPY[locale[:2]],"note":"Fixed reviewed phrase templates, not AI translation. Check local law, product claims and native-language copy before use."}
def creative_review(caption,alt,market):
    if not isinstance(caption,str) or not 1<=len(caption.strip())<=2200 or not isinstance(alt,str) or len(alt)>300:raise ValueError("Invalid creative input")
    if market not in MARKETS:raise ValueError("Unsupported market")
    checks=[]
    if not alt.strip():checks.append("Add descriptive alternative text for image accessibility.")
    if re.search(r"(?i)\b(guaranteed|cure|risk.free|100% effective|instant results)\b",caption):checks.append("Review absolute, health or financial claims; substantiate or remove.")
    if len(caption)>280:checks.append("Prepare a shorter version for short-text channels.")
    if not re.search(r"[.!?]",caption):checks.append("Check readability and punctuation.")
    return {"checks":checks,"status":"review_required" if checks else "basic_checks_passed","note":"Heuristic review only; does not verify claims, rights, translations or regulatory compliance."}
def dashboard(c,t):
    data=records(c,t);prefs=tenant_autopilot.onboarding_preferences(c,t)
    settings=tenant_autopilot.settings(c,t)
    return {"reports":[{"id":k,"label":SOURCES[k][0],"week":v["week"],"currency":v["currency"],"metrics":measures(k,v["values"])} for k,v in data.items()],"roadmap":roadmap(data,prefs["objective"],settings["industry"])}
