"""Owner-only brand publishing queue. No customer account credentials are accepted."""
import hashlib
import os
import re
import secrets
import uuid
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from . import editorial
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

@contextmanager
def durable_queue(runtime, create=True):
    """Keep owner jobs outside the fixed 44-table commercial PostgreSQL schema.

    Do not fall back to ephemeral storage. All workers claim via this service.
    Only a private persistent mount may hold the production queue.
    """
    if isinstance(runtime, sqlite3.Connection):
        if create:
            init(runtime)
        yield runtime
        return
    root = Path(os.getenv("VAYRAI_PERSISTENT_MOUNT", "/nonexistent")).resolve()
    if not root.is_mount() or os.getenv("NEXUS_DURABLE_STORAGE_VERIFIED") != "true":
        raise HTTPException(503, "Persistent publishing storage unavailable")
    directory = root / "private-brand-publishing"
    if directory.is_symlink():
        raise HTTPException(503, "Invalid queue directory")
    path = directory / "jobs.sqlite3"
    if not create and not path.exists():
        yield None
        return
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
        directory.chmod(0o700)
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise HTTPException(503, "Private queue file required")
    conn = sqlite3.connect(path.as_uri() + ("?mode=rw" if create else "?mode=ro"),
                           uri=True, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        if create:
            init(conn)
        yield conn
    finally:
        conn.close()


def delivery_counts(runtime, day):
    """Only platform receipts for this UTC day count as published."""
    counts = {"confirmed_today": 0, "queued": 0, "review": 0, "claimed": 0}
    with durable_queue(runtime, create=False) as c:
        if c is None or not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='brand_publish_jobs'").fetchone():
            return counts
        for state, n in c.execute("SELECT state,COUNT(*) FROM brand_publish_jobs WHERE state IN ('queued','review','claimed') GROUP BY state"):
            counts[state] = int(n)
        counts["confirmed_today"] = int(c.execute("""SELECT COUNT(*) FROM brand_publish_jobs
            WHERE state='published' AND receipt IS NOT NULL AND receipt<>'' AND substr(updated,1,10)=?""",(day,)).fetchone()[0])
    return counts


def valid_receipt(platform, dest, receipt):
    if platform=="linkedin":
        return bool(re.fullmatch(r"urn:li:(?:share|ugcPost|activity):[0-9]+", receipt))
    if platform=="facebook":
        return bool(re.fullmatch(re.escape(dest)+r"_[0-9]+", receipt))
    if platform=="bluesky":
        return bool(re.fullmatch(r"at://"+re.escape(dest)+r"/app\.bsky\.feed\.post/[A-Za-z0-9._~-]+", receipt))
    return False


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS brand_publish_jobs (
    id TEXT PRIMARY KEY, platform TEXT NOT NULL, target TEXT NOT NULL,
    caption TEXT NOT NULL, due TEXT NOT NULL, state TEXT NOT NULL,
    created TEXT NOT NULL, updated TEXT NOT NULL, lease TEXT, receipt TEXT,
    UNIQUE(platform,target,caption,due))""")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS brand_unique_receipt ON brand_publish_jobs(platform,receipt) WHERE state='published' AND receipt IS NOT NULL AND receipt<>''")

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
        with db() as runtime, durable_queue(runtime) as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                existing=c.execute("SELECT id FROM brand_publish_jobs WHERE platform=? AND target=? AND caption=? AND due=?",
                    (data.platform,dest,caption,due.isoformat())).fetchone()
                if existing:
                    c.execute("COMMIT")
                    return {"id":existing["id"],"duplicate":True}
                recent=c.execute("""SELECT caption FROM brand_publish_jobs
                    WHERE platform=? AND target=? AND state<>'cancelled' AND due>=? AND due<=?
                    ORDER BY due DESC LIMIT 100""",
                    (data.platform,dest,(due-timedelta(days=14)).isoformat(),(due+timedelta(days=14)).isoformat()))
                flags=editorial.review(caption,data.platform,(row[0] for row in recent))
                if flags:
                    raise HTTPException(422,"Caption needs review: "+", ".join(flags))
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
        with db() as runtime, durable_queue(runtime) as c:
            return {"enabled":enabled(),"jobs":[dict(r) for r in c.execute(
                "SELECT id,platform,target,caption,due,state,updated,receipt FROM brand_publish_jobs ORDER BY created DESC LIMIT 100")]}

    @app.post("/internal/brand-publishing/jobs/{job}/cancel")
    def cancel(job: str,request: Request):
        require_operator(request)
        with db() as runtime, durable_queue(runtime) as c:
            changed=c.execute("UPDATE brand_publish_jobs SET state='cancelled',updated=? WHERE id=? AND state='queued'",(now().isoformat(),job)).rowcount
        if changed!=1: raise HTTPException(409,"Only unclaimed jobs can be cancelled")
        return {"state":"cancelled"}

    @app.post("/internal/brand-publishing/claim")
    def claim(request: Request):
        worker_auth(request)
        t=now()
        with db() as runtime, durable_queue(runtime) as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                gate(runtime)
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
        with db() as runtime, durable_queue(runtime) as c:
            if data.state=="published":
                row=c.execute("SELECT platform,target FROM brand_publish_jobs WHERE id=? AND state='claimed' AND lease=?",
                              (job,hashed)).fetchone()
                if not row:
                    raise HTTPException(409,"Lease no longer active; reconcile manually")
                if not valid_receipt(row[0],row[1],data.receipt):
                    raise HTTPException(422,"Unrecognised provider receipt")
            changed=c.execute("UPDATE brand_publish_jobs SET state=?,receipt=?,updated=?,lease=NULL WHERE id=? AND state='claimed' AND lease=?",
                (data.state,data.receipt,now().isoformat(),job,hashed)).rowcount
        if changed!=1: raise HTTPException(409,"Lease no longer active; reconcile manually")
        return {"state":data.state}
