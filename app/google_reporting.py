"""Staged Google reporting read adapters. Not exposed as a public OAuth route.
Require separate approved reporting scopes and a short-lived token from a future
customer-consented OAuth flow. No tokens, raw reports or personal data retained.
"""
import os,re,json,math
from datetime import date,timedelta
from urllib.parse import quote
from decimal import Decimal,InvalidOperation
import httpx
from . import omni2,growth_scorecard
class ReportingFailure(ValueError):
    # Only predefined reason codes; never provider messages, property names or credentials.
    def __init__(self,reason):
        self.reason=reason
        super().__init__(reason)

SCOPES={"ga4":"https://www.googleapis.com/auth/analytics.readonly","gsc":"https://www.googleapis.com/auth/webmasters.readonly"}
def ready(kind,tenant=None):
    from . import pilot_access
    return kind in SCOPES and (os.getenv("GOOGLE_REPORTING_"+kind.upper()+"_APPROVED")=="true" or (os.getenv("GOOGLE_REPORTING_PRIVATE_TEST_ENABLED")=="true" and tenant==pilot_access.ID and pilot_access.enabled()))
def valid_token(token):
    return isinstance(token,str) and bool(re.fullmatch(r"[A-Za-z0-9._~+/-]{20,8192}={0,2}",token))
def period(week):
    start=date.fromisoformat(growth_scorecard.check_week(week))
    return {"startDate":start.isoformat(),"endDate":(start+timedelta(days=6)).isoformat()}
def property_id(kind,value):
    if not isinstance(value,str):raise ValueError("Invalid reporting property")
    if kind=="ga4" and re.fullmatch(r"[1-9][0-9]{0,19}",value):return value
    if kind=="gsc":
        if value.startswith("sc-domain:"):
            host=omni2.canonical(value.removeprefix("sc-domain:"))
            return "sc-domain:"+host.removeprefix("https://").rstrip("/")
        url=omni2.canonical(value)
        if value==url:return url
    raise ValueError("Enter an authorised GA4 property ID or canonical Search Console domain/root property")
def whole(value):
    try:n=Decimal(str(value))
    except (InvalidOperation,ValueError):raise ValueError("Invalid provider count") from None
    if not n.is_finite() or n<0 or n>10**12 or n!=n.to_integral_value():raise ValueError("Invalid provider count")
    return int(n)
async def bounded_json(r):
    raw=bytearray()
    async for chunk in r.aiter_bytes():
        raw.extend(chunk)
        if len(raw)>500000:raise ReportingFailure("report_invalid_response")
    return json.loads(raw)

def denial(status,data):
    # Match only known provider reason codes. Never retain messages or metadata.
    error=data.get("error",{}) if isinstance(data,dict) else {}
    if not isinstance(error,dict):error={}
    reasons=[]
    for field in ("details","errors"):
        items=error.get(field,[])
        if isinstance(items,list):
            reasons.extend(x.get("reason") for x in items if isinstance(x,dict))
    if status==403:
        if any(x in ("SERVICE_DISABLED","API_DISABLED","accessNotConfigured") for x in reasons):return "report_api_disabled_for_client"
        if any(x in ("ACCESS_TOKEN_SCOPE_INSUFFICIENT","insufficientPermissions") for x in reasons):return "report_scope_denied"
        if any(x in ("userRateLimitExceeded","rateLimitExceeded","quotaExceeded","RATE_LIMIT_EXCEEDED") for x in reasons):return "report_quota"
    return {401:"report_token_rejected",403:"report_permission_or_api_disabled",404:"report_property_not_found",429:"report_quota"}.get(status,"report_http_error")

