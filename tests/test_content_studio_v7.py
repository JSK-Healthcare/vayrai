"""Subscription Content Studio: tenant isolation, quota, consent and review tests."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import tempfile
import pytest
from fastapi.testclient import TestClient
from app import content_studio as studio
from app import main

@contextmanager
def client_db():
    with tempfile.TemporaryDirectory(prefix="vayrai-studio-") as folder:
        with patch.object(main,"DATABASE",folder+"/studio.db"):
            with TestClient(main.app) as client:
                yield client

def tenant(tid="tenant1",plan="starter"):
    return {"id":tid,"plan":plan,"business":"Example Studio"}

def seed_tenant(conn,t):
    conn.execute("INSERT INTO tenants(id,email,business,plan,created_at) VALUES(?,?,?,?,?)",
                 (t["id"],t["id"]+"@example.org",t["business"],t["plan"],main.iso()))

def draft(p="instagram"):
    return {"platform":p,"topic":"Better enquiry handling",
            "audience":"Independent business owners","tone":"educational",
            "facts":"We offer online enquiry forms"}

def test_public_showcase_and_private_authentication():
    with client_db() as client:
        page=client.get("/content-studio")
        assert page.status_code==200
        assert "Content Studio" in page.text
        assert client.get("/portal/studio").status_code==403

def test_tenant_isolation_and_review_states():
    with client_db():
        a=tenant()
        b=tenant("tenant2","growth")
        with main.db() as c:
            seed_tenant(c,a)
            seed_tenant(c,b)
            post_id=studio.create(c,a,draft("linkedin"))
            assert studio.listing(c,a)["quota"]["used"]==1
            assert studio.listing(c,b)["quota"]["used"]==0
            with pytest.raises(ValueError):
                studio.transition(c,b,post_id,"approve")
            assert studio.transition(c,a,post_id,"approve")=="approved"
            with pytest.raises(ValueError):
                studio.transition(c,a,post_id,"approve")
            when=(datetime.now(timezone.utc)+timedelta(days=3)).isoformat()
            assert studio.transition(c,a,post_id,"schedule",when)=="calendar_planned"
            assert studio.listing(c,a)["posts"][0]["state"]=="calendar_planned"
            assert studio.transition(c,a,post_id,"revert")=="draft"
            logs=c.execute("SELECT COUNT(*) FROM studio_audit WHERE post_id=?",(post_id,)).fetchone()[0]
            assert logs==4

def test_unlimited_editorial_drafts_still_validate_input_and_plan():
    with client_db():
        with main.db() as c:
            seed_tenant(c,tenant())
            for item in [dict(draft(),platform="unknown"),dict(draft(),tone="noisy"),
                         dict(draft(),topic=""),dict(draft(),facts="x"*450)]:
                with pytest.raises(ValueError):studio.create(c,tenant(),item)
            # Editorial drafts are unlimited. Paid AI and mission limits are separate.
            for _ in range(13):studio.create(c,tenant(),draft())
            assert studio.listing(c,tenant())["quota"]=={"used":13,"limit":None,"remaining":None}
            with pytest.raises(ValueError):studio.create(c,tenant(plan="unsupported"),draft())
            assert studio.listing(c,tenant())["quota"]["used"]==13

def test_full_portal_workflow_and_disable_ai_by_default():
    with client_db() as client:
        token="secure-test-token-"+"x"*32
        t=tenant()
        with main.db() as c:
            expiry=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
            paid=(datetime.now(timezone.utc)+timedelta(days=30)).isoformat()
            c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at,portal_token_hash,portal_token_expires_at) VALUES(?,?,?,?,?,?,?,?,?)",
                      (t["id"],"owner@example.org",t["business"],t["plan"],"active",paid,main.iso(),main.digest_token(token),expiry))
        page=client.get("/portal/studio",params={"token":token})
        assert page.status_code==200
        assert "Create draft" in page.text
        result=client.post("/portal/studio/draft",data={**draft(),"token":token},follow_redirects=False)
        assert result.status_code==303,result.text
        with main.db() as c:
            row=c.execute("SELECT * FROM studio_posts WHERE tenant_id=?",(t["id"],)).fetchone()
            assert row is not None
            identifier=row["id"]
        with patch.dict("os.environ",{"AI_CONTENT_ENABLED":"false","AI_ENABLED":"false"},clear=False):
            ai=client.post("/portal/studio/ai",data={"token":token,"post_id":identifier,"consent":"yes"})
            assert ai.status_code==409
        approve=client.post("/portal/studio/review",data={"token":token,"post_id":identifier,"action":"approve"},
                            follow_redirects=False)
        assert approve.status_code==303
        with main.db() as c:
            assert c.execute("SELECT state FROM studio_posts WHERE id=?",(identifier,)).fetchone()["state"]=="approved"

def test_no_actual_publishing_or_paid_spend():
    assert not hasattr(studio,"publish")
    assert not hasattr(studio,"send")
    assert "calendar_planned" in studio.transition.__code__.co_consts
