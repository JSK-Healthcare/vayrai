"""Short-lived provider identity checks, isolated from publishing and from brand accounts."""
import base64
import hashlib
import os
import re
import secrets
import time
from urllib.parse import urlencode

import httpx
from . import tenant_social as base

# Provider endpoints are fixed. Subscriber input is never treated as a URL.
PROVIDERS = {
    "TikTok": ("https://www.tiktok.com/v2/auth/authorize/", "https://open.tiktokapis.com/v2/oauth/token/", "user.info.basic"),
    "X": ("https://x.com/i/oauth2/authorize", "https://api.x.com/2/oauth2/token", "tweet.read users.read"),
    "Pinterest": ("https://www.pinterest.com/oauth/", "https://api.pinterest.com/v5/oauth/token", "user_accounts:read"),
    "Reddit": ("https://www.reddit.com/api/v1/authorize", "https://www.reddit.com/api/v1/access_token", "identity"),
    "Snapchat": ("https://accounts.snapchat.com/accounts/oauth2/auth", "https://accounts.snapchat.com/accounts/oauth2/token", "https://auth.snapchat.com/oauth2/api/user.external_id"),
    "Twitch": ("https://id.twitch.tv/oauth2/authorize", "https://id.twitch.tv/oauth2/token", ""),
    "Mastodon": ("https://mastodon.social/oauth/authorize", "https://mastodon.social/oauth/token", "read:accounts"),
    "WhatsApp": ("https://www.facebook.com/{version}/dialog/oauth", "https://graph.facebook.com/{version}/oauth/access_token", "whatsapp_business_management"),
}
SLUGS = {name.lower(): name for name in PROVIDERS}


def dynamic_client(name):
    return name == "Mastodon" and not any("MASTODON_"+k in os.environ for k in
                                          ("CLIENT_ID","CLIENT_SECRET","IDENTITY_APPROVED"))


def setting(name, key):
    if dynamic_client(name) and key in ("CLIENT_ID","CLIENT_SECRET"):
        from . import mastodon_client
        try:
            pair = mastodon_client.credentials()
        except Exception:
            return ""
        if not pair:
            return ""
        return {"CLIENT_ID":pair[0],"CLIENT_SECRET":pair[1]}[key]
    return os.getenv(name.upper()+"_"+key, "").strip()


def tiktok_collision():
    return any(setting("TikTok", key) and setting("TikTok", key) == setting("TikTok", "SANDBOX_"+key)
               for key in ("CLIENT_ID","CLIENT_SECRET"))


def tiktok_status():
    if tiktok_collision():
        return "Blocked. Sandbox and production credentials overlap"
    if not (setting("TikTok","CLIENT_ID") and setting("TikTok","CLIENT_SECRET")):
        return "Production Login Kit credentials missing. Publishing unavailable"
    if not ready("TikTok"):
        return "Confirm production Login Kit approval and the workspace connection settings"
    from . import tiktok_post
    if tiktok_post.production_pilot(tiktok_post.TENANT):
        return "Login Kit configured. Private pilot requires creator consent. Public posts disabled"
    return "Production identity connection available. Direct Post is separate and remains disabled"


def ready(name):
    if name not in PROVIDERS or not base.enabled():
        return False
    if name == "TikTok" and tiktok_collision():
        return False
    if name == "WhatsApp" and not (re.fullmatch(r"v\d{2}\.0", os.getenv("META_GRAPH_VERSION",""))
                                    and base.valid_id(setting(name,"LOGIN_CONFIG_ID"))):
        return False
    return bool((dynamic_client(name) or setting(name,"IDENTITY_APPROVED") == "true") and setting(name,"CLIENT_ID")
                and setting(name,"CLIENT_SECRET"))


def callback(name):
    return base.ORIGIN+"/portal/social/identity/"+name.lower()+"/callback"


def cookie(name):
    return "__Host-vayrai-check-"+name.lower()


