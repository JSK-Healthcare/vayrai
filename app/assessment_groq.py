"""Optional Groq free-project adapter, restricted to generic questionnaire choices."""
import json
import os
import httpx

URL="https://api.groq.com/openai/v1/chat/completions"
MODEL="qwen/qwen3.8-27b"
KEYS=("summary","specialist_tasks","evidence_gaps","review_checklist")

def ready():
    # The operator must verify that the actual project remains on the free tier.
    # This flag is an attestation, not a provider billing API check.
    return all(os.getenv(k)=="true" for k in ("ASSESSMENT_GROQ_FREE_PROJECT_VERIFIED","ASSESSMENT_PROVIDER_TERMS_REVIEWED","AI_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","PRIVACY_TERMS_APPROVED")) and os.getenv("NEXUS_PUBLIC_DEMO_ONLY","false").lower()!="true" and bool(os.getenv("GROQ_API_KEY"))

async def draft(facts,client=None):
    if not ready():raise ValueError("Groq assessment provider is not enabled")
    # Only server-enumerated answer labels are supplied by assessment.analyze.
    instruction=("Write a friendly, actionable preliminary business assessment. Return a JSON object with exactly these four string keys: "+", ".join(KEYS)+". Each value must be 1-2000 characters. Give three specific priorities, a realistic 30-day action plan, metrics and evidence gaps. Use only the questionnaire answers. No invented revenue, website inspection, promises, personal data, external tools or actions. Distinguish self-reported facts from assumptions.")
    payload={"model":MODEL,"max_completion_tokens":1400,"temperature":0.2,"reasoning_effort":"none","response_format":{"type":"json_object"},"messages":[{"role":"system","content":instruction},{"role":"user","content":json.dumps(facts,ensure_ascii=False)}]}
    async def perform(c):
        r=await c.post(URL,headers={"Authorization":"Bearer "+os.environ["GROQ_API_KEY"]},json=payload)
        r.raise_for_status()
        d=json.loads(r.json()["choices"][0]["message"]["content"])
        if not isinstance(d,dict) or set(d)!=set(KEYS) or any(not isinstance(v,str) or not v.strip() or len(v)>2000 for v in d.values()):raise ValueError("Invalid provider format")
        return d
    try:
        if client is not None:return await perform(client)
        async with httpx.AsyncClient(timeout=25,follow_redirects=False) as c:return await perform(c)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError):
        # No retry, no paid fallback. The browser-local report remains available.
        raise ValueError("AI provider unavailable; use the local assessment") from None
