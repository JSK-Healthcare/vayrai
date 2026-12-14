"""Bounded OpenRouter generation for synthetic public business examples only.
No arbitrary prompts, customer records, external tools, or paid model selection.
"""
import json, os, re, hashlib
from decimal import Decimal, InvalidOperation
import httpx
from . import model_router

URL="https://openrouter.ai/api/v1"
class ProbeError(ValueError):
    pass

def headers():
    key=os.getenv("OPENROUTER_API_KEY","")
    if not key or key!=key.strip() or any(ord(x)<33 or ord(x)>126 for x in key):
        raise ProbeError("invalid_key")
    return {"Authorization":"Bearer "+key}

async def check_account(c,h):
    r=await c.get(URL+"/key",headers=h)
    r.raise_for_status()
    if r.json()["data"].get("is_free_tier") is not True:
        raise ProbeError("free_tier_not_confirmed")

async def check_cost(c,h,data):
    cost=(data.get("usage") or {}).get("cost")
    if cost is None:
        ident=data.get("id","")
        if not isinstance(ident,str) or not re.fullmatch(r"gen-[A-Za-z0-9_-]{1,180}",ident):
            raise ProbeError("cost_unreported")
        r=await c.get(URL+"/generation",headers=h,params={"id":ident})
        if r.status_code==404:raise ProbeError("cost_record_not_available")
        r.raise_for_status()
        cost=r.json()["data"].get("total_cost")
    if cost is None or isinstance(cost,bool):raise ProbeError("cost_unreported")
    try:
        value=Decimal(str(cost))
    except (InvalidOperation,ValueError):raise ProbeError("cost_invalid") from None
    if not value.is_finite() or value!=0:raise ProbeError("nonzero_or_invalid_cost")

def response_text(data):
    if data.get("error"):raise ProbeError("provider_response_error")
    choices=data.get("choices")
    if not isinstance(choices,list) or len(choices)!=1:raise ProbeError("missing_choice")
    choice=choices[0]
    if choice.get("finish_reason")=="length":raise ProbeError("truncated_output")
    if choice.get("finish_reason") not in (None,"stop"):raise ProbeError("nonstandard_finish")
    message=choice.get("message") or {}
    if message.get("tool_calls"):raise ProbeError("unexpected_tool_output")
    text=message.get("content")
    if not isinstance(text,str) or not text.strip():raise ProbeError("empty_content")
    return text.strip()

def schema():
    return {"type":"json_schema","json_schema":{"name":"vayrai_business_draft","strict":True,
        "schema":{"type":"object","properties":{k:{"type":"string"} for k in model_router.KEYS},
            "required":list(model_router.KEYS),"additionalProperties":False}}}

async def generate(c,task,answers,plain=False):
    # These are fixed enum values only, no free-form prompt.
    facts=model_router.facts_for(task,answers)
    h=headers()
    await check_account(c,h)
    system=("Return exactly VAYRAI_READY, with no other text." if plain else
            model_router.instructions(task)+" Keep each of the four values to one short sentence.")
    payload={"model":"openrouter/free","messages":[{"role":"system","content":system},{"role":"user","content":json.dumps(facts)}],
        "max_tokens":1024 if plain else 1600,"temperature":0.2,"stream":False,
        "provider":{"max_price":{"prompt":0,"completion":0,"request":0,"image":0},"allow_fallbacks":True,"require_parameters":True}}
    # All fallback routes remain inside the documented free-only router and zero-price cap.
    if not plain:payload["response_format"]=schema()
    r=await c.post(URL+"/chat/completions",headers=h,json=payload)
    r.raise_for_status()
    try:data=r.json()
    except ValueError:raise ProbeError("invalid_response_json") from None
    await check_cost(c,h,data)
    text=response_text(data)
    if plain:
        if text!="VAYRAI_READY":raise ProbeError("plain_text_mismatch")
        return {"result":"passed_zero_cost_text"}
    try:d=model_router.validate(text)
    except (ValueError,TypeError):raise ProbeError("structured_output_invalid") from None
    model=data.get("model")
    # Display only a short, safe provider-reported model identifier, not credentials or raw metadata.
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,160}",model):
        model=None
    ident=data.get("id")
    receipt=ident if isinstance(ident,str) and re.fullmatch(r"gen-[A-Za-z0-9_-]{1,180}",ident) else None
    return {"result":"passed_zero_cost_structured_output","draft":d,"model":model,"reported_cost_usd":"0.00","provider_generation_id":receipt,"output_sha256":hashlib.sha256(json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()}

def safe_error(e):
    if isinstance(e,ProbeError):return str(e)
    if isinstance(e,httpx.HTTPStatusError):return "http_"+str(e.response.status_code)
    if isinstance(e,httpx.TimeoutException):return "provider_timeout"
    if isinstance(e,httpx.HTTPError):return "transport_error"
    return "invalid_provider_metadata"
