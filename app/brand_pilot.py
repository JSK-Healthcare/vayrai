"""Dedicated, authenticated VAYRAI-only workforce pilot.
No customer access, provider calls, outbound publishing, payments, or spend.
Uses the existing worker's authenticated infrastructure probe and PostgreSQL
transaction locking. One local, review-required brand mission per UTC week.
"""
import json
import os
import uuid
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from . import workforce, autonomy, production_probe

def enabled():
    return (os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_pilot"
        and os.getenv("APP_ENV")=="production"
        and production_probe.enabled()
        and os.getenv("BRAND_WORKFORCE_PILOT_ENABLED")=="true"
        and os.getenv("NEXUS_DURABLE_STORAGE_VERIFIED")=="true"
        and all(os.getenv(k,"false")=="false" for k in (
            "WORKFORCE_ENABLED","WORKFORCE_BRAND_ENABLED","WORKFORCE_BRAND_AUTOSCHEDULE",
            "PAYPAL_LIVE_BUTTON_ENABLED","SOCIAL_PUBLISH_ENABLED","CONTENT_AUTOPUBLISH_ENABLED",
            "AUDIT_EMAIL_ENABLED","NURTURE_EMAIL_ENABLED","CLIENT_LEAD_DELIVERY_ENABLED")))

def tick(c):
    if not enabled():
        return {"enabled":False,"processed":False,"external_actions":0}
    try:
        cipher=Fernet(os.environ["NEXUS_MEMORY_KEY"].encode("ascii"))
    except (KeyError,ValueError,TypeError,UnicodeError):
        raise ValueError("Brand pilot encryption key missing") from None
    now=datetime.now(timezone.utc)
    y,w,_=now.isocalendar()
    week=f"{y}-W{w:02d}"
    ts=now.isoformat()
    c.execute("BEGIN IMMEDIATE")
    try:
        if not enabled() or autonomy.emergency_stopped(c):
            c.execute("ROLLBACK")
            return {"enabled":False,"processed":False,"external_actions":0}
        c.execute("INSERT INTO workforce_heartbeat VALUES(?,?) ON CONFLICT(name) DO UPDATE SET observed_at=excluded.observed_at",("brand-pilot",ts))
        prior=c.execute("SELECT mission_id FROM workforce_brand_runs WHERE week=?",(week,)).fetchone()
        if prior:
            ident=prior[0]
            row=c.execute("SELECT * FROM workforce_missions WHERE id=? AND scope='brand'",(ident,)).fetchone()
            if not row:
                raise ValueError("Missing brand mission")
            data=json.loads(cipher.decrypt(row["ciphertext"]))
            p=data["mission"]
            version=row["version"]
            if (data.get("scope")!="brand" or data.get("id")!=ident or data.get("version")!=version
                or p.get("brand_pilot") is not True or p.get("brand") is not True
                or p.get("use_models") is not False or p.get("external_actions")!=0 or p.get("state")!=row["state"]):
                raise ValueError("Brand mission binding failed")
        else:
            ident=uuid.uuid4().hex
            version=0
            p=workforce.mission("services","growth","website",brand=True,use_models=False)
            p["brand_pilot"]=True
            workforce.event(p,"queued")
        task=workforce.next_task(p)
        if task:
            workforce.advance(p)
            v=version+1
            blob=cipher.encrypt(json.dumps({"scope":"brand","id":ident,"version":v,"mission":p},ensure_ascii=False).encode())
            if version==0:
                c.execute("INSERT INTO workforce_missions VALUES(?,?,?,?,?,?,?,?,?)",(ident,"brand",v,p["state"],blob,ts,ts,None,None))
                c.execute("INSERT INTO workforce_brand_runs VALUES(?,?)",(week,ident))
            else:
                if c.execute("UPDATE workforce_missions SET version=?,state=?,ciphertext=?,updated_at=? WHERE id=? AND scope='brand' AND version=?",(v,p["state"],blob,ts,ident,version)).rowcount!=1:
                    raise ValueError("Brand mission changed")
        c.execute("COMMIT")
        return {"enabled":True,"processed":bool(task),"state":p["state"],
            "completed_tasks":sum(t["state"]=="complete" for t in p["tasks"]),
            "external_actions":0}
    except Exception:
        c.execute("ROLLBACK")
        raise
