from fastapi.testclient import TestClient
from app import main, owner_console, commercial_growth

def test_owner_console_signed_link(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"owner.db"))
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    monkeypatch.setenv("COMMERCIAL_OWNER_CONSOLE_ENABLED","true")
    monkeypatch.setenv("AUTONOMY_OPS_SECRET","x"*48)
    monkeypatch.setenv("OWNER_DELIVERY_PROBE_TO","owner@example.invalid")
    sent=[]
    def fake_mail(*args):
        sent.append(args)
        return True
    monkeypatch.setattr(main,"send_mail",fake_mail)
    with TestClient(main.app) as client:
        page=client.get("/owner")
        assert page.status_code==200
        assert "no-store" in page.headers["cache-control"]
        assert "noindex" in page.headers["x-robots-tag"]
        assert "owner@example.invalid" not in page.text
        assert client.get("/internal/commercial/dashboard").status_code==403
        assert client.post("/owner/access",data={"email":"owner@example.invalid"}).status_code==403
        headers={"origin":"https://www.vayrai.com"}
        assert client.post("/owner/access",headers=headers,data={"email":"someone@example.invalid"}).status_code==200
        assert not sent
        assert client.post("/owner/access",headers=headers,data={"email":"owner@example.invalid"}).status_code==200
        assert len(sent)==1
        token=sent[0][2].split("#access=")[1].split()[0]
        assert owner_console.valid(token)
        r=client.get("/internal/commercial/dashboard",headers={"x-vayrai-dashboard-token":token})
        assert r.status_code==200
        assert r.json()["metrics"]["gross_receipts_usd"]==0
        assert client.get("/internal/intelligence/status",headers={"x-vayrai-autonomy-key":token}).status_code==403
        assert client.get("/internal/commercial/dashboard",headers={"x-vayrai-dashboard-token":token+"x"}).status_code==403
        assert client.post("/owner/access",headers=headers,data={"email":"owner@example.invalid"}).status_code==200
        assert len(sent)==1
        current=owner_console.time.time()
        monkeypatch.setattr(owner_console.time,"time",lambda:current+1201)
        assert not owner_console.valid(token)

def test_referrals_are_allowlisted():
    assert commercial_growth.referral_source("assessment")=="assessment"
    assert commercial_growth.referral_source("guide")=="guide"
    assert commercial_growth.referral_source("untrusted")==""
    assert commercial_growth.referral_source(None)==""
