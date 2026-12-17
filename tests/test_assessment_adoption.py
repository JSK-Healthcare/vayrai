from app import daily_owner_report as owner, customer_success, growth
import sqlite3

def test_adoption(monkeypatch):
    monkeypatch.setenv("CUSTOMER_SUCCESS_ENABLED","false")
    assert "disabled" in owner.adoption(None)[0]
    monkeypatch.setenv("CUSTOMER_SUCCESS_ENABLED","true")
    with sqlite3.connect(":memory:") as c:
        c.executescript("""
        create table growth_events(event_name text,experiment text,actor_hash text,created_at text,unique(event_name,experiment,actor_hash));
        create table tenants(id text,status text,paused int,paid_until text);
        create table payment_receipts(tenant_id text);
        create table counters(key text);
        insert into tenants values('pilot','complimentary',0,null),('paid','active',0,'2999-01-01');
        insert into payment_receipts values('paid');
        """)
        assert "unknown" in owner.adoption(c)[0]
        a,b=growth.new_visitor(),growth.new_visitor()
        assert not customer_success.record(c,"assessment_checkout_view",a)
        for v in (a,b):assert customer_success.record(c,"assessment_completed",v)
        assert customer_success.record(c,"assessment_checkout_view",b)
        assert not customer_success.record(c,"assessment_checkout_view",b)
        assert "50.0%" in owner.adoption(c)[0]
        assert "0 confirmed" in owner.adoption(c)[1]
