import sqlite3
from cryptography.fernet import Fernet
from app import brand_pilot, workforce, autonomy

def configure(m):
    for k,v in {"VAYRAI_DATABASE_BACKEND":"postgres_pilot","APP_ENV":"production","NEXUS_PUBLIC_DEMO_ONLY":"true",
        "BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","AUTONOMY_KILL_SWITCH":"true",
        "PRODUCTION_PROBE_ENABLED":"true","BRAND_WORKFORCE_PILOT_ENABLED":"true",
        "NEXUS_DURABLE_STORAGE_VERIFIED":"true","NEXUS_MEMORY_KEY":Fernet.generate_key().decode(),
        "WORKFORCE_ENABLED":"false","SOCIAL_PUBLISH_ENABLED":"false"}.items():m.setenv(k,v)

def test_brand_pilot_uses_only_local_drafts(monkeypatch):
    configure(monkeypatch)
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.row_factory=sqlite3.Row
    workforce.init(c)
    c.execute("CREATE TABLE workforce_heartbeat(name TEXT PRIMARY KEY,observed_at TEXT NOT NULL)")
    c.execute("CREATE TABLE ops_state(name TEXT PRIMARY KEY,value TEXT NOT NULL,updated_at TEXT NOT NULL)")
    c.execute("INSERT INTO ops_state VALUES('emergency_stop','0','test')")
    for i in range(7):
        r=brand_pilot.tick(c)
        assert r["processed"] and r["completed_tasks"]==i+1 and r["external_actions"]==0
    r=brand_pilot.tick(c)
    assert not r["processed"] and r["state"]=="awaiting_review"
    assert c.execute("SELECT count(*) FROM workforce_missions").fetchone()[0]==1
    assert c.execute("SELECT scope FROM workforce_missions").fetchone()[0]=="brand"
    c.execute("UPDATE ops_state SET value='1'")
    assert not brand_pilot.tick(c)["enabled"]
    monkeypatch.setenv("SOCIAL_PUBLISH_ENABLED","true")
    assert not brand_pilot.enabled()