def schema(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS network_auth (
        tenant TEXT, network TEXT, state TEXT UNIQUE, browser TEXT, payload BLOB, expires INTEGER,
        PRIMARY KEY(tenant,network));
    CREATE TABLE IF NOT EXISTS network_checks (
        tenant TEXT, network TEXT, evidence BLOB, observed TEXT, expires INTEGER,
        PRIMARY KEY(tenant,network));
    """)
    for table in ("network_auth","network_checks"):
        c.execute("DELETE FROM "+table+" WHERE expires<=?", (int(time.time()),))


def sandbox(tenant, name):
    if name != "TikTok" or not tenant or setting(name,"IDENTITY_APPROVED") == "true":
        return False
    from . import pilot_access
    return bool(tenant == pilot_access.ID and pilot_access.enabled() and base.enabled()
                and setting(name,"SANDBOX_CLIENT_ID") and setting(name,"SANDBOX_CLIENT_SECRET"))


def start(tenant, name, account=""):
    test = sandbox(tenant, name)
    if not tenant or not (test or ready(name)):
        raise ValueError
    if name == "WhatsApp" and not base.valid_id(account):
        raise ValueError
    state, browser, verifier = [secrets.token_urlsafe(32) for _ in range(3)]
    url, _, scope = PROVIDERS[name]
    args = {"client_key" if name=="TikTok" else "client_id":setting(name,"CLIENT_ID"),
            "scope":scope, "state":state, "response_type":"code", "redirect_uri":callback(name)}
    if test:
        args["client_key"] = setting(name,"SANDBOX_CLIENT_ID")
    if name in ("X","Mastodon"):
        digest = hashlib.sha256(verifier.encode()).digest()
        args.update(code_challenge=base64.urlsafe_b64encode(digest).decode().rstrip("="), code_challenge_method="S256")
    if name == "Reddit":
        args.update(duration="temporary")
    if name == "WhatsApp":
        args.pop("scope")
        args.update(config_id=setting(name,"LOGIN_CONFIG_ID"),override_default_response_type="true")
    payload = base.encode(tenant,"auth:"+name,{"test":test,"verifier":verifier,"account":account if name=="WhatsApp" else ""})
    with base.store() as c:
        schema(c)
        c.execute("INSERT OR REPLACE INTO network_auth VALUES (?,?,?,?,?,?)",
                  (tenant,name,base.hashval(state),base.hashval(browser),payload,int(time.time())+900))
    return url.format(version=os.getenv("META_GRAPH_VERSION"))+"?"+urlencode(args), browser


def take(name, state, browser):
    if name not in PROVIDERS or not base.valid_nonce(state) or not base.valid_nonce(browser):
        raise ValueError
    with base.store() as c:
        schema(c)
        row = c.execute("""DELETE FROM network_auth WHERE network=? AND state=? AND browser=?
                         AND expires>? RETURNING tenant,payload""",
                        (name,base.hashval(state),base.hashval(browser),int(time.time()))).fetchone()
    if not row:
        raise ValueError
    payload = base.decode(row[0],"auth:"+name,row[1])
    if payload.get("test"):
        if not sandbox(row[0],name):
            raise ValueError
        payload["test_tenant"] = row[0]
    elif not ready(name):
        raise ValueError
    return row[0],payload


async def verify(name, code, payload):
    test = payload.get("test",False)
    allowed = sandbox(payload.get("test_tenant"),name) if test else ready(name)
    if not allowed or not 1 <= len(code) <= 4096:
        raise ValueError
    prefix = "SANDBOX_" if test else ""
    client, secret = setting(name,prefix+"CLIENT_ID"), setting(name,prefix+"CLIENT_SECRET")
    endpoint = PROVIDERS[name][1].format(version=os.getenv("META_GRAPH_VERSION"))
    body = dict(code=code,grant_type="authorization_code",redirect_uri=callback(name))
    auth = None
    if name in ("X","Reddit","Pinterest","Snapchat"):
        auth = (client,secret)
    else:
        body["client_key" if name=="TikTok" else "client_id"] = client
        body["client_secret"] = secret
    if name in ("X","Mastodon"):
        body["code_verifier"] = payload["verifier"]
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False,
                                  headers={"User-Agent":"VAYRAI/1.0 (+https://www.vayrai.com)"}) as h:
        result = base.result(await h.post(endpoint,data=body,auth=auth))
        token = result["access_token"]
        if not isinstance(token,str) or not 10 <= len(token) <= 8192:
            raise ValueError
        headers = base.headers(token)

        async def read(url):
            response = await h.get(url,headers=headers)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data,dict) or (name!="TikTok" and data.get("error")) or data.get("errors"):
                raise ValueError
            return data

        if name == "TikTok":
            if "scope" in result and "user.info.basic" not in str(result["scope"]).split(","):
                raise ValueError("TikTok identity scope missing")
            data = await read("https://open.tiktokapis.com/v2/user/info/?fields=open_id")
            if data.get("error",{}).get("code","ok") != "ok":
                raise ValueError
            uid = data["data"]["user"]["open_id"]
            if uid != result["open_id"]:
                raise ValueError
        elif name == "X":
            uid = (await read("https://api.x.com/2/users/me"))["data"]["id"]
        elif name == "Pinterest":
            uid = (await read("https://api.pinterest.com/v5/user_account"))["username"]
        elif name == "Reddit":
            uid = (await read("https://oauth.reddit.com/api/v1/me"))["id"]
        elif name == "Snapchat":
            response = await h.post("https://kit.snapchat.com/v1/me",headers=headers,
                                    json={"query":"{ me { externalId } }"})
            response.raise_for_status()
            uid = response.json()["data"]["me"]["externalId"]
        elif name == "Twitch":
            data = await read("https://id.twitch.tv/oauth2/validate")
            if data["client_id"] != client:
                raise ValueError
            uid = data["user_id"]
        elif name == "Mastodon":
            uid = (await read("https://mastodon.social/api/v1/accounts/verify_credentials"))["id"]
        elif name == "WhatsApp":
            account = payload["account"]
            if not base.valid_id(account):
                raise ValueError
            path = "https://graph.facebook.com/"+os.environ["META_GRAPH_VERSION"]+"/"+account
            data = await read(path+"/phone_numbers?fields=id&limit=1")
            uid = data["data"][0]["id"]
            if not base.valid_id(uid):
                raise ValueError
        if not isinstance(uid,str) or not uid.strip() or len(uid)>512:
            raise ValueError
        return uid


def save(tenant,name,uid):
    if sandbox(tenant,name):
        name = "TikTok-sandbox"
    elif not ready(name):
        raise ValueError
    evidence = base.encode(tenant,"check:"+name,{"id":uid})
    with base.store() as c:
        schema(c)
        c.execute("INSERT OR REPLACE INTO network_checks VALUES (?,?,?,?,?)",
                  (tenant,name,evidence,base.stamp(),int(time.time())+86400))


def listing(tenant):
    if not tenant or not base.enabled():
        return {}
    with base.store() as c:
        schema(c)
        checks = {name:observed for name,observed in c.execute(
            "SELECT network,observed FROM network_checks WHERE tenant=? AND expires>?",(tenant,int(time.time())))}


    test_check = checks.pop("TikTok-sandbox",None)
    if sandbox(tenant,"TikTok"):
        checks.pop("TikTok",None)
        if test_check:
            checks["TikTok"] = test_check
    return checks


def remove(tenant,name):
    with base.store() as c:
        schema(c)
        with c:
            c.execute("BEGIN IMMEDIATE")
            if name == "TikTok":
                c.execute("DELETE FROM network_checks WHERE tenant=? AND network='TikTok-sandbox'",(tenant,))
            for table in ("network_auth","network_checks"):
                c.execute("DELETE FROM "+table+" WHERE tenant=? AND network=?",(tenant,name))
