"""Customer-facing synthetic example pilot. Never accept or forward customer data.

One generation attempt per predefined task per running process; successful
outputs are shared within that process. No durable quota or customer account.
"""
import asyncio
import os
from datetime import datetime, timezone
import httpx
from . import free_generation

TASKS={
 "strategy":{"title":"Business growth plan","task":"strategy","facts":{"objective":"growth","industry":"services"},"description":"Prepare a customer acquisition strategy for a fictional service business."},
 "creative":{"title":"Marketing campaign brief","task":"creative","facts":{"objective":"campaign","industry":"retail","channel":"website"},"description":"Draft campaign copy, video script and a visual direction for a sample retailer."},
 "assessment":{"title":"Business readiness assessment","task":"assessment","facts":{"industry":"services","goal":"sales","visibility":"some","followup":"manual","content":"rare","operations":"manual"},"description":"Analyze a fictional business with manual follow-up and inconsistent marketing."},
 "research":{"title":"Market research protocol","task":"research","facts":{"objective":"growth","industry":"hospitality"},"description":"Create research questions and evidence criteria, without claiming live research."},
 "operations":{"title":"Operational efficiency plan","task":"strategy","facts":{"objective":"operations","industry":"retail"},"description":"Identify repetitive work and propose a measurable workflow experiment."},
 "assistant":{"title":"AI customer assistant","task":"assistant","facts":{"scenario":"sample service desk","question":"appointment enquiry"},"description":"Draft a helpful booking reply without inventing availability or collecting customer data."},
 "social_campaign":{"title":"Social media campaign AI","task":"social_campaign","facts":{"industry":"services","channel":"linkedin","goal":"qualified enquiries"},"description":"Generate channel-specific copy, a visual brief and measurable campaign objective."},
 "sales_review":{"title":"Sales qualification AI","task":"sales_review","facts":{"scenario":"fictional service business","stage":"new enquiry","goal":"qualify without pressure"},"description":"Create a qualification checklist, follow-up draft and consent-aware stop condition."},
 "executive_review":{"title":"Executive review AI","task":"executive_review","facts":{"scenario":"fictional weekly review","signal":"slower response time","goal":"operational improvement"},"description":"Turn a reported deterioration into a test, measure and decision criterion."},
}
MAX_ATTEMPTS=9
_attempted=set()
_cache={}
_lock=asyncio.Lock()
def ready():
    flags={"PUBLIC_AI_PILOT_ENABLED":"true","AI_LAB_OPENROUTER_VERIFIED":"true",
           "MODEL_OPENROUTER_FREE_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true",
           "NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","MODEL_ROUTER_ENABLED":"false",
           "BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false",
           "AUTONOMY_KILL_SWITCH":"true","AI_GENERATION_SUITE":"false",
           "AI_GENERATION_PREFLIGHT":"false","AI_PROVIDER_PREFLIGHT":"false"}
    return all(os.getenv(k)==v for k,v in flags.items()) and bool(os.getenv("OPENROUTER_API_KEY"))
def status():
    return {k:("ready" if k in _cache else "unavailable" if k in _attempted else "not_generated") for k in TASKS}
async def generate(task,consent,client=None):
    if not ready():raise PermissionError("Pilot unavailable")
    if task not in TASKS or consent!="yes":raise ValueError("Select a sample and consent")
    if task in _cache:return {**_cache[task],"cached":True}
    if _lock.locked():raise RuntimeError("Pilot busy")
    async with _lock:
        if task in _cache:return {**_cache[task],"cached":True}
        if task in _attempted:raise RuntimeError("Sample unavailable")
        if len(_attempted)>=MAX_ATTEMPTS:raise RuntimeError("Pilot capacity reached")
        _attempted.add(task)
        async def perform(c):
            return await free_generation.generate(c,TASKS[task]["task"],TASKS[task]["facts"])
        if client is not None:result=await asyncio.wait_for(perform(client),timeout=38)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(25,connect=5),follow_redirects=False,trust_env=False) as c:
                result=await asyncio.wait_for(perform(c),timeout=38)
        if result.get("result")!="passed_zero_cost_structured_output":
            raise ValueError("Unverified generation")
        result={"draft":result["draft"],"generated_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),"cached":False,"model":result.get("model"),"reported_cost_usd":result.get("reported_cost_usd","0.00")}
        _cache[task]=result
        print("VAYRAI_PUBLIC_AI task="+task+" result=validated_zero_cost",flush=True)
        return result


async def prewarm():
    # Optional one synthetic smoke sample per process; no customer data or retry.
    if os.getenv("PUBLIC_AI_PREWARM_ENABLED")!="true" or not ready():return
    try:
        await generate("assistant","yes")
        print("VAYRAI_PUBLIC_AI_SMOKE result=validated_zero_cost",flush=True)
    except (httpx.HTTPError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError,IndexError,AttributeError) as e:
        print("VAYRAI_PUBLIC_AI_SMOKE result="+free_generation.safe_error(e),flush=True)
