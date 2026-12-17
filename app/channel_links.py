"""Opt-in channel connections and separately confirmed single-message delivery."""
import re
import httpx
from . import tenant_social as base

NAMES = ("Discord", "Telegram")


def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS channel_links(
        tenant TEXT NOT NULL, provider TEXT NOT NULL, destination TEXT NOT NULL,
        checked TEXT NOT NULL, sealed BLOB NOT NULL,
        PRIMARY KEY(tenant,provider))""")


def listing(tenant):
    if not tenant or not base.enabled():
        return {}
    with base.store() as c:
        schema(c)
        return {row["provider"]: dict(row) for row in c.execute(
            "SELECT provider,destination,checked FROM channel_links WHERE tenant=?", (tenant,))}


def remove(tenant, provider):
    with base.store() as c:
        schema(c)
        c.execute("DELETE FROM channel_links WHERE tenant=? AND provider=?", (tenant,provider))


async def verify(client, provider, credential, channel):
    if provider == "Discord":
        match = re.fullmatch(r"https://discord\.com/api/webhooks/([0-9]{15,22})/([A-Za-z0-9_-]{30,160})", credential)
        if not match:
            raise ValueError
        hook, secret = match.groups()
        response = await client.get(f"https://discord.com/api/v10/webhooks/{hook}/{secret}")
        response.raise_for_status()
        data = response.json()
        target = data.get("channel_id")
        if (data.get("type") != 1 or data.get("id") != hook or not data.get("guild_id")
                or not isinstance(target,str) or not re.fullmatch(r"[0-9]{15,22}",target)):
            raise ValueError
        return target
    if (provider != "Telegram" or not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{30,80}",credential)
            or not re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{4,31}|-100[0-9]{5,16}",channel)):
        raise ValueError

    async def read(method, **params):
        response = await client.post("https://api.telegram.org/bot"+credential+"/"+method,json=params)
        response.raise_for_status()
        data = response.json()
        if data.get("ok") is not True:
            raise ValueError
        return data["result"]

    bot = await read("getMe")
    if bot.get("is_bot") is not True or str(bot["id"]) != credential.split(":")[0]:
        raise ValueError
    chat = await read("getChat",chat_id=channel)
    if chat.get("type") != "channel" or not re.fullmatch(r"-100[0-9]{5,16}",str(chat["id"])):
        raise ValueError
    member = await read("getChatMember",chat_id=chat["id"],user_id=bot["id"])
    if (member["user"]["id"] != bot["id"] or member.get("status") != "administrator"
            or member.get("can_post_messages") is not True):
        raise ValueError
    return str(chat["id"])


async def connect(tenant, provider, credential, channel):
    if provider not in NAMES or not tenant or not base.enabled():
        raise ValueError
    async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
        target = await verify(client,provider,credential,channel)
    sealed = base.encode(tenant,"channel:"+provider+":"+target,{"credential":credential})
    with base.store() as c:
        schema(c)
        c.execute("INSERT INTO channel_links VALUES (?,?,?,?,?)",
                  (tenant,provider,target,base.stamp(),sealed))


async def send_once(tenant,provider,destination,text):
    """Explicit one-off publication. Never retry a request with an uncertain outcome."""
    if (provider not in NAMES or not base.enabled() or not text.strip()
            or len(text.encode("utf-16-le"))>3800 or not destination):
        raise ValueError
    with base.store() as c:
        schema(c)
        c.execute("""CREATE TABLE IF NOT EXISTS channel_receipts(
            tenant TEXT, provider TEXT, digest TEXT, started INTEGER,
            receipt TEXT, PRIMARY KEY(tenant,provider,digest))""")
        row=c.execute("SELECT sealed FROM channel_links WHERE tenant=? AND provider=? AND destination=?",
                      (tenant,provider,destination)).fetchone()
        if not row:
            raise ValueError
        credential=base.decode(tenant,"channel:"+provider+":"+destination,row[0])["credential"]
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as client:
        if await verify(client,provider,credential,destination)!=destination:
            raise ValueError
        digest=base.hashval(destination+":"+text.strip())
        with base.store() as c:
            with c:
                c.execute("BEGIN IMMEDIATE")
                c.execute("DELETE FROM channel_receipts WHERE started < strftime('%s','now')-86400")
                inserted=c.execute("""INSERT OR IGNORE INTO channel_receipts
                    SELECT tenant,provider,?,strftime('%s','now'),NULL FROM channel_links
                    WHERE tenant=? AND provider=? AND destination=? AND sealed=?""",
                    (digest,tenant,provider,destination,row[0])).rowcount
                if inserted!=1:
                    raise ValueError
        if provider=="Discord":
            url=credential.replace("discord.com/api/webhooks/","discord.com/api/v10/webhooks/")
            response=await client.post(url,params={"wait":"true"},
                                       json={"content":text,"allowed_mentions":{"parse":[]}})
            response.raise_for_status()
            data=response.json()
            if data["channel_id"]!=destination:
                raise ValueError
            receipt=data["id"]
        else:
            response=await client.post("https://api.telegram.org/bot"+credential+"/sendMessage",
                                       json={"chat_id":destination,"text":text,
                                             "link_preview_options":{"is_disabled":True}})
            response.raise_for_status()
            data=response.json()
            if data["ok"] is not True or str(data["result"]["chat"]["id"])!=destination:
                raise ValueError
            receipt=str(data["result"]["message_id"])
        if not re.fullmatch(r"[1-9][0-9]{0,24}",receipt):
            raise ValueError
        with base.store() as c:
            c.execute("UPDATE channel_receipts SET receipt=? WHERE tenant=? AND provider=? AND digest=?",
                      (receipt,tenant,provider,digest))
        return receipt
