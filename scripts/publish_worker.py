"""Dedicated, fail-closed brand worker. Keep provider credentials on this service only."""
import os
import re
import time
import signal
from datetime import datetime, timezone
import httpx

STOP=False
def stop(*_):
    global STOP
    STOP=True

def publish(client,job):
    platform=job["platform"]
    caption=job["caption"]
    if platform=="facebook":
        target=os.environ["VAYRAI_FACEBOOK_PAGE_ID"]
        version=os.environ["FACEBOOK_GRAPH_VERSION"]
        if job["target"]!=target or not re.fullmatch(r"[0-9]{5,30}",target) or not re.fullmatch(r"v[0-9]{2}[.]0",version):
            raise ValueError("Target mismatch")
        base="https://graph.facebook.com/"+version
        headers={"Authorization":"Bearer "+os.environ["FACEBOOK_PAGE_ACCESS_TOKEN"]}
        r=client.get(base+"/me",headers=headers,params={"fields":"id"})
        r.raise_for_status()
        if r.json().get("id")!=target:raise ValueError("Page identity mismatch")
        if STOP:raise ValueError("Worker stopped")
        r=client.post(base+"/"+target+"/feed",headers=headers,json={"message":caption})
        r.raise_for_status()
        receipt=r.json().get("id","")
        if not isinstance(receipt,str) or not re.fullmatch(re.escape(target)+r"_[0-9]+",receipt):
            raise ValueError("Unconfirmed page receipt")
        return receipt
    if platform=="linkedin":
        target=os.environ["VAYRAI_LINKEDIN_ORG"]
        version=os.environ["LINKEDIN_API_VERSION"]
        if job["target"]!=target or not re.fullmatch(r"urn:li:organization:[0-9]+",target) or not re.fullmatch(r"20[0-9]{2}(0[1-9]|1[0-2])",version):
            raise ValueError("Target mismatch")
        r=client.post("https://api.linkedin.com/rest/posts",
            headers={"Authorization":"Bearer "+os.environ["LINKEDIN_ACCESS_TOKEN"],"LinkedIn-Version":version,"X-Restli-Protocol-Version":"2.0.0"},
            json={"author":target,"commentary":caption,"visibility":"PUBLIC","distribution":{"feedDistribution":"MAIN_FEED","targetEntities":[],"thirdPartyDistributionChannels":[]},"lifecycleState":"PUBLISHED","isReshareDisabledByAuthor":False})
        r.raise_for_status()
        receipt=r.headers.get("x-restli-id","")
        if r.status_code!=201 or not receipt.startswith("urn:li:"):
            raise ValueError("Unconfirmed receipt")
        return receipt
    if platform=="bluesky":
        did=os.environ["VAYRAI_BLUESKY_DID"]
        if job["target"]!=did or len(caption)>300:
            raise ValueError("Target mismatch")
        base="https://bsky.social/xrpc/"
        r=client.post(base+"com.atproto.server.createSession",json={"identifier":os.environ["BLUESKY_HANDLE"],"password":os.environ["BLUESKY_APP_PASSWORD"]})
        r.raise_for_status()
        session=r.json()
        if session["did"]!=did: raise ValueError("Account identity mismatch")
        r=client.post(base+"com.atproto.repo.createRecord",headers={"Authorization":"Bearer "+session["accessJwt"]},
            json={"repo":did,"collection":"app.bsky.feed.post","record":{"$type":"app.bsky.feed.post","text":caption,"createdAt":datetime.now(timezone.utc).isoformat()}})
        r.raise_for_status()
        uri=r.json()["uri"]
        if not uri.startswith("at://"+did+"/app.bsky.feed.post/"): raise ValueError("Unconfirmed receipt")
        return uri
    raise ValueError("Unsupported channel")

def cycle(client,base,headers):
    r=client.post(base+"/internal/brand-publishing/claim",headers=headers)
    if r.status_code==409: return
    r.raise_for_status()
    job=r.json().get("job")
    if not job: return
    # No automatic retry after any possible provider request.
    state,receipt="review",""
    try:
        if not STOP:
            receipt=publish(client,job)
            state="published"
    except Exception:
        pass
    r=client.post(base+"/internal/brand-publishing/jobs/"+job["id"]+"/result",
        headers=headers,json={"lease":job["lease"],"state":state,"receipt":receipt})
    r.raise_for_status()
    print("brand_job_"+state,flush=True)

def main():
    base=os.environ["VAYRAI_WORKER_API_URL"].rstrip("/")
    secret=os.environ["PUBLISH_WORKER_SECRET"]
    if not base.startswith("https://") or len(secret)<32 or os.getenv("NEXUS_DURABLE_STORAGE_VERIFIED")!="true":
        raise SystemExit("HTTPS, strong worker secret and verified durable storage required")
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    with httpx.Client(timeout=20,follow_redirects=False) as client:
        while not STOP:
            try:
                if os.getenv("SOCIAL_PUBLISH_ENABLED","false").lower()=="true":
                    cycle(client,base,{"x-vayrai-publish-worker":secret})
            except Exception as e:
                print("brand_worker_error:"+type(e).__name__,flush=True)
            for _ in range(60):
                if STOP: break
                time.sleep(1)

if __name__=="__main__":
    main()
