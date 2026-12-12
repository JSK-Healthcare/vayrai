"""Read-only owner access using expiring, purpose-bound signed links.
Never expose the operations secret or persist a browser session token.
"""
import hashlib
import hmac
import os
import re
import secrets
import time

def enabled():
    return (os.getenv("COMMERCIAL_OWNER_CONSOLE_ENABLED")=="true"
            and len(os.getenv("AUTONOMY_OPS_SECRET",""))>=32
            and bool(os.getenv("OWNER_DELIVERY_PROBE_TO","").strip()))

def owner_email():
    return os.getenv("OWNER_DELIVERY_PROBE_TO","").strip().lower()

def signature(payload):
    return hmac.new(os.environ["AUTONOMY_OPS_SECRET"].encode(),
        ("vayrai:owner-console:readonly:v1:"+payload).encode(),hashlib.sha256).hexdigest()

def issue():
    if not enabled():raise ValueError("Owner console not configured")
    payload=str(int(time.time())+1200)+"."+secrets.token_urlsafe(24)
    return payload+"."+signature(payload)

def valid(token):
    if not enabled() or not isinstance(token,str) or len(token)>150:return False
    if not re.fullmatch(r"[0-9]{10}\.[A-Za-z0-9_-]{32}\.[a-f0-9]{64}",token):return False
    expiry,nonce,mac=token.split(".")
    now=int(time.time())
    if not now<int(expiry)<=now+1200:return False
    return hmac.compare_digest(mac,signature(expiry+"."+nonce))
