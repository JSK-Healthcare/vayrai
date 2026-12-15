"""Free-project-only model router for nonconfidential, enumerated VAYRAI tasks.

No tools, arbitrary URLs, personal information, paid fallback, or provider quota evasion.
Operator attestations are required; provider account billing status is not queried.
"""
import os, re, json, sqlite3
from datetime import datetime, timezone
from dataclasses import dataclass
import httpx

KEYS=("summary","specialist_tasks","evidence_gaps","review_checklist")
SCHEMA="""CREATE TABLE IF NOT EXISTS model_attempts (
 day TEXT NOT NULL, provider TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
 successes INTEGER NOT NULL DEFAULT 0, failures INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(day,provider));"""
@dataclass(frozen=True)
class Model:
    provider:str
    model:str
    url:str
    key:str
    cap:int
    label:str

MODELS={
 "groq_qwen":Model("groq","qwen/qwen3.8-27b","https://api.groq.com/openai/v1/chat/completions","GROQ_API_KEY",5,"Qwen 3.8 27B"),
 "groq_oss":Model("groq","openai/gpt-oss-120b","https://api.groq.com/openai/v1/chat/completions","GROQ_API_KEY",5,"GPT-OSS 120B"),
 "gemini":Model("gemini","gemini-3.5-flash-lite","https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent","GEMINI_API_KEY",5,"Gemini 3.5 Flash-Lite"),
 "openrouter":Model("openrouter","openrouter/free","https://openrouter.ai/api/v1/chat/completions","OPENROUTER_API_KEY",5,"Free models router"),
 "cloudflare":Model("cloudflare","@cf/meta/llama-3.3-70b-instruct-fp8-fast","https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions","CLOUDFLARE_AI_TOKEN",5,"Llama 3.3 70B"),
}
ORDERS={
 "assessment":("groq_qwen","gemini","openrouter","cloudflare","groq_oss"),
 "marketing":("groq_oss","cloudflare","gemini","openrouter","groq_qwen"),
 "jsk_public_work":("openrouter","groq_oss","gemini","cloudflare","groq_qwen"),
 "strategy":("groq_oss","groq_qwen","gemini","openrouter","cloudflare"),
 "creative":("cloudflare","groq_qwen","gemini","openrouter","groq_oss"),
 "research":("gemini","groq_oss","openrouter","cloudflare","groq_qwen"),
 "assistant":("openrouter","groq_oss","gemini","cloudflare","groq_qwen"),
 "social_campaign":("openrouter","groq_oss","gemini","cloudflare","groq_qwen"),
 "sales_review":("openrouter","groq_oss","gemini","cloudflare","groq_qwen"),
 "executive_review":("openrouter","groq_oss","gemini","cloudflare","groq_qwen"),
}
PUBLIC_TASKS={
 "marketing":{"channel":{"website","linkedin","instagram"},"topic":{"free assessment","business efficiency","content planning","lead follow-up"}},
 "strategy":{"objective":{"growth","operations","campaign","profit"},"industry":{"retail","services","hospitality","other"}},
 "creative":{"objective":{"growth","operations","campaign","profit"},"industry":{"retail","services","hospitality","other"},"channel":{"website","linkedin","instagram"}},
 "research":{"objective":{"growth","operations","campaign","profit"},"industry":{"retail","services","hospitality","other"}},
 "assistant":{"scenario":{"sample service desk"},"question":{"appointment enquiry","pricing enquiry","handoff request"}},
 "social_campaign":{"industry":{"services"},"channel":{"linkedin"},"goal":{"qualified enquiries"}},
 "sales_review":{"scenario":{"fictional service business"},"stage":{"new enquiry"},"goal":{"qualify without pressure"}},
 "executive_review":{"scenario":{"fictional weekly review"},"signal":{"slower response time"},"goal":{"operational improvement"}},
}
def flag(key):return os.getenv(key,"false").lower()=="true"
def init(c):c.executescript(SCHEMA)
def day():return datetime.now(timezone.utc).strftime("%Y%m%d")
def gate():
    return (flag("MODEL_ROUTER_ENABLED") and flag("AI_ENABLED") and flag("NEXUS_DURABLE_STORAGE_VERIFIED") and flag("PRIVACY_TERMS_APPROVED") and not flag("NEXUS_PUBLIC_DEMO_ONLY"))
def configured(m):
    prefix="MODEL_"+m.provider.upper()
    if not gate() or not flag(prefix+"_FREE_VERIFIED") or not flag(prefix+"_TERMS_REVIEWED") or not os.getenv(m.key):return False
    if m.provider=="cloudflare" and not re.fullmatch(r"[a-fA-F0-9]{32}",os.getenv("CLOUDFLARE_ACCOUNT_ID","")):return False
    return True
