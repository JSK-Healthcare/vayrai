"""Owner-only brand publishing queue. No customer account credentials are accepted."""
import hashlib
import os
import re
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

def now():
    return datetime.now(timezone.utc)

def enabled():
    return os.getenv("SOCIAL_PUBLISH_ENABLED","false").lower()=="true"

def target(platform):
    if platform=="facebook":
        value=os.getenv("VAYRAI_FACEBOOK_PAGE_ID","")
        return value if re.fullmatch(r"[0-9]{5,30}",value) else ""
    if platform=="linkedin":
        value=os.getenv("VAYRAI_LINKEDIN_ORG","")
        return value if re.fullmatch(r"urn:li:organization:[0-9]+",value) else ""
    if platform=="bluesky":
        value=os.getenv("VAYRAI_BLUESKY_DID","")
        return value if re.fullmatch(r"did:plc:[a-z2-7]{24}",value) else ""
    return ""

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS brand_publish_jobs (
    id TEXT PRIMARY KEY, platform TEXT NOT NULL, target TEXT NOT NULL,
    caption TEXT NOT NULL, due TEXT NOT NULL, state TEXT NOT NULL,
    created TEXT NOT NULL, updated TEXT NOT NULL, lease TEXT, receipt TEXT,
    UNIQUE(platform,target,caption,due))""")

class Draft(BaseModel):
    platform: str
    caption: str = Field(min_length=1,max_length=3000)
    scheduled_for: datetime
    approve_exact_public_post: bool = False

class Result(BaseModel):
    lease: str = Field(min_length=32,max_length=128)
    state: str
    receipt: str = Field(default="",max_length=300)

class DirectorPost(BaseModel):
    source_draft_id: str = Field(min_length=12,max_length=100)
    platform: str
    caption: str = Field(min_length=1,max_length=3000)
    scheduled_for: datetime
    approve_exact_public_post: bool = False

def worker_auth(request):
    key=os.getenv("PUBLISH_WORKER_SECRET","")
    if len(key)<32 or not secrets.compare_digest(key,request.headers.get("x-vayrai-publish-worker","")):
        raise HTTPException(403,"Worker authorization required")

def install(app, db, require_operator, autonomy):
    def gate(c):
        if not enabled() or os.getenv("NEXUS_DURABLE_STORAGE_VERIFIED")!="true" or not autonomy.enabled() or autonomy.emergency_stopped(c):
            raise HTTPException(409,"Publishing disabled or emergency stop active")

    @app.post("/internal/brand-publishing/queue",status_code=201)
    def queue(data: Draft,request: Request):
        require_operator(request)
        dest=target(data.platform)
        if not dest or not data.approve_exact_public_post:
            raise HTTPException(422,"Verified destination and explicit approval required")
        caption=data.caption.strip()
        if not caption or len(caption)>(300 if data.platform=="bluesky" else 3000):
            raise HTTPException(422,"Caption length invalid")
        if not data.scheduled_for.tzinfo:
            raise HTTPException(422,"Timezone required")
        due=data.scheduled_for.astimezone(timezone.utc)
        t=now()
        if not t-timedelta(minutes=1)<=due<=t+timedelta(days=90):
            raise HTTPException(422,"Schedule outside allowed window")
        job=uuid.uuid4().hex
        with db() as c:
            init(c)
            c.execute("BEGIN IMMEDIATE")
            try:
                existing=c.execute("SELECT id FROM brand_publish_jobs WHERE platform=? AND target=? AND caption=? AND due=?",
                    (data.platform,dest,caption,due.isoformat())).fetchone()
                if existing:
                    c.execute("COMMIT")
                    return {"id":existing["id"],"duplicate":True}
                c.execute("INSERT INTO brand_publish_jobs(id,platform,target,caption,due,state,created,updated) VALUES(?,?,?,?,?,'queued',?,?)",
                    (job,data.platform,dest,caption,due.isoformat(),t.isoformat(),t.isoformat()))
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return {"id":job,"state":"queued","target":dest}

    @app.post("/internal/growth-director/distribution/queue",status_code=201)
    def queue_growth_director_post(data: DirectorPost,request: Request):
        """Owner may approve an exact post derived from an existing Growth Director draft.

        This does not bypass account verification or the worker's live-publish gate.
        It deliberately cannot turn on external delivery on its own.
        """
        require_operator(request)
        if data.platform not in ("linkedin","facebook","bluesky"):
            raise HTTPException(422,"Platform unsupported by verified brand worker")
        if not data.approve_exact_public_post:
            raise HTTPException(422,"Review and explicitly approve the exact public caption")
        if len(data.caption.strip()) > (300 if data.platform=="bluesky" else 3000):
            raise HTTPException(422,"Caption too long for target")
        with db() as conn:
            row=conn.execute("SELECT id,state FROM growth_director_drafts WHERE id=? AND channel='linkedin'",
                             (data.source_draft_id,)).fetchone()
            if not row or row["state"]!="awaiting_review":
                raise HTTPException(404,"Source Growth Director draft unavailable")
        job=queue(Draft(platform=data.platform,caption=data.caption,
                        scheduled_for=data.scheduled_for,
                        approve_exact_public_post=True),request)
        return {**job,"source_draft_id":data.source_draft_id,
                "note":"Approved job queued; actual delivery requires independent worker, account verification and enablement"}

    @app.get("/internal/brand-publishing/jobs")
    def listing(request: Request):
        require_operator(request)
        with db() as c:
            init(c)
            return {"enabled":enabled(),"jobs":[dict(r) for r in c.execute(
                "SELECT id,platform,target,caption,due,state,updated,receipt FROM brand_publish_jobs ORDER BY created DESC LIMIT 100")]}

    @app.post("/internal/brand-publishing/jobs/{job}/cancel")
    def cancel(job: str,request: Request):
        require_operator(request)
        with db() as c:
            init(c)
            changed=c.execute("UPDATE brand_publish_jobs SET state='cancelled',updated=? WHERE id=? AND state='queued'",(now().isoformat(),job)).rowcount
        if changed!=1: raise HTTPException(409,"Only unclaimed jobs can be cancelled")
        return {"state":"cancelled"}

    @app.post("/internal/brand-publishing/claim")
    def claim(request: Request):
        worker_auth(request)
        t=now()
        with db() as c:
            init(c)
            c.execute("BEGIN IMMEDIATE")
            try:
                gate(c)
                # Never retry a post whose result may have reached a provider.
                c.execute("UPDATE brand_publish_jobs SET state='review',updated=? WHERE state='claimed' AND updated<?",
                    (t.isoformat(),(t-timedelta(minutes=10)).isoformat()))
                count=c.execute("SELECT COUNT(*) FROM brand_publish_jobs WHERE state IN ('claimed','published','review') AND updated>=?",
                    (t.strftime("%Y-%m-%d"),)).fetchone()[0]
                row=c.execute("SELECT id,platform,target,caption FROM brand_publish_jobs WHERE state='queued' AND due<=? ORDER BY due LIMIT 1",(t.isoformat(),)).fetchone()
                if not row or count>=3:
                    c.execute("COMMIT")
                    return {"job":None}
                if row["target"]!=target(row["platform"]):
                    c.execute("UPDATE brand_publish_jobs SET state='review',updated=? WHERE id=?",(t.isoformat(),row["id"]))
                    c.execute("COMMIT")
                    return {"job":None}
                lease=secrets.token_urlsafe(32)
                c.execute("UPDATE brand_publish_jobs SET state='claimed',lease=?,updated=? WHERE id=?",
                    (hashlib.sha256(lease.encode()).hexdigest(),t.isoformat(),row["id"]))
                c.execute("COMMIT")
                return {"job":{**dict(row),"lease":lease}}
            except Exception:
                c.execute("ROLLBACK")
                raise

    @app.post("/internal/brand-publishing/jobs/{job}/result")
    def result(job: str,data: Result,request: Request):
        worker_auth(request)
        if data.state not in ("published","review") or (data.state=="published" and not data.receipt):
            raise HTTPException(422,"Invalid delivery result")
        hashed=hashlib.sha256(data.lease.encode()).hexdigest()
        with db() as c:
            init(c)
            changed=c.execute("UPDATE brand_publish_jobs SET state=?,receipt=?,updated=?,lease=NULL WHERE id=? AND state='claimed' AND lease=?",
                (data.state,data.receipt,now().isoformat(),job,hashed)).rowcount
        if changed!=1: raise HTTPException(409,"Lease no longer active; reconcile manually")
        return {"state":data.state}
