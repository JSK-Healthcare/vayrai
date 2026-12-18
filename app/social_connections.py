"""Unified social connection status and read-only Instagram professional identity verification.
No external publication, messages, new credentials, or account creation.
"""
import hashlib, hmac
import httpx
from . import tenant_social as base, tenant_social_extra as extra, social

REQUIREMENTS={
 "Facebook":"Meta business application, Login for Business configuration and approved Page permissions.",
 "Instagram":"Approved instagram_basic permission and a professional Instagram account linked to an authorised Facebook Page. Publishing requires additional permission and a media pipeline.",
 "LinkedIn":"Community Management API approval and company administrator OAuth.",
 "Bluesky":"Hosted Bluesky account and dedicated app password.",
 "YouTube":"Google OAuth client, YouTube Data API and applicable upload audit.",
 "TikTok":"Login Kit, Content Posting API approval and publishing audit.",
 "X":"Developer application, user OAuth and approved API access.",
 "Pinterest":"Pinterest developer application, OAuth and appropriate pins access.",
 "Threads":"Threads application, OAuth and approved publishing permission.",
 "WhatsApp":"WhatsApp Business Platform, approved business number, consent and message templates.",
 "Reddit":"Approved Data API access and community-specific permissions.",
 "Snapchat":"Approved business or public-profile API access.",
 "Telegram":"Authorised bot and explicit channel administrator permissions.",
 "Discord":"A dedicated incoming webhook for a channel you manage.",
 "Mastodon":"Instance-specific OAuth and approved account scopes.",
 "Twitch":"Developer application and authorised broadcaster scopes."
}

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS instagram_identity(
       tenant TEXT NOT NULL,page TEXT NOT NULL,token_digest TEXT NOT NULL,
       evidence BLOB NOT NULL,observed TEXT NOT NULL,PRIMARY KEY(tenant,page))""")

def digest(blob):return hashlib.sha256(blob).hexdigest()

def instagram_records(t):
    if not base.configured():return []
    with base.store() as c:
        schema(c)
        rows=c.execute("""SELECT i.page,i.token_digest,i.evidence,i.observed,a.token
            FROM instagram_identity i JOIN accounts a ON i.tenant=a.tenant AND i.page=a.page
            WHERE i.tenant=? AND a.status='connected'""",(t,)).fetchall()
        out=[]
        for r in rows:
            if not hmac.compare_digest(r["token_digest"],digest(r["token"])):continue
            x=base.decode(t,"instagram-identity:"+r["page"],r["evidence"])
            out.append({"page":r["page"],"username":x["username"],"id":x["id"],"observed":r["observed"]})
        return out

async def verify_instagram(t,page):
    if not base.configured() or not base.valid_id(page):raise ValueError("Meta connection unavailable")
    with base.store() as c:
        schema(c)
        r=c.execute("SELECT token FROM accounts WHERE tenant=? AND page=? AND status='connected'",(t,page)).fetchone()
        if not r:raise ValueError("Connect an authorised Facebook Page first")
        blob=r["token"]
        token=base.decode(t,"facebook:"+page,blob)
        # Clear stale evidence before an explicit recheck; no provider credentials are copied.
        c.execute("DELETE FROM instagram_identity WHERE tenant=? AND page=?",(t,page))
    async with httpx.AsyncClient(timeout=15,follow_redirects=False,trust_env=False) as client:
        p=base.result(await client.get(base.api(page),headers=base.headers(token),
            params={"fields":"id,instagram_business_account","appsecret_proof":base.proof(token)}))
        ident=(p.get("instagram_business_account") or {}).get("id")
        if p.get("id")!=page or not base.valid_id(ident):raise ValueError("No accessible linked professional Instagram account")
        x=base.result(await client.get(base.api(ident),headers=base.headers(token),
            params={"fields":"id,username","appsecret_proof":base.proof(token)}))
        name=x.get("username")
        if x.get("id")!=ident or not isinstance(name,str) or not 1<=len(name)<=100:raise ValueError("Instagram identity could not be verified")
    with base.store() as c:
        schema(c)
        r=c.execute("SELECT token FROM accounts WHERE tenant=? AND page=? AND status='connected'",(t,page)).fetchone()
        if not r or not hmac.compare_digest(digest(r["token"]),digest(blob)):raise ValueError("Connection changed; retry")
        c.execute("""INSERT INTO instagram_identity VALUES(?,?,?,?,?)
          ON CONFLICT(tenant,page) DO UPDATE SET token_digest=excluded.token_digest,evidence=excluded.evidence,observed=excluded.observed""",
          (t,page,digest(blob),base.encode(t,"instagram-identity:"+page,{"id":ident,"username":name}),base.stamp()))

def catalog(data,more,instagram,youtube=(),threads=(),tenant_id=None):
    from . import youtube_identity,threads_identity
    readiness={"Facebook":base.configured(),"LinkedIn":extra.li_ready(),"Bluesky":extra.bsky_ready(),"Instagram":base.configured(),"YouTube":youtube_identity.ready(tenant_id),"Threads":threads_identity.ready()}
    from . import channel_links
    from . import network_identity as net
    checked=net.listing(tenant_id)
    links=channel_links.listing(tenant_id)
    rows=[]
    for item in social.directory():
        name=item["name"]
        if name in net.PROVIDERS:
            test=net.sandbox(tenant_id,name)
            ready=test or net.ready(name)
            observed=checked.get(name)
            status="Identity verified within 24 hours" if observed else "Ready to verify" if ready else "Awaiting app configuration or approval"
            private_post = False
            if name=="TikTok":
                from . import tiktok_post
                private_post = tiktok_post.production_pilot(tenant_id)
            if test:
                status="Private sandbox · "+status
            elif name=="TikTok":
                status+=(" · Private video review available" if private_post else
                         " · Login Kit verifies identity only. Direct Post is unavailable.")
            rows.append(dict(name=name,icon=item["icon"],status=status,ready=ready,connected=0,sandbox=test,private_post=private_post,
                             requirement=REQUIREMENTS[name],anchor=name.lower(),implemented=ready or bool(observed),
                             identity_check=True,observed=observed))
            continue
        if name in channel_links.NAMES:
            link=links.get(name)
            ready=base.enabled()
            status="Saved connection · Manual approval for each post" if link else "Ready to verify" if ready else "Connections unavailable"
            rows.append(dict(name=name,icon=item["icon"],status=status,ready=ready,connected=int(bool(link)),
                             requirement=REQUIREMENTS[name],anchor=name.lower(),implemented=True,channel_link=link))
            continue
        accounts=data["accounts"] if name=="Facebook" else [a for a in more["accounts"] if a["provider"]==name.lower()]
        n=sum(a["status"]=="connected" for a in accounts)
        if name=="Instagram":n=len(instagram)
        if name=="YouTube":n=len(youtube)
        if name=="Threads":n=len(threads)
        ready=bool(readiness.get(name))
        if name=="Instagram":
            status=(f"{n} identity verified (read-only)" if n else "Ready for linked account verification" if ready else "Awaiting Meta configuration")
        elif name=="YouTube":status=f"{n} channel identity verified (read-only, expires in 24h)" if n else ("Ready for private test" if not youtube_identity.ready() else "Ready for channel verification") if ready else "Awaiting Google OAuth approval and configuration"
        elif name=="Threads":status=f"{n} identity verified (read-only, expires in 24h)" if n else "Ready for profile verification" if ready else "Awaiting Threads OAuth approval and configuration"
        elif n:status=f"{n} connected destination(s)" if ready else f"{n} stored destination(s); provider unavailable"
        elif ready:status="Ready to connect"
        else:status="Awaiting configuration or approval" if name in readiness else "Connector not yet implemented"
        rows.append({"name":name,"icon":item["icon"],"status":status,"ready":ready,"connected":n if ready else 0,
                     "requirement":REQUIREMENTS[name],"anchor":name.lower(),"implemented":name in readiness})
    return rows