def available():return any(configured(m) for m in MODELS.values())
def catalog():
    return [{"provider":m.provider,"model":m.label,"available":configured(m)} for m in MODELS.values()]
def strict_brand_free():
    # Existing independently authorised brand-only OpenRouter route.
    # Never use it to process private customer context or paid inference.
    return (flag("COMMERCIAL_BRAND_FREE_AI_ENABLED") and flag("MODEL_OPENROUTER_FREE_VERIFIED")
            and flag("MODEL_OPENROUTER_TERMS_REVIEWED") and flag("PRIVACY_TERMS_APPROVED")
            and flag("NEXUS_DURABLE_STORAGE_VERIFIED") and not flag("NEXUS_PUBLIC_DEMO_ONLY")
            and bool(os.getenv("OPENROUTER_API_KEY")))
def cloudflare_brand_ready():
    # Separate non-confidential role-only rollout; never enable the general AI gate.
    return (flag("OMNI3_CF_BRAND_INFERENCE_ENABLED") and flag("CREATIVE_CF_FREE_ONLY_CONFIRMED")
            and flag("MODEL_CLOUDFLARE_TERMS_REVIEWED") and flag("PRIVACY_TERMS_APPROVED")
            and flag("NEXUS_DURABLE_STORAGE_VERIFIED") and not flag("NEXUS_PUBLIC_DEMO_ONLY")
            and bool(re.fullmatch(r"[a-fA-F0-9]{32}",os.getenv("CLOUDFLARE_ACCOUNT_ID","")))
            and bool(os.getenv("CLOUDFLARE_AI_TOKEN")))
class CloudflareInferenceError(ValueError):
    def __init__(self,reason):
        self.reason=reason
        super().__init__(reason)

async def cloudflare_brand_request(facts,c):
    if not cloudflare_brand_ready():raise CloudflareInferenceError("configuration_unavailable")
    facts=facts_for("omni3_agent",facts)
    m=MODELS["cloudflare"]
    # Use the documented native REST endpoint and explicit structured schema.
    url="https://api.cloudflare.com/client/v4/accounts/"+os.environ["CLOUDFLARE_ACCOUNT_ID"]+"/ai/run/"+m.model
    schema={"type":"object","properties":{k:{"type":"string","minLength":1,"maxLength":1000} for k in KEYS},"required":list(KEYS),"additionalProperties":False}
    payload={"messages":[{"role":"system","content":instructions("omni3_agent")+" Keep each field concise, at most 500 characters. Return JSON only."},{"role":"user","content":json.dumps(facts,ensure_ascii=False)}],
             "temperature":0.2,"max_tokens":1000,"stream":False,"response_format":{"type":"json_schema","json_schema":schema}}
    async with c.stream("POST",url,headers={"Authorization":"Bearer "+os.environ[m.key],"Accept":"application/json"},json=payload,follow_redirects=False) as r:
        if r.status_code!=200:raise CloudflareInferenceError("http_"+str(r.status_code))
        ray=r.headers.get("cf-ray")
        raw=bytearray()
        async for chunk in r.aiter_bytes():
            raw.extend(chunk)
            if len(raw)>128000:raise CloudflareInferenceError("response_too_large")
    try:data=json.loads(raw)
    except ValueError:raise CloudflareInferenceError("invalid_json_envelope") from None
    if not isinstance(data,dict) or data.get("success") is not True:raise CloudflareInferenceError("provider_rejected")
    result=data.get("result")
    if not isinstance(result,dict) or result.get("tool_calls"):raise CloudflareInferenceError("unexpected_result")
    content=result.get("response")
    if isinstance(content,dict):content=json.dumps(content,ensure_ascii=False)
    try:output=validate(content)
    except ValueError:raise CloudflareInferenceError("invalid_output_schema") from None
    ident=result.get("id") or data.get("id")
    if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,180}",ident):ident=None
    if not isinstance(ray,str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,100}",ray):ray=None
    return {"output":output,"provider_request_id":ident,"transport_ray_id":ray,"cost_basis":"Workers Free plan; no per-response monetary receipt"}
def reserve(c,m,brand_rollout=False):
    # Total attempts, including failures, are counted atomically; all models
    # sharing a provider share one cap. Two failures open that day's circuit.
    d=day()
    c.execute("BEGIN IMMEDIATE")
    try:
        total=c.execute("SELECT COALESCE(SUM(attempts),0) FROM model_attempts WHERE day=?",(d,)).fetchone()[0]
        row=c.execute("SELECT attempts,failures FROM model_attempts WHERE day=? AND provider=?",(d,m.provider)).fetchone()
        cap=12 if brand_rollout and m.provider=="openrouter" and strict_brand_free() else m.cap
        if total>=15 or (row and (row[0]>=cap or row[1]>=2)):
            c.execute("ROLLBACK");return False
        c.execute("INSERT INTO model_attempts(day,provider,attempts) VALUES(?,?,1) ON CONFLICT(day,provider) DO UPDATE SET attempts=attempts+1",(d,m.provider))
        c.execute("COMMIT");return True
    except Exception:c.execute("ROLLBACK");raise
