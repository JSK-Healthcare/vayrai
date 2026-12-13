"""Synthetic lifecycle tests; no provider calls, real billing or email."""
from datetime import timedelta
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from app import main, pilot_access

def test_paid_lifecycle_and_complimentary_isolation(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"lifecycle.db"))
    monkeypatch.setenv("VAYRAI_DATABASE_BACKEND","sqlite")
    monkeypatch.setenv("APP_ENV","test")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("BILLING_CHECKOUT_ENABLED","false")
    monkeypatch.setattr(main,"verify_paypal_event",AsyncMock(return_value=True))
    monkeypatch.setattr(main,"issue_portal_link",lambda _:True)
    main.init_db()
    with main.db() as c:
        for ident,status,sub in (("paid","pending","I-TEST"),(pilot_access.ID,"complimentary",None)):
            c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id,public_id) VALUES(?,?,?,?,?,?,?,?)",
                (ident,ident+"@example.invalid","Synthetic","professional",status,main.iso(),sub,"public-"+ident))
    client=TestClient(main.app)
    def event(kind,ident,resource,when=None):
        return client.post("/paypal/webhook",json={"id":ident,"create_time":(when or main.now()).isoformat(),"event_type":kind,"resource":resource})
    def row(ident="paid"):
        with main.db() as c:return dict(c.execute("SELECT * FROM tenants WHERE id=?",(ident,)).fetchone())
    def sale(ident,when=None):
        return event("PAYMENT.SALE.COMPLETED","event-"+ident,{"id":ident,"billing_agreement_id":"I-TEST","amount":{"total":"300.00","currency":"USD"}},when)
    assert event("BILLING.SUBSCRIPTION.ACTIVATED","activation",{"id":"I-TEST"}).status_code==200
    assert not main.service_enabled(row())
    assert sale("first").status_code==200
    assert main.service_enabled(row())
    first=row()["paid_until"]
    assert sale("first").json()["duplicate"]
    assert row()["paid_until"]==first
    assert event("BILLING.SUBSCRIPTION.PAYMENT.FAILED","failed",{"id":"I-TEST"}).status_code==200
    assert row()["status"]=="past_due" and not main.service_enabled(row())
    assert sale("retry").status_code==200
    assert row()["status"]=="active" and main.service_enabled(row())
    before=row()["paid_until"]
    assert sale("renewal",main.now()+timedelta(days=28)).status_code==200
    assert row()["paid_until"]>before
    assert event("BILLING.SUBSCRIPTION.CANCELLED","cancel",{"id":"I-TEST"}).status_code==200
    assert row()["status"]=="cancelled" and main.service_enabled(row())
    assert event("PAYMENT.SALE.REFUNDED","refund",{"id":"refund-id","sale_id":"renewal"}).status_code==200
    assert not main.service_enabled(row())
    assert event("BILLING.SUBSCRIPTION.SUSPENDED","unrelated",{"id":"I-OTHER","custom_id":pilot_access.ID}).status_code==200
    assert row(pilot_access.ID)["status"]=="complimentary" and row(pilot_access.ID)["subscription_id"] is None
    with main.db() as c:
        assert c.execute("SELECT COUNT(*) FROM payment_receipts WHERE tenant_id=?",(pilot_access.ID,)).fetchone()[0]==0
