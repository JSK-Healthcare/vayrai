"""Optional YouTube publishing. Only a reviewed, immutable item can reach the worker."""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from . import tenant_social as base, pilot_access, youtube_identity

API = "https://www.googleapis.com/youtube/v3/"
AUTH = "https://oauth2.googleapis.com/"
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
COOKIE = "__Host-vayrai-yt-publish"
PATH = "/portal/social/youtube/studio"
LIMIT = 32 * 1024 * 1024
DAY = 86400
NOTICE = "2026-12-19.1"


def now():
    return int(time.time())


def stamp(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def allowed(t):
    mode = os.getenv("YOUTUBE_STUDIO_MODE", "off")
    return base.enabled() and (mode == "approved" or
        (mode == "pilot" and t == pilot_access.ID and pilot_access.enabled())) and bool(
        re.fullmatch(r"[A-Za-z0-9._-]{10,200}\.apps\.googleusercontent\.com", os.getenv("YOUTUBE_CLIENT_ID", ""))) and len(os.getenv("YOUTUBE_CLIENT_SECRET", "")) >= 12


def live(t):
    return allowed(t) and os.getenv("YOUTUBE_STUDIO_SEND") == "true"


def require(ok):
    if not ok:
        raise ValueError("YouTube action unavailable or expired")


@contextmanager
def tx():
    with base.store() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS y_auth(t TEXT PRIMARY KEY,state TEXT UNIQUE,browser TEXT,expires INTEGER,v BLOB);
        CREATE TABLE IF NOT EXISTS y_account(t TEXT PRIMARY KEY,ref TEXT,secret BLOB,paused INTEGER,monitor INTEGER,next_poll INTEGER,inbox BLOB,seen INTEGER);
        CREATE TABLE IF NOT EXISTS y_item(id TEXT PRIMARY KEY,t TEXT,ref TEXT,kind TEXT,due INTEGER,changed INTEGER,status TEXT,body BLOB,media BLOB);
        CREATE INDEX IF NOT EXISTS y_ready ON y_item(status,due);
        CREATE TABLE IF NOT EXISTS y_event(t TEXT,at INTEGER,event TEXT,item TEXT);
        CREATE INDEX IF NOT EXISTS y_recent ON y_event(t,at);
        """)
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise


def log(c, t, event, item=""):
    c.execute("INSERT INTO y_event VALUES(?,?,?,?)", (t, now(), event, item))


def account(c, t, ref=None, active=False):
    row = c.execute("SELECT * FROM y_account WHERE t=?", (t,)).fetchone()
    require(row and (ref is None or ref == row["ref"]) and (not active or not row["paused"]))
    return row


def secret(row):
    return base.decode(row["t"], "yt-account:" + row["ref"], row["secret"])


def start(t):
    require(allowed(t))
    state, browser, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    key = base.hashval(state)
    with tx() as c:
        require(not c.execute("SELECT 1 FROM y_account WHERE t=?", (t,)).fetchone())
        c.execute("INSERT OR REPLACE INTO y_auth VALUES(?,?,?,?,?)",
                  (t, key, base.hashval(browser), now()+900, base.encode(t, "yt-session:"+key, verifier)))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"], "redirect_uri": youtube_identity.CALLBACK,
        "response_type": "code", "state": "pub_"+state, "scope": SCOPE, "prompt": "consent select_account",
        "access_type": "offline", "code_challenge": challenge, "code_challenge_method": "S256"}), browser


def client():
    return httpx.AsyncClient(timeout=30, follow_redirects=False, trust_env=False)


async def grant(h, **data):
    data.update(client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    res = await h.post(AUTH+"token", data=data)
    if res.status_code == 400 and res.json().get("error") == "invalid_grant":
        raise PermissionError()
    d = base.result(res)
    require(SCOPE in d.get("scope", "").split() and 20 <= len(d["access_token"]) <= 8192)
    return d


async def channel(h, token):
    result = base.result(await h.get(API+"channels", headers=base.headers(token), params={
        "part": "snippet", "mine": "true", "fields": "items(id,snippet(title)),nextPageToken"}))
    item, = result["items"]
    require(not result.get("nextPageToken") and re.fullmatch(r"UC[\w-]{22}", item["id"], re.ASCII))
    return item["id"], item["snippet"]["title"]


async def finish(state, browser, code, eligible):
    require(state.startswith("pub_") and base.valid_nonce(state[4:]) and base.valid_nonce(browser))
    key = base.hashval(state[4:])
    with tx() as c:
        row = c.execute("SELECT * FROM y_auth WHERE state=?", (key,)).fetchone()
        require(row and row["expires"] > now() and hmac.compare_digest(row["browser"], base.hashval(browser)))
        t = row["t"]
        c.execute("DELETE FROM y_auth WHERE t=?", (t,))
    require(allowed(t) and eligible(t) and 0 < len(code) <= 4096)
    async with client() as h:
        data = await grant(h, code=code, grant_type="authorization_code", redirect_uri=youtube_identity.CALLBACK,
                           code_verifier=base.decode(t, "yt-session:"+key, row["v"]))
        require(20 <= len(data["refresh_token"]) <= 8192)
        cid, title = await channel(h, data["access_token"])
    ref = secrets.token_hex(16)
    require(allowed(t) and eligible(t))
    with tx() as c:
        payload = dict(channel=cid, title=title, refresh=data["refresh_token"], verified=now())
        c.execute("INSERT INTO y_account VALUES(?,?,?,0,0,0,NULL,0)", (t, ref, base.encode(t, "yt-account:"+ref, payload)))
        log(c, t, "Connected · accepted notice "+NOTICE+" · offline YouTube publishing")


def erase(c, t):
    for table in ("y_auth", "y_account", "y_item", "y_event"):
        c.execute("DELETE FROM "+table+" WHERE t=?", (t,))


async def disconnect(t, ref):
    with tx() as c:
        token = secret(account(c, t, ref))["refresh"]
        erase(c, t)
    async with client() as h:
        return (await h.post(AUTH+"revoke", data={"token": token})).is_success


async def access(h, t, ref):
    with tx() as c:
        info = secret(account(c, t, ref, True))
    try:
        d = await grant(h, refresh_token=info["refresh"], grant_type="refresh_token")
    except PermissionError:
        with tx() as c:
            account(c, t, ref)
            erase(c, t)
        raise
    token = d["access_token"]
    cid, title = await channel(h, token)
    require(cid == info["channel"])
    info.update(title=title, verified=now(), refresh=d.get("refresh_token", info["refresh"]))
    with tx() as c:
        account(c, t, ref, True)
        c.execute("UPDATE y_account SET secret=? WHERE t=?", (base.encode(t, "yt-account:"+ref, info), t))
    return token, cid


async def monitor(t, ref, automatic=False):
    require(allowed(t))
    with tx() as c:
        a = account(c, t, ref, True)
        require(not automatic or (a["monitor"] and a["next_poll"] <= now()))
        c.execute("UPDATE y_account SET next_poll=? WHERE t=?", (now()+1800, t))
    async with client() as h:
        token, cid = await access(h, t, ref)
        headers = base.headers(token)
        threads = base.result(await h.get(API+"commentThreads", headers=headers, params={
            "part":"snippet", "allThreadsRelatedToChannelId":cid, "maxResults":25, "textFormat":"plainText",
            "fields":"items(snippet(videoId,canReply,topLevelComment(id,snippet(textDisplay,authorDisplayName))))"}))
        entries = [i["snippet"] for i in threads.get("items", []) if i["snippet"].get("videoId")]
        titles = {}
        if entries:
            videos = base.result(await h.get(API+"videos", headers=headers, params={"part":"snippet",
                "id":",".join(sorted({e["videoId"] for e in entries})), "fields":"items(id,snippet(title,channelId))"}))
            titles = {v["id"]:v["snippet"]["title"] for v in videos["items"] if v["snippet"]["channelId"] == cid}
        inbox = []
        for e in entries:
            if e["videoId"] in titles:
                x = e["topLevelComment"]
                inbox.append(dict(parent=x["id"], video=e["videoId"], title=titles[e["videoId"]],
                    author=x["snippet"]["authorDisplayName"], text=x["snippet"]["textDisplay"], reply=e["canReply"]))
    with tx() as c:
        a = account(c, t, ref, True)
        require(not automatic or a["monitor"])
        c.execute("UPDATE y_account SET inbox=?,seen=? WHERE t=?", (base.encode(t, "yt-inbox:"+ref, inbox), now(), t))
        log(c, t, "Checked recent video comments")


def comments(a):
    if a["inbox"] and a["seen"] > now()-DAY:
        return base.decode(a["t"], "yt-inbox:"+a["ref"], a["inbox"])
    return []


def draft(t, ref, form, media=None):
    require(allowed(t))
    due = int(datetime.strptime(form["when"], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp()) if form.get("when") else 0
    require(not due or now() < due <= now()+7*DAY)
    item = secrets.token_hex(16)
    with tx() as c:
        a = account(c, t, ref, True)
        require(c.execute("SELECT count(*) FROM y_item WHERE t=? AND status IN ('draft','queued','sending')", (t,)).fetchone()[0] < 8)
        info = secret(a)
        body = dict(channel=info["channel"], due=due)
        encrypted = None
        if media is not None:
            kind = "video"
            require(12 <= len(media) <= LIMIT and media[4:8] == b"ftyp")
            title, desc = form["title"].strip(), form["description"]
            require(0 < len(title) <= 100 and len(desc.encode()) <= 5000 and not re.search("[<>]", title+desc))
            require(form["visibility"] in ("public","private","unlisted"))
            require(form["kids"] in ("yes","no") and form["synthetic"] in ("yes","no"))
            body.update(title=title, description=desc, visibility=form["visibility"], kids=form["kids"],
                        synthetic=form["synthetic"], digest=hashlib.sha256(media).hexdigest())
            encrypted = base.encode(t, "yt-video:"+item, base64.b64encode(media).decode())
        else:
            kind = "reply"
            parent, = [x for x in comments(a) if x["parent"] == form["parent"] and x["reply"]]
            require(0 < len(form["reply"].strip()) <= 2000)
            body.update(target=parent, reply=form["reply"].strip())
        c.execute("INSERT INTO y_item VALUES(?,?,?,?,?,?,'draft',?,?)",
                  (item,t,ref,kind,due,now(),base.encode(t,"yt-item:"+item,body),encrypted))
        log(c,t,"Draft created",item)


def unpack(row):
    return base.decode(row["t"], "yt-item:"+row["id"], row["body"])


def video(row):
    raw = base64.b64decode(base.decode(row["t"], "yt-video:"+row["id"], row["media"]))
    require(hashlib.sha256(raw).hexdigest() == unpack(row)["digest"])
    return raw


def control(t, ref, action, item="", consent=False):
    with tx() as c:
        a = account(c, t, ref)
        if action == "pause":
            c.execute("UPDATE y_account SET paused=1,monitor=0 WHERE t=?", (t,))
            c.execute("UPDATE y_item SET status='draft',changed=? WHERE t=? AND status='queued'", (now(),t))
            c.execute("UPDATE y_item SET status='unconfirmed',media=NULL WHERE t=? AND status='sending'", (t,))
        elif action == "resume":
            require(allowed(t))
            c.execute("UPDATE y_account SET paused=0 WHERE t=?", (t,))
        elif action in ("watch","stop"):
            require(action=="stop" or (allowed(t) and not a["paused"]))
            c.execute("UPDATE y_account SET monitor=?,next_poll=0 WHERE t=?", (int(action=="watch"),t))
        else:
            row = c.execute("SELECT * FROM y_item WHERE t=? AND ref=? AND id=?", (t,ref,item)).fetchone()
            require(row and row["status"] in ("queued","draft"))
            if action == "cancel":
                c.execute("DELETE FROM y_item WHERE id=?", (item,))
            else:
                require(action=="approve" and consent and live(t) and not a["paused"] and row["status"]=="draft")
                require(row["changed"] > now()-DAY and (not row["due"] or row["due"]>now()))
                require(unpack(row)["channel"] == secret(a)["channel"])
                c.execute("UPDATE y_item SET status='queued',changed=? WHERE id=?", (now(),item))
                action = "Approved "+row["kind"]+" · "+NOTICE
        log(c,t,action,item)


def dashboard(t):
    with tx() as c:
        a = c.execute("SELECT * FROM y_account WHERE t=?", (t,)).fetchone()
        view = dict(available=allowed(t), live=live(t), connected=bool(a), items=[], events=[])
        if not a:
            return view
        info = secret(a)
        view.update(title=info["title"], channel=info["channel"], ref=a["ref"], paused=a["paused"],
                    watching=a["monitor"], inbox=comments(a), seen=stamp(a["seen"]) if a["seen"] else "")
        for row in c.execute("SELECT id,t,kind,body,status,due FROM y_item WHERE t=? ORDER BY changed DESC LIMIT 80", (t,)):
            view["items"].append(dict(id=row["id"], kind=row["kind"], status=row["status"], data=unpack(row),
                                      when=stamp(row["due"]) if row["due"] else "As soon as approved"))
        view["events"] = [(stamp(r["at"]),r["event"],r["item"][:8]) for r in c.execute(
            "SELECT * FROM y_event WHERE t=? ORDER BY rowid DESC LIMIT 60", (t,))]
        return view


def preview(t, ref, item):
    with tx() as c:
        account(c, t, ref)
        row = c.execute("SELECT * FROM y_item WHERE id=? AND t=? AND ref=? AND media IS NOT NULL", (item,t,ref)).fetchone()
        require(row)
        return video(row)


def claim(t, item):
    with tx() as c:
        row = c.execute("SELECT * FROM y_item WHERE t=? AND id=? AND status='queued' AND due<=?", (t,item,now())).fetchone()
        if not row or not live(t):
            return
        account(c,t,row["ref"],True)
        if now() - (row["due"] or row["changed"]) > 900:
            c.execute("UPDATE y_item SET status='expired',media=NULL WHERE id=?", (item,))
            log(c,t,"Missed dispatch window",item)
            return
        c.execute("UPDATE y_item SET status='sending',changed=? WHERE id=?", (now(),item))
        log(c,t,"Claimed for delivery",item)
        return row


async def dispatch(t, item, eligible):
    if not eligible(t):
        return
    row = claim(t,item)
    if not row:
        return
    state = "blocked"
    try:
        body = unpack(row)
        require(body["due"] == row["due"])
        async with client() as h:
            token, cid = await access(h,t,row["ref"])
            require(cid == body["channel"])
            headers = base.headers(token)
            if row["kind"] == "reply":
                target = body["target"]
                result = base.result(await h.get(API+"comments", headers=headers, params={"part":"snippet",
                    "id":target["parent"], "textFormat":"plainText", "fields":"items(id,snippet(videoId,textDisplay))"}))
                current, = result["items"]
                require(current["id"]==target["parent"] and current["snippet"]["videoId"]==target["video"]
                        and current["snippet"]["textDisplay"]==target["text"])
                url = API+"comments"
                options = dict(params={"part":"snippet"},json={"snippet":{"parentId":target["parent"],"textOriginal":body["reply"]}})
            else:
                raw = video(row)
                meta = {"snippet":{"title":body["title"],"description":body["description"]},
                        "status":{"privacyStatus":body["visibility"],"selfDeclaredMadeForKids":body["kids"]=="yes",
                                  "containsSyntheticMedia":body["synthetic"]=="yes"}}
                boundary = secrets.token_hex(24)
                headers["Content-Type"] = "multipart/related; boundary="+boundary
                part = b"--"+boundary.encode()
                content = (part+b"\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"+json.dumps(meta).encode()+
                           b"\r\n"+part+b"\r\nContent-Type: video/mp4\r\n\r\n"+raw+b"\r\n"+part+b"--\r\n")
                url = "https://www.googleapis.com/upload/youtube/v3/videos"
                options = dict(params={"part":"snippet,status","uploadType":"multipart","notifySubscribers":"false"},content=content)
            require(eligible(t) and live(t))
            with tx() as c:
                account(c,t,row["ref"],True)
                require(c.execute("SELECT 1 FROM y_item WHERE id=? AND status='sending'",(item,)).fetchone())
            state = "unconfirmed"
            response = await h.post(url,headers=headers,**options)
            receipt = base.result(response)
            require(receipt.get("id"))
            body["receipt"] = receipt["id"]
            state = "accepted"
            if row["kind"]=="video":
                body["actual"] = receipt.get("status",{}).get("privacyStatus","unknown")
                if body["actual"] != body["visibility"]:
                    state = "check visibility"
    except Exception:
        pass  # Never log OAuth responses, request URLs, media or comment text.
    finally:
        with tx() as c:
            if c.execute("UPDATE y_item SET status=?,changed=?,media=NULL WHERE id=? AND t=? AND status='sending'",
                         (state,now(),item,t)).rowcount:
                if state in ("accepted","check visibility"):
                    c.execute("UPDATE y_item SET body=? WHERE id=?", (base.encode(t,"yt-item:"+item,body),item))
                log(c,t,state,item)


async def tick(eligible):
    with tx() as c:
        c.execute("DELETE FROM y_auth WHERE expires<=?",(now(),))
        c.execute("DELETE FROM y_event WHERE at<?",(now()-30*DAY,))
        c.execute("DELETE FROM y_item WHERE (status='draft' AND changed<?) OR (status NOT IN ('queued','sending') AND changed<?)",(now()-DAY,now()-7*DAY))
        c.execute("UPDATE y_item SET status='unconfirmed',media=NULL WHERE status='sending' AND changed<?",(now()-900,))
        c.execute("UPDATE y_item SET status='expired',media=NULL WHERE status='queued' AND max(due,changed)<?",(now()-900,))
        c.execute("UPDATE y_account SET inbox=NULL WHERE seen<?",(now()-DAY,))
        due = c.execute("SELECT t,id FROM y_item WHERE status='queued' AND due<=? ORDER BY due LIMIT 50",(now(),)).fetchall()
        accounts = c.execute("SELECT t,ref,monitor,next_poll,paused,secret FROM y_account").fetchall()
    for t,item in due:
        try:
            await dispatch(t,item,eligible)
        except Exception:
            logging.warning("YouTube dispatch unavailable")
    for a in accounts:
        t = a["t"]
        try:
            if secret(a)["verified"] < now()-28*DAY:
                await disconnect(t,a["ref"])
            elif not eligible(t) or not allowed(t):
                if not a["paused"]:
                    control(t,a["ref"],"pause")
            elif live(t) and a["monitor"] and not a["paused"] and a["next_poll"] <= now():
                await monitor(t,a["ref"],True)
        except Exception:
            logging.warning("YouTube connection check unavailable")


async def loop(eligible):
    while True:
        try:
            await tick(eligible)
        except Exception:
            logging.warning("YouTube worker unavailable")
        await asyncio.sleep(30)
