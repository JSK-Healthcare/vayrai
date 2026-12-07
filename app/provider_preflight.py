"""One-time read-only credential and model metadata checks; no inference or billing."""
import asyncio, os, re
import httpx
from . import model_router

def enabled():
    return (os.getenv("AI_PROVIDER_PREFLIGHT")=="true"
        and os.getenv("NEXUS_PUBLIC_DEMO_ONLY")=="true"
        and os.getenv("AI_ENABLED")=="false"
        and os.getenv("BILLING_CHECKOUT_ENABLED")=="false")

def credentials(key):
    v=os.getenv(key,"")
    if not v or v!=v.strip() or any(ord(c)<33 or ord(c)>126 for c in v):
        return None
    return v

async def inspect(provider,c):
    models=[m for m in model_router.MODELS.values() if m.provider==provider]
    key=credentials(models[0].key)
    if not key:return "missing_or_invalid_format","unverified","unverified"
    headers={"Authorization":"Bearer "+key}
    try:
        if provider=="groq":
            r=await c.get("https://api.groq.com/openai/v1/models",headers=headers)
            r.raise_for_status()
            ids={m["id"] for m in r.json()["data"]}
            return "authenticated",",".join("present" if m.model in ids else "not_listed" for m in models),"unverified"
        if provider=="gemini":
            r=await c.get("https://generativelanguage.googleapis.com/v1beta/models",headers={"x-goog-api-key":key},params={"pageSize":100})
            r.raise_for_status();d=r.json()
            ids={m["name"] for m in d["models"] if "generateContent" in m.get("supportedGenerationMethods",[])}
            return "authenticated","present" if "models/"+models[0].model in ids else ("not_in_first_page" if d.get("nextPageToken") else "not_listed"),"unverified"
        if provider=="openrouter":
            r=await c.get("https://openrouter.ai/api/v1/key",headers=headers)
            r.raise_for_status();data=r.json()["data"]
            free=data.get("is_free_tier")
            return "authenticated","not_tested","free_tier_reported" if free is True else "not_free_tier_reported" if free is False else "unverified"
        if provider=="cloudflare":
            account=os.getenv("CLOUDFLARE_ACCOUNT_ID","")
            if not re.fullmatch(r"[A-Fa-f0-9]{32}",account):return "invalid_account_format","unverified","unverified"
            r=await c.get("https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/models/search",headers=headers,params={"search":models[0].model,"per_page":50})
            r.raise_for_status();d=r.json()
            if d.get("success") is not True:return "metadata_rejected","unverified","unverified"
            ids={m["name"] for m in d["result"]}
            return "authenticated","present" if models[0].model in ids else "not_in_search_results","unverified"
        return "unsupported","unverified","unverified"
    except httpx.HTTPStatusError as e:
        return "http_"+str(e.response.status_code),"unverified","unverified"
    except (httpx.HTTPError,KeyError,TypeError,ValueError,AttributeError):
        return "metadata_unavailable","unverified","unverified"

async def run(client=None):
    if not enabled():return {}
    async def perform(c):
        names=("groq","gemini","openrouter","cloudflare")
        results=await asyncio.gather(*(inspect(p,c) for p in names))
        out=dict(zip(names,results))
        for p,(auth,models,billing) in out.items():
            print("VAYRAI_AI_PREFLIGHT provider="+p+" auth="+auth+" models="+models+" tier="+billing,flush=True)
        print("VAYRAI_AI_PREFLIGHT complete metadata_only=true inference=false",flush=True)
        return out
    if client is not None:return await perform(client)
    async with httpx.AsyncClient(timeout=httpx.Timeout(12,connect=5),follow_redirects=False,trust_env=False) as c:
        return await perform(c)