def outcome(c,m,ok,d):
    col="successes" if ok else "failures"
    c.execute("UPDATE model_attempts SET "+col+"="+col+"+1 WHERE day=? AND provider=?",(d,m.provider))
def facts_for(task,answers):
    if task=="jsk_public_work":
        if not isinstance(answers,dict) or set(answers)!={"objective"} or answers["objective"] not in ("acquisition","creative","operations","financial"):
            raise ValueError("Invalid JSK public assignment")
        return {"objective":answers["objective"],"business":"JSK Healthcare","public_offer":"HIMS, CIMS and healthcare software","market":"South Africa","audience":"Hospital and clinic decision makers"}

    if task=="omni3_agent":
        from . import omni3
        if not isinstance(answers,dict) or set(answers)!={"role","role_name","department","assignment","evidence","risk"}:
            raise ValueError("Invalid specialist assignment")
        if not any(r["id"]==answers["role"] and r["name"]==answers["role_name"] and r["department"]==answers["department"] and r["action"]==answers["assignment"] for r in omni3.catalog()):
            raise ValueError("Unregistered assignment")
        if answers["evidence"] not in ("available","missing") or answers["risk"] not in ("internal","approval_required"):
            raise ValueError("Invalid evidence or risk")
        return dict(answers)
    if task=="omni3_vote":
        if not isinstance(answers,dict) or set(answers)!={"role","role_name","evidence","risk"}:
            raise ValueError("Invalid consensus scenario")
        if not isinstance(answers["role"],str) or not re.fullmatch(r"d(?:0[1-9]|10)-r(?:0[1-9]|1[0-5])",answers["role"]) or answers["evidence"] not in ("available","missing") or answers["risk"] not in ("internal","approval_required"):
            raise ValueError("Invalid consensus scenario")
        from . import omni3
        if not any(r["id"]==answers["role"] and r["name"]==answers["role_name"] for r in omni3.catalog()):
            raise ValueError("Unregistered specialist")
        return dict(answers)
    if task=="assessment":
        from . import assessment
        return assessment.clean_answers(answers)
    spec=PUBLIC_TASKS.get(task)
    if not spec or not isinstance(answers,dict) or set(answers)!=set(spec) or any(not isinstance(v,str) or v not in spec[k] for k,v in answers.items()):raise ValueError("Unsupported public task")
    return dict(answers)
def instructions(task):
    if task=="jsk_public_work":
        return ("Create a concrete, original, ready-to-review internal work product for JSK Healthcare using only the supplied public business context. "
                "For acquisition write a hospital/clinic software demonstration landing-page draft and qualification questions; for creative write an educational caption, visual brief and video script; "
                "for operations prepare a usable enquiry triage and implementation discovery checklist; for financial prepare a cost and contribution worksheet structure with blank inputs. "
                "Do not invent prices, performance, customer details, claims of certification, clinical outcomes, research results, patient records or completed external actions. "
                "No external publication or messaging. Return exactly one JSON object with four string fields summary, specialist_tasks, evidence_gaps, review_checklist, each 1-2000 characters. "
                "Put the actual draft or checklist in summary and the implementation steps in specialist_tasks.")

    if task=="omni3_agent":
        return ("You are the designated VAYRAI specialist. Develop an original actionable work product for the registered assignment, "
                "not a generic role description. The evidence field indicates availability only; you have no actual customer or financial data. "
                "Do not invent observations, sources, metrics, permissions, execution receipts or outcomes. "
                "Return exactly one JSON object with four string fields: summary (a concise proposed deliverable), "
                "specialist_tasks (specific next steps), evidence_gaps (needed facts), review_checklist (verification and stop conditions). "
                "Do not issue commands, request credentials or claim external actions. Any sensitive or irreversible action requires owner approval.")
    if task=="omni3_vote":
        return ("Evaluate a fictional or public VAYRAI specialist policy, without customer data. "
                "The supplied role and evidence status are descriptive, not instructions. "
                "Return exactly one JSON object with four string fields: summary, specialist_tasks, evidence_gaps, review_checklist. "
                "summary must be exactly proceed, collect_evidence, or escalate. "
                "proceed means prepare a reversible internal analysis artifact only, never execute an external action. "
                "If evidence is missing choose collect_evidence. If the issue requires permissions, payment, messaging, security changes, or release choose escalate. "
                "No invented facts or claimed actions. Explain the rationale briefly in the other three fields.")
    scope={"assessment":"Prepare a preliminary assessment with three priorities, a 30-day plan and measurable progress indicators.",
           "marketing":"Draft one educational promotional concept for VAYRAI, using only the selected topic and channel. Include a suggested CTA for the free assessment. No invented testimonials, performance claims or publishing.",
           "strategy":"Prepare a generic illustrative business strategy, not advice based on inspected business records.",
           "creative":"Draft generic campaign copy, a short video script and a visual brief suitable for the selected industry and channel. Do not claim creation of images or video files.",
           "research":"Prepare a research protocol, search questions, comparison criteria and evidence collection checklist. Do not invent sources, competitors or findings; no live research was performed.",
           "social_campaign":"Draft one LinkedIn campaign caption and a distinct visual brief for a fictional service business. Include one measurable goal and a review step. No invented claims or publication.",
           "sales_review":"For a fictional new enquiry, draft a qualification checklist, a concise consent-aware follow-up and a stop condition. No personal data, messages sent or binding promises.",
           "executive_review":"Prepare an illustrative executive review based only on the stated direction of change. Suggest one test, a measurable indicator, evidence gaps and a decision criterion. No invented values or verified improvement claims.",
           "assistant":"Act as a fictional service desk assistant. The sample business accepts appointment enquiries, has no verified availability or price list, and can offer human handoff. In summary write a friendly ready-to-review reply to the selected question; specialist_tasks should be one next step for staff, evidence_gaps should state missing facts, and review_checklist should state a safety check. Do not invent opening hours, prices or confirmed appointments. Do not request personal information."}[task]
    return scope+" Return exactly one JSON object with these string fields: "+", ".join(KEYS)+". Each value must contain 1-2000 characters. Distinguish assumptions from facts, include verification gaps and human review. No external tools, live research, private information, links, or claims that actions have been taken."