async def discover_gsc(prop,token,scopes,client,tenant=None):
    if not ready("gsc",tenant) or not valid_token(token) or SCOPES["gsc"] not in scopes:raise ReportingFailure("oauth_scope_missing")
    prop=property_id("gsc",prop)
    try:
        async with client.stream("GET","https://www.googleapis.com/webmasters/v3/sites",headers={"Authorization":"Bearer "+token,"Accept":"application/json"},follow_redirects=False) as r:
            status=r.status_code
            try:data=await bounded_json(r)
            except (ValueError,TypeError):data={}
        if status!=200:raise ReportingFailure(denial(status,data))
        if not isinstance(data,dict) or "error" in data:raise ReportingFailure("report_invalid_response")
        sites=data.get("siteEntry",[])
        if not isinstance(sites,list):raise ReportingFailure("report_invalid_response")
        # Only check the explicitly selected property. Discard all unrelated properties.
        matching=[x.get("permissionLevel") for x in sites if isinstance(x,dict) and x.get("siteUrl")==prop]
        for level in ("siteOwner","siteFullUser","siteRestrictedUser"):
            if level in matching:return level
        raise ReportingFailure("report_property_not_granted")
    except httpx.HTTPError:raise ReportingFailure("report_network_error") from None

async def collect(kind,prop,week,token,scopes,client=None,tenant=None):
    if not ready(kind,tenant) or not valid_token(token) or not isinstance(scopes,(set,frozenset,list,tuple)) or SCOPES[kind] not in scopes:raise ValueError("Reporting approval or consent unavailable")
    prop=property_id(kind,prop);bounds=period(week)
    if kind=="ga4":
        names=("sessions","engagedSessions","keyEvents")
        url="https://analyticsdata.googleapis.com/v1beta/properties/"+prop+":runReport"
        payload={"dateRanges":[bounds],"metrics":[{"name":k} for k in names],"limit":"1"}
    else:
        url="https://www.googleapis.com/webmasters/v3/sites/"+quote(prop,safe="")+"/searchAnalytics/query"
        payload={**bounds,"type":"web","dataState":"final","rowLimit":1}
    async def query(c):
        async with c.stream("POST",url,json=payload,headers={"Authorization":"Bearer "+token,"Accept":"application/json"},follow_redirects=False) as r:
            status=r.status_code
            try:data=await bounded_json(r)
            except (ValueError,TypeError):
                if status==200:raise
                data={}
            if status!=200:raise ReportingFailure(denial(status,data))
        if not isinstance(data,dict) or "error" in data:raise ValueError("Invalid report response")
        rows=data.get("rows",[])
        # Google may omit protobuf default fields, including rowCount=0.
        # Require positive evidence of a GA4 report schema, not an arbitrary empty JSON object.
        if kind=="ga4" and rows==[]:
            headers=data.get("metricHeaders")
            valid_headers=isinstance(headers,list) and all(isinstance(h,dict) for h in headers) and [h.get("name") for h in headers]==list(names)
            valid_kind=data.get("kind")=="analyticsData#runReport"
            if data.get("rowCount",0) not in (0,"0") or not (valid_headers or (valid_kind and headers in (None,[]))):
                raise ValueError("Unexpected empty Analytics report")
        if rows==[]:
            return {"source":kind,"week":week,"values":{},"provenance":"provider_response","observation":"no_rows","limitations":"Google returned no report rows for this period. Access succeeded; metrics are unavailable, not zero."}
        if not isinstance(rows,list) or len(rows)!=1:raise ValueError("No complete aggregate observation")
        if kind=="ga4":
            if [h.get("name") for h in data["metricHeaders"]]!=list(names):raise ValueError("Unexpected report metrics")
            vals=rows[0]["metricValues"]
            if len(vals)!=3:raise ValueError("Unexpected report metrics")
            result={k:whole(v["value"]) for k,v in zip(("sessions","engaged_sessions","key_events"),vals)}
            if result["engaged_sessions"]>result["sessions"]:raise ValueError("Inconsistent metrics")
        else:
            result={k:whole(rows[0][k]) for k in ("impressions","clicks")}
            if result["clicks"]>result["impressions"]:raise ValueError("Inconsistent metrics")
        return {"source":kind,"week":week,"values":result,"provenance":"provider_response","observation":"metrics","limitations":"Aggregate only; no dimensions, identities or credentials stored. Missing report is not zero."}
    try:
        if client is not None:return await query(client)
        async with httpx.AsyncClient(timeout=20,trust_env=False,follow_redirects=False) as c:return await query(c)
    except ReportingFailure:raise
    except httpx.HTTPError:raise ReportingFailure("report_network_error") from None
    except (ValueError,TypeError,KeyError,AttributeError,IndexError):raise ReportingFailure("report_invalid_response") from None
