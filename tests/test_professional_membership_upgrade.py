import json,sqlite3
from app import pilot_access,omni2,branded_mail

def test_permanent_existing_account(monkeypatch):
    monkeypatch.setattr(pilot_access,"enabled",lambda:True)
    monkeypatch.setattr(pilot_access,"client_email",lambda:"test@example.com")
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.executescript("CREATE TABLE tenants(id TEXT PRIMARY KEY,email TEXT,business TEXT,plan TEXT,status TEXT,paused INT,subscription_id TEXT,paid_until TEXT,checkout_consent TEXT);CREATE TABLE payment_receipts(tenant_id TEXT);")
    a={"entitlement":pilot_access.PURPOSE,"charge_usd":"0.00","automatic_renewal":False,"recurring_consent":False,"access_expires_at":"2026-01-01T00:00:00+00:00"}
    c.execute("INSERT INTO tenants VALUES(?,?,?,?,?,?,?,?,?)",(pilot_access.ID,"test@example.com","JSK Healthcare","professional","complimentary",0,None,None,json.dumps(a)))
    assert pilot_access.upgrade_permanent(c)
    assert pilot_access.eligible(c,pilot_access.ID)
    assert pilot_access.upgrade_permanent(c)
    a=json.loads(c.execute("SELECT checkout_consent FROM tenants").fetchone()[0])
    assert a["permanent_access"] is True and a["access_expires_at"] is None
    assert not pilot_access.eligible(c,"another")
    c.execute("UPDATE tenants SET paused=1")
    assert not pilot_access.upgrade_permanent(c)
    assert not pilot_access.eligible(c,pilot_access.ID)

def test_quota_increment_and_brand_attachment():
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.execute("CREATE TABLE counters(key TEXT PRIMARY KEY,count INT)")
    assert omni2.quota(c,1) and omni2.quota(c,2)
    assert c.execute("SELECT count FROM counters").fetchone()[0]==3
    assert branded_mail.self_check()
    msg=branded_mail.build("support@example.com","owner@example.com","Recovery","Encrypted test archive")
    msg.add_attachment(b"test",maintype="application",subtype="octet-stream",filename="test.fernet")
    assert msg.get_body(preferencelist=("html",)) is not None
    assert any(p.get_content_type()=="image/png" for p in msg.walk())
    assert any(p.get_filename()=="test.fernet" for p in msg.iter_attachments())
