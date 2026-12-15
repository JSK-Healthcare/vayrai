import io,json,zipfile,sqlite3,hashlib,base64,asyncio
from contextlib import contextmanager
import pytest,httpx
from PIL import Image
from app import creative_factory as cf,neural_media as nm,omni3_models as om,free_generation as fg,model_router

def test_actual_media_pack():
    p=cf.plan("Example Business","A practical guide to better customer enquiries","Business owners")
    data,m=cf.render(p)
    assert m["duration_seconds"]==6 and m["review_required"] and not m["external_publication"]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name,size in cf.SIZES.items():
            b=z.read(name+".png")
            with Image.open(io.BytesIO(b)) as im:assert im.size==size and im.format=="PNG"
            assert hashlib.sha256(b).hexdigest()==m["assets"][name+".png"]["sha256"]
        b=z.read("vertical-motion.mp4")
        assert b"ftyp" in b[:64] and len(b)>1024
        assert json.loads(z.read("manifest.json"))["image_background"]=="local graphics"
        assert z.read("motion-captions.vtt").startswith(b"WEBVTT")
        brief=json.loads(z.read("review-brief.json"));assert len(brief["scenes"])==3 and not brief["publish"]
        for name,record in m["assets"].items():assert hashlib.sha256(z.read(name)).hexdigest()==record["sha256"]

def test_private_plan_isolation():
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE studio_posts(id TEXT,tenant_id TEXT,topic TEXT,audience TEXT,state TEXT)")
    post="a"*32
    c.execute("INSERT INTO studio_posts VALUES(?,?,?,?,?)",(post,"a","A guide","Owners","draft"))
    assert cf.private_plan(c,{"id":"a","business":"Example"},post)["topic"]=="A guide"
    with pytest.raises(ValueError):cf.private_plan(c,{"id":"b","business":"Other"},post)
    with pytest.raises(ValueError):cf.private_plan(c,{"id":"a","business":"Example"},"../test")

def test_neural_image_approval_and_decode(monkeypatch):
    monkeypatch.delenv("CREATIVE_NEURAL_IMAGE_ENABLED",raising=False)
    assert not nm.ready()
    @contextmanager
    def db():raise AssertionError("No quota or network while disabled");yield None
    with pytest.raises(ValueError):asyncio.run(nm.generate(db))
    b=io.BytesIO();Image.new("RGB",(256,256)).save(b,format="PNG")
    im=nm.decode({"success":True,"result":{"image":base64.b64encode(b.getvalue()).decode()}})
    assert im.size==(256,256)
    with pytest.raises(ValueError):nm.decode({"success":True,"result":{"image":"bad"}})

