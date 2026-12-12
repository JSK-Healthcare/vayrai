import asyncio
from datetime import timedelta
from fastapi.testclient import TestClient
from app import main, customer_success as cs, commercial_growth as cg

def test_assessment_funnel(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"conversion.db"))
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    monkeypatch.setenv("CUSTOMER_SUCCESS_ENABLED","true")
    headers={"origin":"https://www.vayrai.com"}
    with TestClient(main.app) as c:
        assert c.post("/assessment/completed",headers=headers).status_code==204
        with main.db() as db: assert cs.snapshot(db)["assessment_completed_30d"]==0
        c.cookies.set("va_analytics_consent","yes")
        assert c.post("/assessment/completed",headers={"origin":"https://not-vayrai.example"}).status_code==403
        assert c.post("/assessment/completed",headers=headers).status_code==204
        assert c.post("/assessment/completed",headers=headers).status_code==204
        response=c.get("/subscription?ref=assessment&goal=sales")
        assert response.status_code==200
        assert "Convert more enquiries" in response.text
        with main.db() as db:
            metrics=cs.snapshot(db)
            assert metrics["assessment_completed_30d"]==1
            assert metrics["assessment_checkout_views_30d"]==1
            assert metrics["checkout_view_rate"]==1
        assert c.post("/portal/first-step",data={"token":"invalid"}).status_code==403

def test_paid_customer_only_and_no_duplicate_reminders(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"retention.db"))
    monkeypatch.setenv("CUSTOMER_SUCCESS_ENABLED","true")
    monkeypatch.setenv("AUTONOMY_ENABLED","true")
    monkeypatch.setenv("AUTONOMY_KILL_SWITCH","false")
    sent=[]
    def fake_mail(*args):sent.append(args);return True
    now=cs.utc()
    with TestClient(main.app):
        with main.db() as c:
            for tid,state,paid,started in [("a","active",True,False),("b","pending",False,False),("c","cancelled",True,False),("d","active",True,True),("e","active",False,False)]:
                c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at) VALUES(?,?,?,?,?,?,?)",(tid,tid+"@example.invalid","Fixture","professional",state,(now+timedelta(days=25)).isoformat(),(now-timedelta(days=3)).isoformat()))
                if paid:c.execute("INSERT INTO payment_receipts(id,tenant_id,amount_cents,received_at) VALUES(?,?,?,?)",("pay-"+tid,tid,30000,(now-timedelta(days=3)).isoformat()))
                if started:cs.mark_started(c,tid)
        result=asyncio.run(cs.daily(main.db,fake_mail,main.SITE,cg.reserve_once))
        assert result["service_help_accepted"]==1
        assert len(sent)==1 and sent[0][0]=="a@example.invalid"
        assert asyncio.run(cs.daily(main.db,fake_mail,main.SITE,cg.reserve_once))["service_help_accepted"]==0
        with main.db() as c:
            metrics=cs.snapshot(c)
            assert metrics["active_verified_paid_accounts"]==2
            assert metrics["explicit_first_step_completed"]==1