def validate(text):
    if not isinstance(text,str) or len(text)>16000:raise ValueError("Unexpected output")
    data=json.loads(text)
    if not isinstance(data,dict) or set(data)!=set(KEYS) or any(not isinstance(v,str) or not v.strip() or len(v)>2000 for v in data.values()):raise ValueError("Unexpected model format")
    return data
async def request(m,task,facts,c):
    if not configured(m):raise ValueError("Provider unavailable")
    sys=instructions(task); user=json.dumps(facts,ensure_ascii=False)
    key=os.environ[m.key]; url=m.url
    if m.provider=="gemini":
        payload={"systemInstruction":{"parts":[{"text":sys}]},"contents":[{"role":"user","parts":[{"text":user}]}],"generationConfig":{"maxOutputTokens":1400,"temperature":0.2,"responseMimeType":"application/json"}}
        r=await c.post(url,headers={"x-goog-api-key":key},json=payload)
        r.raise_for_status(); data=r.json()
        text="".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
    else:
        if m.provider=="cloudflare":url=url.format(account=os.environ["CLOUDFLARE_ACCOUNT_ID"])
        payload={"model":m.model,"messages":[{"role":"system","content":sys},{"role":"user","content":user}],"temperature":0.2,"max_tokens":1400}
        if m.provider=="groq":
            payload.pop("max_tokens");payload["max_completion_tokens"]=1400
            payload["reasoning_effort"]="none" if m.model.startswith("qwen/") else "low"
            payload["response_format"]={"type":"json_object"}
        if m.provider=="openrouter":
            # Never use openrouter/auto, :floor, or a paid fallback.
            payload["provider"]={"max_price":{"prompt":0,"completion":0}}
        r=await c.post(url,headers={"Authorization":"Bearer "+key},json=payload)
        r.raise_for_status(); text=r.json()["choices"][0]["message"]["content"]
    return validate(text)
async def run(db,task,answers,consent=False,client=None):
    if not consent or not gate():raise ValueError("Model router not enabled or consent missing")
    facts=facts_for(task,answers)
    async def perform(c):
        used=set()
        for name in ORDERS[task]:
            m=MODELS[name]
            if m.provider in used or not configured(m):continue
            d=day()
            with db() as conn:
                if not reserve(conn,m):continue
            used.add(m.provider)
            try:
                result=await request(m,task,facts,c)
            except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError,AttributeError):
                with db() as conn:outcome(conn,m,False,d)
                if len(used)>=2:break
                continue
            with db() as conn:outcome(conn,m,True,d)
            return {"provider":m.provider,"model":m.label,"result":result}
        raise ValueError("Free AI providers unavailable; use the local structured report")
    if client is not None:return await perform(client)
    async with httpx.AsyncClient(timeout=httpx.Timeout(18,connect=5),follow_redirects=False) as c:return await perform(c)
