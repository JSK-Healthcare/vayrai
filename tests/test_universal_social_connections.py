import asyncio,sqlite3
from contextlib import contextmanager
import httpx
import pytest
from app import social_connections as sc

def test_all_networks_and_honest_status(monkeypatch):
    monkeypatch.setattr(sc.base,"configured",lambda:False)
    monkeypatch.setattr(sc.extra,"li_ready",lambda:False)
    monkeypatch.setattr(sc.extra,"bsky_ready",lambda:True)
    rows=sc.catalog({"accounts":[]},{"accounts":[]},[])
    assert len(rows)==16
    by={r["name"]:r for r in rows}
    assert by["Bluesky"]["ready"] and by["Bluesky"]["connected"]==0
    assert not by["Instagram"]["ready"] and not by["TikTok"]["implemented"]
    assert all(r["requirement"] for r in rows)

def test_instagram_identity_isolation(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE accounts(tenant TEXT,page TEXT,token BLOB,status TEXT)")
    c.execute("INSERT INTO accounts VALUES(?,?,?,?)",("a","123456",b"encrypted","connected"))
    @contextmanager
    def store():yield c
    monkeypatch.setattr(sc.base,"store",store)
    monkeypatch.setattr(sc.base,"configured",lambda:True)
    monkeypatch.setattr(sc.base,"decode",lambda t,k,b: "token" if k.startswith("facebook:") else {"id":"789012","username":"testbusiness"})
    monkeypatch.setattr(sc.base,"encode",lambda *a:b"identity")
    monkeypatch.setattr(sc.base,"api",lambda path:"https://graph.facebook.com/v99.0/"+path)
    monkeypatch.setattr(sc.base,"proof",lambda token:"proof")
    def transport(req):
        assert req.method=="GET"
        if req.url.path.endswith("/123456"):
            return httpx.Response(200,json={"id":"123456","instagram_business_account":{"id":"789012"}})
        return httpx.Response(200,json={"id":"789012","username":"testbusiness"})
    real=httpx.AsyncClient
    monkeypatch.setattr(sc.httpx,"AsyncClient",lambda **kw:real(transport=httpx.MockTransport(transport)))
    asyncio.run(sc.verify_instagram("a","123456"))
    assert sc.instagram_records("a")[0]["username"]=="testbusiness"
    assert sc.instagram_records("b")==[]
    with pytest.raises(ValueError):asyncio.run(sc.verify_instagram("b","123456"))
    c.execute("UPDATE accounts SET token=?",(b"newtoken",))
    assert sc.instagram_records("a")==[]
    c.execute("DELETE FROM accounts")
    assert sc.instagram_records("a")==[]
