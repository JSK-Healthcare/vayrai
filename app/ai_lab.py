"""Small operator-only live lab for approved, nonconfidential example tasks.
The per-process cap is deliberately low; this is not a durable commercial service.
"""
import os, secrets, asyncio, time
from collections import deque
import httpx
from . import free_generation, model_router

TASKS={"marketing":{"channel":"website","topic":"free assessment"},"strategy":{"objective":"growth","industry":"services"},"research":{"objective":"growth","industry":"services"},"creative":{"objective":"campaign","industry":"services","channel":"linkedin"}}
_attempts=deque()
_lock=asyncio.Lock()
def ready():
    return all(os.getenv(k)==v for k,v in {"AI_LAB_ENABLED":"true","AI_LAB_OPENROUTER_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false"}.items()) and len(os.getenv("AI_LAB_OPERATOR_KEY",""))>=32 and bool(os.getenv("OPENROUTER_API_KEY"))
def authorized(key):
    return ready() and isinstance(key,str) and len(key)<=256 and secrets.compare_digest(key,os.environ["AI_LAB_OPERATOR_KEY"])
async def run(task,key,consent):
    if not authorized(key):raise PermissionError("Lab unavailable or unauthorized")
    if consent!="yes" or task not in TASKS:raise ValueError("Select a supported sample task and consent")
    async with _lock:
        now=time.monotonic()
        while _attempts and _attempts[0]<now-3600:_attempts.popleft()
        if len(_attempts)>=3:raise RuntimeError("Hourly pilot limit reached")
        _attempts.append(now)
        async with httpx.AsyncClient(timeout=httpx.Timeout(30,connect=5),follow_redirects=False,trust_env=False) as c:
            return await free_generation.generate(c,task,TASKS[task])
