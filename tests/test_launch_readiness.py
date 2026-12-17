from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock
from urllib.parse import urlsplit, parse_qs
import sqlite3
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from app import main, workforce, launch_readiness
from scripts.backup_database import backup

def test_launch_report_does_not_claim_operational_readiness(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"launch.db"))
    monkeypatch.setenv("AUTONOMY_OPS_SECRET","x"*40)
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    with TestClient(main.app) as c:
        assert c.get("/internal/launch/readiness").status_code==403
        r=c.get("/internal/launch/readiness",headers={"x-vayrai-autonomy-key":"x"*40})
        assert r.status_code==200
        d=r.json()
        assert not d["commercial_readiness_verified"]
        assert not d["checks"]["worker_heartbeat_verified"]
        assert "x"*40 not in r.text
        monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
        assert c.get("/internal/launch/readiness",headers={"x-vayrai-autonomy-key":"x"*40}).status_code==403

def test_backup_snapshot_and_restore_rehearsal(tmp_path):
    source=tmp_path/"source.db"
    target=tmp_path/"copy.db"
    with sqlite3.connect(source) as c:
        c.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, name TEXT)")
        c.execute("INSERT INTO sample VALUES(1,'synthetic')")
    assert backup(source,target)
    with sqlite3.connect(target) as c:
        assert c.execute("SELECT name FROM sample").fetchone()==("synthetic",)
    import pytest
    with pytest.raises(FileExistsError):backup(source,target)

def test_verified_payment_to_first_mission_with_mocked_provider_and_email(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"journey.db"))
    monkeypatch.setattr(main,"PP_MODE","sandbox")
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("AUTONOMY_OPS_SECRET","x"*40)
    for k in ("WORKFORCE_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","NEXUS_KNOWLEDGE_ENABLED","AUTONOMY_ENABLED"):
        monkeypatch.setenv(k,"true")
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())
    monkeypatch.setenv("AUTONOMY_KILL_SWITCH","false")
    monkeypatch.setattr(main,"verify_paypal_event",AsyncMock(return_value=True))
    deliveries=[]
    def send(email,subject,body):
        deliveries.append((email,body))
        return True
    monkeypatch.setattr(main,"send_mail",send)
    with TestClient(main.app) as c:
        with main.db() as db:
            db.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id) VALUES(?,?,?,?,?,?,?)",("t1","test@example.com","Test company","professional","pending",main.iso(),"I-TEST"))
        base={"create_time":main.iso(),"event_type":"PAYMENT.SALE.COMPLETED","resource":{"id":"SALE-TEST","billing_agreement_id":"I-TEST","amount":{"total":"300.00","currency":"USD"}}}
        under=dict(base,id="wrong-amount",resource={**base["resource"],"amount":{"total":"299.99","currency":"USD"}})
        assert c.post("/paypal/webhook",json=under).status_code==200
        assert not deliveries
        assert c.get("/checkout-return").status_code==200
        assert not deliveries
        assert c.post("/paypal/webhook",json=dict(base,id="event-one")).status_code==200
        assert len(deliveries)==1
        # Read the actual first-party link independently of greeting and spacing.
        links=[urlsplit(v) for v in deliveries[0][1].split() if "/portal?token=" in v]
        assert len(links)==1 and deliveries[0][0]=="test@example.com"
        link=links[0]
        assert (link.scheme,link.netloc,link.path)==("https","www.vayrai.com","/portal")
        query=parse_qs(link.query)
        assert set(query)=={"token"} and len(query["token"])==1
        token=query["token"][0]
        assert len(token)>=32
        assert c.get("/portal/workforce",params={"token":token}).status_code==200
        assert c.post("/portal/workforce/action",data={"token":token,"action":"create","industry":"services","objective":"growth","channel":"website"},follow_redirects=False).status_code==303
        for i in range(7):
            assert c.post("/internal/workforce/tick",headers={"x-vayrai-autonomy-key":"x"*40}).json()["processed"]
        with main.db() as db:
            m=workforce.listing(db,"tenant:t1")[0]
            assert m["mission"]["state"]=="awaiting_review"
            assert m["mission"]["external_actions"]==0
        assert c.get("/portal/workforce/export",params={"token":token,"ident":m["id"]}).status_code==200
        assert c.post("/paypal/webhook",json=dict(base,id="different-delivery-same-sale")).status_code==200
        with main.db() as db:
            assert db.execute("SELECT COUNT(*) FROM payment_receipts").fetchone()[0]==1
        assert len(deliveries)==1
        cancelled={"id":"cancel-event","event_type":"BILLING.SUBSCRIPTION.CANCELLED","resource":{"id":"I-TEST"}}
        assert c.post("/paypal/webhook",json=cancelled).status_code==200
        # Cancellation preserves access through the paid-through date.
        assert c.get("/portal/workforce",params={"token":token}).status_code==200
        with main.db() as db:
            db.execute("UPDATE tenants SET paid_until=? WHERE id='t1'", ((main.now()-timedelta(days=1)).isoformat(),))
        assert c.get("/portal/workforce",params={"token":token}).status_code==403

def test_failed_email_clears_undelivered_token(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"mail.db"))
    main.init_db()
    with main.db() as c:
        c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at) VALUES(?,?,?,?,?,?)",("t","t@example.com","Sample","professional","active",main.iso()))
    monkeypatch.setattr(main,"send_mail",lambda *args:False)
    assert not main.issue_portal_link("t")
    with main.db() as c:
        assert c.execute("SELECT portal_token_hash FROM tenants WHERE id='t'").fetchone()[0] is None