def test_receipt_generation(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY","test-key")
    def provider(r):
        if r.url.path.endswith("/key"):return httpx.Response(200,json={"data":{"is_free_tier":True}})
        return httpx.Response(200,json={"id":"gen-test-1","model":"test-model","usage":{"cost":0},"choices":[{"finish_reason":"stop","message":{"content":json.dumps({k:"draft" for k in model_router.KEYS})}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as c:
            return await fg.generate(c,"marketing",{"channel":"website","topic":"free assessment"})
    r=asyncio.run(run())
    assert r["provider_generation_id"]=="gen-test-1" and r["reported_cost_usd"]=="0.00" and len(r["output_sha256"])==64

def test_summary_does_not_double_count_receipts():
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE growth_director_drafts(run_day TEXT,channel TEXT,headline TEXT,body TEXT,state TEXT)")
    output={"summary":"draft"};digest=hashlib.sha256(json.dumps(output,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    for i in range(3):
        rid="role"+str(i);result={"provider":"openrouter","output":output,"role_id":rid,"receipt":{"generation_id":"gen-test","reported_cost_usd":"0.00","output_sha256":digest}} if i<2 else {"provider":"openrouter","output":output}
        c.execute("INSERT INTO growth_director_drafts VALUES(?,?,?,?,?)",("2026-12-14","os_model3_"+rid,rid,json.dumps({"role_id":rid,"model_result":result}),"completed"))
    s=om.summary(c)
    assert s["model_powered_roles"]==3 and s["provider_receipt_roles"]==1 and s["legacy_or_missing_receipt_roles"]==2

def test_upgrade_preserves_local_pack_and_quota(monkeypatch,tmp_path):
    from app import brand_media,autonomy,commercial_growth
    from datetime import datetime,timezone
    d=datetime.now(timezone.utc).date().isoformat()
    directory=tmp_path/d;directory.mkdir()
    original=directory/"creative-pack.zip"
    with zipfile.ZipFile(original,"w") as z:z.writestr("manifest.json",json.dumps({"image_background":"local graphics"}))
    old=original.read_bytes();calls=[]
    monkeypatch.setattr(brand_media,"root",lambda:tmp_path)
    monkeypatch.setattr(nm,"ready",lambda:True)
    monkeypatch.setattr(cf,"enabled",lambda:True)
    monkeypatch.setattr(autonomy,"emergency_stopped",lambda c:False)
    monkeypatch.setattr(commercial_growth,"reserve_once",lambda c,k:True)
    @contextmanager
    def db():yield None
    async def image(db):
        calls.append("neural");return Image.new("RGB",(256,256))
    async def sleep(n):pass
    monkeypatch.setattr(nm,"generate",image)
    monkeypatch.setattr(asyncio,"sleep",sleep)
    monkeypatch.setattr(cf,"render",lambda p,b,s:(b"fixture archive",{"image_background":s}))
    asyncio.run(cf.verify_neural_upgrade(db))
    asyncio.run(cf.verify_neural_upgrade(db))
    assert calls==["neural"] and original.read_bytes()==old
    assert (directory/"neural-creative-pack.zip").read_bytes()==b"fixture archive"

def test_cloudflare_brand_only_route(monkeypatch):
    from app import omni3,omni3_execution
    for k,v in {"AI_ENABLED":"false","OMNI3_CF_BRAND_INFERENCE_ENABLED":"true","CREATIVE_CF_FREE_ONLY_CONFIRMED":"true","MODEL_CLOUDFLARE_TERMS_REVIEWED":"true","PRIVACY_TERMS_APPROVED":"true","NEXUS_DURABLE_STORAGE_VERIFIED":"true","NEXUS_PUBLIC_DEMO_ONLY":"false","CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_AI_TOKEN":"synthetic-token"}.items():
        monkeypatch.setenv(k,v)
    assert not model_router.gate()
    assert model_router.cloudflare_brand_ready()
    assert om.daily_cap()==15
    role=omni3.catalog()[0]
    facts={"role":role["id"],"role_name":role["name"],"department":role["department"],"assignment":role["action"],"evidence":"missing","risk":omni3_execution.risk(role)}
    calls=[]
    def provider(r):
        calls.append(r.url.host)
        assert r.url.host=="api.cloudflare.com"
        assert r.headers["Authorization"]=="Bearer synthetic-token"
        payload=json.loads(r.content)
        assert r.url.path.endswith("/ai/run/"+model_router.MODELS["cloudflare"].model) and payload["max_tokens"]==1000
        assert payload["response_format"]["type"]=="json_schema" and set(payload["response_format"]["json_schema"]["required"])==set(model_router.KEYS) and "tools" not in payload
        assert json.loads(payload["messages"][1]["content"])==facts
        return httpx.Response(200,json={"success":True,"result":{"id":"cf-test-receipt","response":{k:"Draft" for k in model_router.KEYS}}},headers={"cf-ray":"test-ABC"})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as c:
            with pytest.raises(ValueError):await model_router.cloudflare_brand_request({**facts,"private":"forbidden"},c)
            result=await model_router.cloudflare_brand_request(facts,c)
            assert result["provider_request_id"]=="cf-test-receipt"
            assert result["output"]["summary"]=="Draft"
            monkeypatch.setenv("CREATIVE_CF_FREE_ONLY_CONFIRMED","false")
            with pytest.raises(ValueError):await model_router.cloudflare_brand_request(facts,c)
    asyncio.run(run())
    assert calls==["api.cloudflare.com"] and om.daily_cap()==12

def test_cloudflare_probe_shares_quota_and_is_not_role_completion(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.execute("CREATE TABLE counters(key TEXT PRIMARY KEY,count INTEGER)")
    model_router.init(c)
    monkeypatch.setattr(om,"gate",lambda db:True)
    monkeypatch.setattr(model_router,"cloudflare_brand_ready",lambda:True)
    @contextmanager
    def db():yield c
    calls=[]
    async def generate(facts,client):
        calls.append(facts["role"])
        return {"output":{k:"Draft" for k in model_router.KEYS},"provider_request_id":"cf-probe-test","cost_basis":"Workers Free plan; no per-response monetary receipt"}
    monkeypatch.setattr(model_router,"cloudflare_brand_request",generate)
    async def run():
        r=await om.verify_cloudflare(db,object())
        assert r["status"]=="validated" and r["specialist_completion"] is False
        assert len(r["output_sha256"])==64
        assert (await om.verify_cloudflare(db,object()))["status"]=="already_observed_today"
    asyncio.run(run())
    assert len(calls)==1
    assert c.execute("SELECT attempts,successes FROM model_attempts WHERE provider='cloudflare'").fetchone()==(1,1)
