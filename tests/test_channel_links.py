import asyncio, sqlite3
from contextlib import nullcontext
import httpx, pytest
from app import channel_links as links


def test_links(monkeypatch):
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.row_factory = sqlite3.Row
    monkeypatch.setattr(links.base, "store", lambda: nullcontext(db))
    monkeypatch.setattr(links.base, "enabled", lambda: True)
    monkeypatch.setattr(links.base, "encode", lambda *args: b"sealed")
    allow = False
    hook = "1"*18
    def transport(req):
        if req.url.host == "discord.com":
            assert req.method == "GET"
            return httpx.Response(200,json=dict(id=hook,type=1,channel_id="2"*18,guild_id="3"*18))
        assert req.url.host == "api.telegram.org"
        data = {"getMe":dict(id=123456,is_bot=True),
                "getChat":dict(id=-10012345678,type="channel"),
                "getChatMember":dict(status="administrator",user={"id":123456},can_post_messages=allow)}
        return httpx.Response(200,json=dict(ok=True,result=data[req.url.path.split("/")[-1]]))
    client = httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(transport),**kw))
    def connect(p,s):
        asyncio.run(links.connect("a",p,s,"@channel"))
    url = "https://discord.com/api/webhooks/"+hook+"/"+"x"*60
    with pytest.raises(ValueError):
        connect("Discord",url.replace("discord.com","example.com"))
    connect("Discord",url)
    with pytest.raises(ValueError):
        connect("Telegram","123456:"+"x"*35)
    assert set(links.listing("a")) == {"Discord"}
    allow = True
    connect("Telegram","123456:"+"x"*35)
    assert set(links.listing("a")) == {"Discord","Telegram"}
    assert "sealed" not in str(links.listing("a"))
    assert links.listing("b") == {}
    links.remove("b","Discord")
    assert "Discord" in links.listing("a")
    links.remove("a","Discord")
    assert "Discord" not in links.listing("a")
