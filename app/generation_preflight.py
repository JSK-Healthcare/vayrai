"""Operator-enabled, public-data-only OpenRouter zero-price generation smoke test.
No customer records, no tools, no paid fallback. At most one request per process.
"""
import os
import json
from decimal import Decimal, InvalidOperation
import httpx
from . import model_router

_ran=False
def enabled():
    return (os.getenv("AI_GENERATION_PREFLIGHT")=="true" and
        os.getenv("NEXUS_PUBLIC_DEMO_ONLY")=="true" and
        os.getenv("AI_ENABLED")=="false" and
        os.getenv("BILLING_CHECKOUT_ENABLED")=="false" and
        os.getenv("AUTONOMY_ENABLED")=="false")

async def inspect(c):
    key=os.getenv("OPENROUTER_API_KEY","")
    if not key or key!=key.strip() or any(ord(x)<33 or ord(x)>126 for x in key):return "invalid_key"
    h={"Authorization":"Bearer "+key}
    r=await c.get("https://openrouter.ai/api/v1/key",headers=h)
    r.raise_for_status()
    if r.json()["data"].get("is_free_tier") is not True:return "free_tier_not_confirmed"
    # The documented free router and strict zero pricing for all price dimensions.
    # No fallback list, tools, plugins or customer details.
    payload={"model":"openrouter/free","messages":[{"role":"system","content":model_router.instructions("marketing")},{"role":"user","content":json.dumps({"channel":"website","topic":"free assessment"})}],"max_tokens":500,"temperature":0.2,"stream":False,"provider":{"max_price":{"prompt":0,"completion":0,"request":0,"image":0},"allow_fallbacks":False}}
    r=await c.post("https://openrouter.ai/api/v1/chat/completions",headers=h,json=payload)
    r.raise_for_status()
    d=r.json()
    usage=d.get("usage") or {}
    cost=usage.get("cost")
    if cost is None:return "cost_unreported"
    if Decimal(str(cost))!=0:return "nonzero_cost_reported"
    text=d["choices"][0]["message"]["content"]
    model_router.validate(text)
    return "passed_zero_cost_structured_output"

async def run(client=None):
    global _ran
    if _ran or not enabled():return "disabled"
    _ran=True
    try:
        if client is not None:result=await inspect(client)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30,connect=5),follow_redirects=False,trust_env=False) as c:
                result=await inspect(c)
    except httpx.HTTPStatusError as e:result="http_"+str(e.response.status_code)
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,InvalidOperation,httpx.HTTPError):result="invalid_or_unavailable_response"
    print("VAYRAI_AI_GENERATION provider=openrouter result="+result+" customer_data=false paid_fallback=false",flush=True)
    return result
