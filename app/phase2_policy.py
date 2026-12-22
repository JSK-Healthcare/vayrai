"""Phase 2 offline policy primitives. No network calls or production activation."""
from dataclasses import dataclass
import hashlib
import json
import sqlite3

@dataclass(frozen=True)
class FreePolicy:
    requests: int
    tokens: int
    verified: bool = False

def reserve(conn, provider, day, policy, tokens):
    """Reserve worst-case usage before dispatch; failed calls are not refunded."""
    if not policy.verified or tokens <= 0 or policy.requests <= 0 or policy.tokens <= 0:
        return False
    with conn:
        conn.execute("CREATE TABLE IF NOT EXISTS phase2_quota (provider TEXT, day TEXT, requests INTEGER NOT NULL, tokens INTEGER NOT NULL, PRIMARY KEY(provider,day))")
        row = conn.execute("""INSERT INTO phase2_quota VALUES(?,?,1,?)
        ON CONFLICT(provider,day) DO UPDATE SET requests=requests+1,tokens=tokens+excluded.tokens
        WHERE requests < ? AND tokens+excluded.tokens <= ?
        RETURNING requests""", (provider,day,tokens,policy.requests,policy.tokens)).fetchone() if tokens <= policy.tokens else None
        return row is not None

def rank(candidates):
    """Only verified, available, zero-price candidates; prefer measured quality."""
    return sorted((c for c in candidates if c.get("verified") is True and c.get("available") is True and c.get("zero_price") is True and c.get("remaining",0)>0),
                  key=lambda c:(-c.get("quality",0),c.get("latency_ms",float("inf")),c["provider"]))

def public_cache_key(task, facts, policy_version):
    """Caller must first validate facts against the existing public task allowlist."""
    return hashlib.sha256(json.dumps([policy_version,task,facts],sort_keys=True,separators=(",",":")).encode()).hexdigest()

def creative_review(asset):
    """Structural checks only; no claim of visual or factual verification."""
    checks={k:asset.get(k) is True for k in ("brand_reviewed","claims_verified","rights_verified","accessibility_reviewed","format_verified")}
    return {"checks":checks,"score":sum(checks.values())*20,"ready_for_human_review":all(checks.values()),"publish_authorized":False}

def report(rows):
    """Aggregate reserved usage, not a provider invoice."""
    return {"providers":[{"provider":p,"requests_reserved":r,"tokens_reserved":t} for p,r,t in rows],"billing_verified":False,"external_actions":0}
