"""Generation checks for every configured provider; fail closed on unverified billing."""
import os, asyncio, json, re
import httpx
from . import model_router, free_generation, generation_preflight

_ran=False
TASK="marketing"
ANSWERS={"channel":"website","topic":"free assessment"}
STRATEGY={"objective":"growth","industry":"services"}
def enabled():
    return os.getenv("AI_GENERATION_SUITE")=="true" and all(os.getenv(k)==v for k,v in {
        "NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","AI_GENERATION_PREFLIGHT":"false"}.items())

async def probe_model(c,m):
    # A metadata authentication result is not free-plan verification.
    if os.getenv("MODEL_"+m.provider.upper()+"_FREE_VERIFIED")!="true":
        return "blocked_free_plan_unverified"
    key=os.getenv(m.key,"")
    if not key or key!=key.strip():return "invalid_key"
    url=m.url
    system=model_router.instructions("strategy")+" Use one short sentence per field."
    facts=json.dumps(STRATEGY)
    h={"Authorization":"Bearer "+key}
    if m.provider=="gemini":
        h={"x-goog-api-key":key}
        payload={"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":"user","parts":[{"text":facts}]}],"generationConfig":{"maxOutputTokens":1600,"temperature":0.2,"responseMimeType":"application/json"}}
    else:
        if m.provider=="cloudflare":
            account=os.getenv("CLOUDFLARE_ACCOUNT_ID","")
            if not re.fullmatch(r"[A-Fa-f0-9]{32}",account):return "invalid_account"
            url=url.format(account=account)
        payload={"model":m.model,"messages":[{"role":"system","content":system},{"role":"user","content":facts}],"temperature":0.2,"max_tokens":1600}
        if m.provider=="groq":
            payload.pop("max_tokens")
            payload["max_completion_tokens"]=1600
            payload["reasoning_effort"]="none" if m.model.startswith("qwen/") else "low"
            payload["response_format"]={"type":"json_object"}
    r=await c.post(url,headers=h,json=payload)
    r.raise_for_status();d=r.json()
    if m.provider=="gemini":
        text="".join(p.get("text","") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))
    else:
        text=free_generation.response_text(d)
    try:model_router.validate(text)
    except (ValueError,TypeError):return "structured_output_invalid"
    return "passed_free_plan_attested_cost_not_independently_reported"

async def run(client=None):
    global _ran
    if _ran or not enabled():return {}
    _ran=True
    async def perform(c):
        results={}
        for plain,label in ((True,"openrouter_text"),(False,"openrouter_structured")):
            if not plain and results.get("openrouter_text")!="passed_zero_cost_text":
                results[label]="blocked_text_probe_failed";continue
            try:
                result=await free_generation.generate(c,TASK,ANSWERS,plain=plain)
                results[label]=result["result"]
            except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
                results[label]=free_generation.safe_error(e)
        for label,m in model_router.MODELS.items():
            if m.provider=="openrouter":continue
            try:results[label]=await probe_model(c,m)
            except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
                results[label]=free_generation.safe_error(e)
        for k,v in results.items():
            print("VAYRAI_GENERATION_SUITE test="+k+" result="+v+" customer_data=false",flush=True)
        return results
    if client is not None:return await perform(client)
    async with httpx.AsyncClient(timeout=httpx.Timeout(28,connect=5),follow_redirects=False,trust_env=False) as c:return await perform(c)
