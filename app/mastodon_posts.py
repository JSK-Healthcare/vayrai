"""Single-use text delivery. The existing identity-only client never requests write access."""
import asyncio
import base64
import hashlib
import os
import re
import secrets
import time
from urllib.parse import urlencode

import httpx
from . import mastodon_client as client, tenant_social as base

CALLBACK = base.ORIGIN + "/portal/social/mastodon/callback"
KEY = "mastodon.social-post-v1"
COOKIE = "__Host-vayrai-mastodon-post"
SCOPES = "read:accounts write:statuses"
AUDIENCES = {"private":"Followers only", "unlisted":"Public, less visible", "public":"Public"}


def enabled():
    return base.enabled() and os.getenv("MASTODON_POSTS_ENABLED","true")=="true" and os.getenv("MASTODON_IDENTITY_APPROVED")!="false"


def credentials():
    with base.store() as c:
        client.schema(c)
        row = c.execute("SELECT sealed FROM oauth_apps WHERE service=?", (KEY,)).fetchone()
    if not row or not row[0]:
        raise ValueError
    return base.decode("service",KEY,row[0])


async def prepare():
    if not enabled():
        return "disabled"
    with base.store() as c:
        client.schema(c)
        claimed = c.execute("INSERT OR IGNORE INTO oauth_apps VALUES (?,NULL,?)",
                            (KEY,int(time.time()))).rowcount
    if not claimed:
        credentials()
        return "stored"
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as h:
        response=await h.post(client.ROOT+"/api/v1/apps",json={
            "client_name":"VAYRAI Content Studio","website":base.ORIGIN,
            "redirect_uris":[CALLBACK],"scopes":SCOPES})
        data=base.result(response)
    if data.get("redirect_uris")!=[CALLBACK] or set(data.get("scopes",[]))!=set(SCOPES.split()):
        raise ValueError
    pair={k:data[k] for k in ("client_id","client_secret")}
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{16,256}",v) for v in pair.values()):
        raise ValueError
    with base.store() as c:
        c.execute("UPDATE oauth_apps SET sealed=? WHERE service=? AND sealed IS NULL",
                  (base.encode("service",KEY,pair),KEY))
    if credentials()!=pair:
        raise ValueError
    return "registered"


async def startup():
    try:
        status=await prepare()
    except Exception as exc:
        status=type(exc).__name__
    print("VAYRAI_MASTODON_POSTS client="+status,flush=True)
    while enabled():
        await asyncio.sleep(300)
        try:
            with base.store() as c:
                if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mastodon_actions'").fetchone():
                    c.execute("DELETE FROM mastodon_actions WHERE expires<=?",(int(time.time()),))
        except Exception:
            print("VAYRAI_MASTODON_POSTS cleanup=unavailable",flush=True)


def available():
    try:
        return enabled() and bool(credentials())
    except Exception:
        return False


def issue(tenant,stage,data,ttl):
    nonce=secrets.token_urlsafe(32)
    browser=secrets.token_urlsafe(32)
    sealed=base.encode(tenant,KEY+stage,data)
    with base.store() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS mastodon_actions(
            tenant TEXT PRIMARY KEY,stage TEXT,nonce TEXT UNIQUE,browser TEXT,expires INTEGER,sealed BLOB)""")
        c.execute("DELETE FROM mastodon_actions WHERE expires<=?",(int(time.time()),))
        c.execute("INSERT OR REPLACE INTO mastodon_actions VALUES(?,?,?,?,?,?)",
                  (tenant,stage,base.hashval(nonce),base.hashval(browser),int(time.time())+ttl,sealed))
    return nonce,browser


def consume(stage,nonce,browser):
    if not enabled() or not base.valid_nonce(nonce) or not base.valid_nonce(browser):
        raise ValueError
    with base.store() as c:
        row=c.execute("""DELETE FROM mastodon_actions WHERE stage=? AND nonce=? AND browser=?
                         AND expires>? RETURNING tenant,sealed""",
                      (stage,base.hashval(nonce),base.hashval(browser),int(time.time()))).fetchone()
    if not row:
        raise ValueError
    return row[0],base.decode(row[0],KEY+stage,row[1])


def start(tenant,content,audience):
    content=content.strip()
    if not enabled() or not tenant or audience not in AUDIENCES or not 1<=len(content)<=500:
        raise ValueError
    pair=credentials()
    verifier=secrets.token_urlsafe(32)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state,browser=issue(tenant,"oauth",dict(content=content,audience=audience,verifier=verifier),900)
    return client.ROOT+"/oauth/authorize?"+urlencode(dict(client_id=pair["client_id"],
        redirect_uri=CALLBACK,response_type="code",state=state,scope=SCOPES,force_login="true",
        code_challenge=challenge,code_challenge_method="S256")),browser


async def review(tenant,data,code):
    if not enabled() or not 1<=len(code)<=4096:
        raise ValueError
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as h:
        result=base.result(await h.post(client.ROOT+"/oauth/token",data=dict(credentials(),
            grant_type="authorization_code",redirect_uri=CALLBACK,code=code,code_verifier=data["verifier"])))
        token=result["access_token"]
        if not isinstance(token,str) or not 10<=len(token)<=1024 or set(result["scope"].split())!=set(SCOPES.split()):
            raise ValueError
        try:
            user=base.result(await h.get(client.ROOT+"/api/v1/accounts/verify_credentials",headers=base.headers(token)))
            if not re.fullmatch(r"[0-9]{1,25}",user["id"]) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}",user["username"]):
                raise ValueError
            action=dict(content=data["content"],audience=data["audience"],uid=user["id"],username=user["username"])
            # Only the browser holds the encrypted, short-lived bearer credential.
            nonce,browser=issue(tenant,"review",action,600)
            envelope=base.encode(tenant,KEY+nonce,{"token":token}).decode()
            return action,nonce,browser+"."+envelope
        except Exception:
            await revoke(h,token)
            raise


async def revoke(h,token):
    try:
        result=await h.post(client.ROOT+"/oauth/revoke",data=dict(credentials(),token=token))
        return result.is_success
    except Exception:
        return False


def accept(nonce,cookie):
    browser,encrypted=cookie.split(".",1)
    tenant,data=consume("review",nonce,browser)
    token=base.decode(tenant,KEY+nonce,encrypted.encode())["token"]
    return tenant,data,token


async def finish(tenant,data,token,approved):
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as h:
        try:
            if not approved or not enabled():
                return None
            headers=base.headers(token)
            user=base.result(await h.get(client.ROOT+"/api/v1/accounts/verify_credentials",headers=headers))
            if user.get("id")!=data["uid"] or user.get("username")!=data["username"]:
                raise ValueError
            headers["Idempotency-Key"]=base.hashval(tenant+":"+data["uid"]+":"+data["audience"]+":"+data["content"])
            sent=base.result(await h.post(client.ROOT+"/api/v1/statuses",headers=headers,
                             json={"status":data["content"],"visibility":data["audience"]}))
            if (sent["account"]["id"]!=data["uid"] or sent["visibility"]!=data["audience"]
                    or not re.fullmatch(r"[1-9][0-9]{0,24}",sent["id"])):
                raise ValueError
            return sent["id"]
        finally:
            if not await revoke(h,token):
                print("VAYRAI_MASTODON_POSTS revocation=unconfirmed",flush=True)
