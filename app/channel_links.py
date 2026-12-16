"""Opt-in channel connections. No jobs or messages are created."""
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
