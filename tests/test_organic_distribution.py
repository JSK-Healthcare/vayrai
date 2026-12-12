import asyncio
from fastapi.testclient import TestClient
from app import main,commercial_growth as cg

def test_newsletter_explicit_confirm_and_unsubscribe(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"newsletter.db"))
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    for k,v in {"COMMERCIAL_NEWSLETTER_ENABLED":"true","PRIVACY_TERMS_APPROVED":"true","VAYRAI_MARKETING_ADDRESS":"Confirmed business address","MARKETING_OPT_OUT_SECRET":"z"*48,"SMTP_HOST":"fake","SMTP_FROM":"fake@example.invalid","SMTP_USERNAME":"fake","SMTP_PASSWORD":"fake","GROWTH_DIRECTOR_ENABLED":"true","COMMERCIAL_GROWTH_ENABLED":"true","GROWTH_DIRECTOR_PAUSED":"false"}.items():monkeypatch.setenv(k,v)
    sent=[]
    def mail(*args):
        sent.append(args)
        return True
    monkeypatch.setattr(main,"send_mail",mail)
    headers={"origin":"https://www.vayrai.com"}
    with TestClient(main.app) as c:
        assert c.get("/newsletter").status_code==200
        assert c.post("/newsletter",headers=headers,data={"email":"buyer@example.invalid"}).status_code==400
        assert c.post("/newsletter",headers=headers,data={"email":"buyer@example.invalid","consent":"yes"}).status_code==200
        assert len(sent)==1
        token=sent[0][2].split("token=")[1].split()[0]
        assert c.get("/optin/confirm",params={"token":token}).status_code==200
        with main.db() as db:
            assert db.execute("SELECT status FROM marketing_contacts").fetchone()[0]=="pending"
        assert c.post("/newsletter/confirm",headers=headers,data={"token":token}).status_code==200
        outcome=asyncio.run(cg.daily(main.db,mail,main.SITE))
        assert outcome["opted_in_marketing_sent"]==1
        assert len(sent)==2
        optout=sent[1][2].split("token=")[1].split()[0]
        assert c.get("/optin/unsubscribe",params={"token":optout}).status_code==200
        with main.db() as db:
            assert db.execute("SELECT status FROM marketing_contacts").fetchone()[0]=="unsubscribed"
        assert asyncio.run(cg.daily(main.db,mail,main.SITE))["opted_in_marketing_sent"]==0
        assert len(sent)==2

def test_brand_generation_uses_verified_free_only(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"free-brand.db"))
    for k,v in {"GROWTH_DIRECTOR_ENABLED":"true","GROWTH_DIRECTOR_PAUSED":"false","COMMERCIAL_GROWTH_ENABLED":"true","COMMERCIAL_AI_DRAFTS_ENABLED":"true","COMMERCIAL_BRAND_FREE_AI_ENABLED":"true","MODEL_OPENROUTER_FREE_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true","OPENROUTER_API_KEY":"fixture"}.items():monkeypatch.setenv(k,v)
    async def fake(client,task,facts):
        assert task=="marketing"
        assert facts=={"channel":"linkedin","topic":"free assessment"}
        return {"result":"passed_zero_cost_structured_output","draft":{"summary":"Test draft"}}
    monkeypatch.setattr(cg.free_generation,"generate",fake)
    with TestClient(main.app):
        r=asyncio.run(cg.daily(main.db,lambda *a:False,"https://www.vayrai.com"))
        assert r["ai_draft_created"]
        assert r["ai_draft_status"]=="generated"
        assert not asyncio.run(cg.daily(main.db,lambda *a:False,"https://www.vayrai.com"))["ai_draft_created"]
