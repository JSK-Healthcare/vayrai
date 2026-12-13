import asyncio,sqlite3,json,csv,io
from contextlib import contextmanager
from urllib.parse import urlsplit,parse_qs
import httpx
import pytest
from app import threads_identity as th,studio_export as se,content_studio as cs

def test_threads_oauth_isolation(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None);c.row_factory=sqlite3.Row
    @contextmanager
    def store():yield c
    from cryptography.fernet import Fernet
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(th.base,"store",store);monkeypatch.setattr(th.base,"enabled",lambda:True)
    monkeypatch.setattr(th.base,"encode",lambda t,k,d:cipher.encrypt(json.dumps([t,k,d]).encode()))
    def decode(t,k,b):
        tenant,kind,d=json.loads(cipher.decrypt(b));assert (tenant,kind)==(t,k);return d
    monkeypatch.setattr(th.base,"decode",decode)
    monkeypatch.setenv("THREADS_IDENTITY_APPROVED","true")
    monkeypatch.setenv("THREADS_APP_ID","123456789")
    monkeypatch.setenv("THREADS_APP_SECRET","test-secret-not-real-123456789")
    url,browser=th.start("a");q=parse_qs(urlsplit(url).query);state=q["state"][0]
    assert q["scope"]==["threads_basic"]
    with pytest.raises(ValueError):th.take(state,"x"*43)
    assert th.take(state,browser)=="a"
    with pytest.raises(ValueError):th.take(state,browser)
    def provider(r):
        if r.method=="POST":return httpx.Response(200,json={"access_token":"test-token-not-real-123456789","user_id":"123456"})
        assert r.method=="GET" and r.url.path=="/v1.0/me"
        return httpx.Response(200,json={"id":"123456","username":"example_business"})
    real=httpx.AsyncClient;monkeypatch.setattr(th.httpx,"AsyncClient",lambda **kw:real(transport=httpx.MockTransport(provider)))
    identity=asyncio.run(th.exchange("test-code"));th.save("a",identity)
    assert th.listing("a")[0]["username"]=="example_business" and th.listing("b")==[]
    assert b"test-token" not in c.execute("SELECT identity FROM threads_identity").fetchone()[0]
    th.remove("a");assert th.listing("a")==[]
    monkeypatch.setenv("THREADS_IDENTITY_APPROVED","false");assert not th.ready()

def test_private_pack_and_export():
    c=sqlite3.connect(":memory:",isolation_level=None);c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE tenants(id TEXT PRIMARY KEY)")
    cs.init(c)
    a={"id":"a","plan":"professional"};b={"id":"b","plan":"professional"}
    ident=cs.create(c,a,{"platform":"instagram","topic":"=1+1","audience":"Business owners","tone":"educational","facts":"Owner-supplied facts"})
    with pytest.raises(ValueError):se.local_pack(c,b,ident)
    se.local_pack(c,a,ident)
    pack=cs.listing(c,a)["posts"][0]["campaign"]
    assert set(cs.PLATFORMS).issubset(pack) and "Owner-supplied facts" not in str(pack)
    with pytest.raises(ValueError):se.local_pack(c,a,ident)
    assert len(list(csv.reader(io.StringIO(se.export_calendar(c,a)))))==1
    cs.transition(c,a,ident,"approve")
    rows=list(csv.reader(io.StringIO(se.export_calendar(c,a))))
    assert len(rows)==2 and rows[1][2]=="'=1+1"
    assert len(list(csv.reader(io.StringIO(se.export_calendar(c,b)))))==1

def test_basic_checks():
    p={"caption":"a"*501,"media_brief":"a","platform":"threads","state":"draft"}
    assert se.review(p)["checks"] and not se.review(p)["approved"]
    assert se.cell("  =cmd")=="'  =cmd"

def test_specialist_failover_is_bounded(monkeypatch):
    from types import SimpleNamespace
    from app import omni3_models as om
    @contextmanager
    def db():yield None
    models=[SimpleNamespace(provider=n,label=n) for n in ("one","two","three")]
    monkeypatch.setattr(om,"eligible_models",lambda:models)
    monkeypatch.setattr(om,"gate",lambda c:True)
    monkeypatch.setattr(om.omni3,"previous",lambda c:{"evidence":{}})
    monkeypatch.setattr(om.execution,"risk",lambda r:"low")
    monkeypatch.setattr(om.model_router,"facts_for",lambda *a:{})
    monkeypatch.setattr(om.model_router,"reserve",lambda *a,**kw:True)
    monkeypatch.setattr(om.model_router,"outcome",lambda *a:None)
    called=[]
    async def request(m,*a):
        called.append(m.provider)
        if len(called)==1:raise ValueError("fixture provider unavailable")
        return "validated fixture"
    monkeypatch.setattr(om.model_router,"request",request)
    role={"id":"a","name":"Test","department":"Test","action":"Draft","signal":"x"}
    result,reason=asyncio.run(om.infer(db,role,{"attempts":1}))
    assert result and reason=="validated" and len(called)==2 and len(set(called))==2
    called.clear()
    async def failure(m,*a):
        called.append(m.provider);raise ValueError("fixture unavailable")
    monkeypatch.setattr(om.model_router,"request",failure)
    result,reason=asyncio.run(om.infer(db,role,{"attempts":1}))
    assert result is None and len(called)==2
