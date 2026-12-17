"""One app registration for the production service. No user accounts or posts."""
import os
import re
import time

import httpx

from . import tenant_social as base

ROOT = "https://mastodon.social"
CALLBACK = base.ORIGIN + "/portal/social/identity/mastodon/callback"
SCOPE = "read:accounts"
KEY = "mastodon.social-v1"
_cache = None


def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS oauth_apps(
        service TEXT PRIMARY KEY, sealed BLOB, started INTEGER NOT NULL)""")


def validate(data):
    if CALLBACK not in data.get("redirect_uris", []) or set(data.get("scopes", [])) != {SCOPE}:
        raise ValueError("Registration mismatch")
    for key in ("client_id", "client_secret"):
        if not re.fullmatch(r"[A-Za-z0-9_-]{16,256}", data[key]):
            raise ValueError("Invalid credential")
    return data["client_id"], data["client_secret"]


def credentials():
    global _cache
    if _cache is None:
        with base.store() as c:
            schema(c)
            item = c.execute("SELECT sealed FROM oauth_apps WHERE service=?", (KEY,)).fetchone()
        if item and item[0]:
            _cache = validate(base.decode("service", KEY, item[0]))
    return _cache


async def provision():
    if not base.enabled() or os.getenv("MASTODON_IDENTITY_APPROVED") is not None:
        return "managed"
    if os.getenv("MASTODON_CLIENT_ID") or os.getenv("MASTODON_CLIENT_SECRET"):
        return "managed"
    if credentials():
        return "stored"
    # Claim before network I/O. Never repeat an ambiguous POST at restart.
    with base.store() as c:
        schema(c)
        if not c.execute("INSERT OR IGNORE INTO oauth_apps VALUES (?,NULL,?)",
                         (KEY, int(time.time()))).rowcount:
            return "pending_review"
    async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False) as h:
        response = await h.post(ROOT+"/api/v1/apps",json={
            "client_name":"VAYRAI", "website":base.ORIGIN,
            "redirect_uris":[CALLBACK], "scopes":SCOPE})
        response.raise_for_status()
        data = response.json()
        validate(data)
        sealed = base.encode("service", KEY, {key:data[key] for key in
                             ("client_id","client_secret","redirect_uris","scopes")})
    with base.store() as c:
        if c.execute("UPDATE oauth_apps SET sealed=? WHERE service=? AND sealed IS NULL",
                     (sealed,KEY)).rowcount != 1:
            raise ValueError
    if credentials() != validate(data):
        raise ValueError
    return "registered"


async def startup():
    try:
        status = await provision()
    except httpx.HTTPStatusError as exc:
        status = "http_" + str(exc.response.status_code)
    except Exception as exc:
        status = type(exc).__name__
    print("VAYRAI_MASTODON registration="+status,flush=True)
    try:
        from . import youtube_identity, pilot_access
        print("VAYRAI_YOUTUBE_CHECK subscriber="+str(youtube_identity.ready()).lower()
              +" pilot="+str(youtube_identity.ready(pilot_access.ID)).lower(),flush=True)
    except Exception:
        print("VAYRAI_YOUTUBE_CHECK unavailable",flush=True)
