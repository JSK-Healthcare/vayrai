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
    "strategy":{"title":"Business growth plan","facts":{"objective":"growth","industry":"services"}},
    "creative":{"title":"Marketing campaign brief","facts":{"objective":"campaign","industry":"retail","channel":"website"}},
}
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
        _attempted.add(task)
        async def perform(c):
            return await free_generation.generate(c,task,TASKS[task]["facts"])
        if client is not None:result=await asyncio.wait_for(perform(client),timeout=38)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(25,connect=5),follow_redirects=False,trust_env=False) as c:
                result=await asyncio.wait_for(perform(c),timeout=38)
        if result.get("result")!="passed_zero_cost_structured_output":
            raise ValueError("Unverified generation")
        result={"draft":result["draft"],"generated_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),"cached":False}
        _cache[task]=result
        print("VAYRAI_PUBLIC_AI task="+task+" result=validated_zero_cost",flush=True)
        return result
