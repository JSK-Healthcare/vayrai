"""Staged read-only Shopify pilot inventory observation.
Own-organisation client-credentials grant only; never uses the ChatGPT connector token.
No products, orders, customer details or mutation operations are requested.
"""
import os,re,json
import httpx
from . import pilot_access
# Shopify Shop.myshopifyDomain for JSK, distinct from the public storefront alias.
SHOP="93zb8t-si.myshopify.com"
VERSION="2026-10"
QUERY="{ shop { currencyCode } productsCount(limit: 10000) { count precision } }"
class PilotError(ValueError):
    """Fixed diagnostic code only; never provider response bodies or credentials."""
    def __init__(self,code):
        self.code=code
        super().__init__(code)

def ready(t):
    return t==pilot_access.ID and pilot_access.enabled() and os.getenv("SHOPIFY_PILOT_READ_ENABLED")=="true" and all(os.getenv(k) for k in ("SHOPIFY_PILOT_CLIENT_ID","SHOPIFY_PILOT_CLIENT_SECRET"))
async def observe(t,client=None):
    if not ready(t):raise ValueError("Shopify pilot not authorised")
    async def call(h):
        r=await h.post("https://"+SHOP+"/admin/oauth/access_token",data={"grant_type":"client_credentials","client_id":os.environ["SHOPIFY_PILOT_CLIENT_ID"].strip(),"client_secret":os.environ["SHOPIFY_PILOT_CLIENT_SECRET"].strip()},follow_redirects=False)
        if r.status_code!=200:
            # Categorise only documented error codes, not arbitrary provider text.
            code="token_http_"+str(r.status_code)
            known=("shop_not_permitted","application_cannot_be_found","app_not_installed","invalid_client","invalid_request","unauthorized_client","invalid_grant","access_denied","unsupported_grant_type")
            # Shopify may return either an OAuth JSON error or a plain-text
            # "Oauth error CODE:" response. Only emit the fixed category.
            try:
                error=r.json().get("error","")
                if error in known:code=error
            except (ValueError,TypeError,AttributeError):pass
            if code.startswith("token_http_"):
                match=re.search(r"(?i)oauth error ([a-z_]+)\s*:",r.text[:4096])
                if match and match.group(1).lower() in known:code=match.group(1).lower()
            if code.startswith("token_http_"):
                # Some Shopify responses wrap the OAuth error in an HTML page
                # or a nested errors object. Only emit a fixed allowlisted label.
                body=r.text[:4096].lower()
                for label in known:
                    if re.search(r"(?<![a-z0-9_])"+label+r"(?![a-z0-9_])",body):
                        code=label
                        break
                else:
                    if "client credentials cannot be performed on this shop" in body:
                        code="shop_not_permitted"
                    elif "invalid api key or access token" in body:
                        code="invalid_credentials"
                    elif "invalid client secret" in body:
                        code="invalid_client"
            raise PilotError(code)
        d=r.json();token=d.get("access_token");scope=d.get("scope","")
        if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{20,8192}",token):raise PilotError("token_format_invalid")
        if not isinstance(scope,str) or set(scope.split(","))!={"read_products"}:raise PilotError("scope_mismatch")
        async with h.stream("POST","https://"+SHOP+"/admin/api/"+VERSION+"/graphql.json",headers={"X-Shopify-Access-Token":token},json={"query":QUERY},follow_redirects=False) as response:
            if response.status_code!=200:raise PilotError("graphql_http_"+str(response.status_code))
            raw=bytearray()
            async for chunk in response.aiter_bytes():
                raw.extend(chunk)
                if len(raw)>64000:raise ValueError("Oversized Shopify response")
        d=json.loads(raw)
        if d.get("errors"):raise PilotError("graphql_error")
        currency=d["data"]["shop"]["currencyCode"];v=d["data"]["productsCount"]
        if not re.fullmatch(r"[A-Z]{3}",currency) or type(v["count"]) is not int or not 0<=v["count"]<=10000 or v["precision"] not in ("EXACT","AT_LEAST"):raise ValueError("Invalid Shopify counts")
        return {"source":"shopify","store":SHOP,"currency":currency,"product_count":v["count"],"precision":v["precision"],"provenance":"provider_response","scope":"catalogue count only; no sales or order data"}
    try:
        if client is not None:return await call(client)
        async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as h:return await call(h)
    except (httpx.HTTPError,KeyError,TypeError,AttributeError):raise ValueError("Shopify pilot unavailable") from None
