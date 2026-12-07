"""Bounded model-assisted assessment: opt-in, no external tools, hard usage limits."""
import os, hashlib, hmac, re
from datetime import datetime, timezone
from . import nexus_intelligence, assessment_groq, model_router

FIELDS={
 "industry": {"retail":"Retail and e-commerce","services":"Professional and local services","health":"Healthcare and wellness","hospitality":"Hospitality and food","other":"Other"},
 "goal":{"customers":"Attract customers","sales":"Convert enquiries","content":"Create consistent content","operations":"Save time","profit":"Improve profitability"},
 "visibility":{"low":"Limited online visibility","some":"Some online activity","strong":"Consistent digital presence"},
 "followup":{"manual":"Manual or inconsistent","partial":"Partly organized","organized":"Consistent system"},
 "content":{"rare":"Infrequent","sometimes":"Occasional","regular":"Regular content"},
 "operations":{"manual":"Many repetitive tasks","some":"Some automation","strong":"Well-organized workflows"},
}
SCHEMA="""CREATE TABLE IF NOT EXISTS assessment_claims (
 business_hash TEXT PRIMARY KEY, day TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS assessment_claim_day ON assessment_claims(day);"""
def init(c):c.executescript(SCHEMA)
def provider():
    return os.getenv("ASSESSMENT_PROVIDER","openai")
def ready():
    selected=provider()
    provider_ready=(selected=="openai" and nexus_intelligence.model_ready()) or (selected=="groq" and assessment_groq.ready()) or (selected=="router" and model_router.available())
    return (os.getenv("ASSESSMENT_AI_ENABLED")=="true" and
        len(os.getenv("ASSESSMENT_ID_KEY",""))>=32 and provider_ready)
def normalize_domain(domain):
    domain=domain.strip().lower().rstrip(".")
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",domain) or len(domain)>253:
        raise ValueError("Enter your business website hostname, e.g. example.com")
    return domain.removeprefix("www.")
def clean_answers(answers):
    if not isinstance(answers,dict) or set(answers)!=set(FIELDS):raise ValueError("Complete every question")
    if any(not isinstance(v,str) or v not in FIELDS[k] for k,v in answers.items()):raise ValueError("Invalid response")
    return {k:FIELDS[k][v] for k,v in answers.items()}
def reserve(c,domain):
    if not ready():raise ValueError("AI assessment is not configured")
    key=hmac.new(os.environ["ASSESSMENT_ID_KEY"].encode(),normalize_domain(domain).encode(),hashlib.sha256).hexdigest()
    day=datetime.now(timezone.utc).strftime("%Y%m%d")
    # A failed provider attempt consumes the allowance, to cap cost. No email or raw domain retained.
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("SELECT 1 FROM assessment_claims WHERE business_hash=?",(key,)).fetchone():raise ValueError("An AI assessment has already been requested for this website")
        if c.execute("SELECT COUNT(*) FROM assessment_claims WHERE day=?",(day,)).fetchone()[0]>=5:raise ValueError("Today's complimentary AI assessment capacity is reached")
        c.execute("INSERT INTO assessment_claims VALUES(?,?)",(key,day))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
async def analyze(answers,db=None):
    facts=clean_answers(answers)
    if not ready():raise ValueError("AI assessment is not configured")
    if provider()=="router":
        if db is None:raise ValueError("Router storage unavailable")
        return (await model_router.run(db,"assessment",answers,consent=True))["result"]
    if provider()=="groq":return await assessment_groq.draft(facts)
    return await nexus_intelligence.draft("Prepare a concise, friendly business assessment with three concrete next steps, a realistic 30-day plan, uncertainty and suitable VAYRAI workspaces. Do not claim to have inspected the business or its website.","strategy",facts)
