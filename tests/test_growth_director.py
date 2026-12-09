"""Growth Director fails closed on outreach/spend while demonstrating real drafts."""
import sqlite3
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app import growth_director as gd, main


def test_daily_cycle_is_idempotent_and_never_sends(monkeypatch, tmp_path):
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_PAUSED","false")
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"director.db"))
    with TestClient(main.app) as c:
        page=c.get("/growth-director")
        assert page.status_code==200
        assert "Growth Director" in page.text
        assert "External marketing actions" in page.text
        api=c.get("/api/growth-director").json()
        assert api["mode"]=="draft_only"
        assert api["outbound_actions"]==0
        assert api["drafts"]==5
        assert api["agents"]==8
        with main.db() as con:
            first=gd.cycle(con)
            assert first["generated"] is False
            assert con.execute("SELECT COUNT(*) FROM growth_director_cycles").fetchone()[0]==1
            assert con.execute("SELECT COUNT(*) FROM growth_director_drafts").fetchone()[0]==5
            assert con.execute("SELECT COUNT(*) FROM growth_director_drafts WHERE state!='awaiting_review'").fetchone()[0]==0
            assert con.execute("SELECT COUNT(*) FROM growth_director_cycles WHERE outbound_actions!=0").fetchone()[0]==0


def test_disabled_and_paused_states_are_fail_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"paused.db"))
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","false")
    with TestClient(main.app) as c:
        assert c.get("/api/growth-director").json()["status"]=="not_running"
        with main.db() as con:
            assert gd.cycle(con)["generated"] is False
            assert con.execute("SELECT COUNT(*) FROM growth_director_cycles").fetchone()[0]==0
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_PAUSED","true")
    with main.db() as con:
        assert gd.cycle(con)["active"] is False


def test_cycle_does_not_fabricate_results(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"empty.db"))
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_PAUSED","false")
    with TestClient(main.app):
        with main.db() as con:
            snapshot=gd.snapshot(con)
            assert snapshot["metrics"]["recorded_audit_requests"]==0
            assert snapshot["metrics"]["recorded_paying_accounts"]==0
            assert snapshot["metrics"]["verified_receipts_gross_usd"]==0
            assert all("awaiting_review"==d["state"] for d in snapshot["drafts"])


def test_owned_site_publication_is_real_but_separate_from_social(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"site-publication.db"))
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_PAUSED","false")
    monkeypatch.setenv("GROWTH_DIRECTOR_SITE_PUBLISH_ENABLED","true")
    monkeypatch.setenv("SOCIAL_PUBLISH_ENABLED","false")
    with TestClient(main.app) as c:
        status=c.get("/api/growth-director/distribution").json()
        assert status["website"]["enabled"] is True
        assert status["website"]["articles"] == 1
        assert status["social"]["queue_enabled"] is False
        assert status["unsolicited_messages"] == 0
        assert status["outbound_spend_usd"] == 0
        index=c.get("/growth-director/insights")
        assert index.status_code==200
        assert "Published educational insights" in index.text
        day=datetime.now(timezone.utc).date().isoformat()
        article=c.get("/growth-director/insights/"+day)
        assert article.status_code==200
        assert "Draft only" not in article.text
        assert "Share on LinkedIn" in article.text
        assert "Share on Facebook" in article.text
        assert "Share on X" in article.text
        assert "linkedin.com/sharing/share-offsite/" in article.text
        assert "preliminary business assessment" in article.text
        assert c.get("/growth-director/insights/2020-01-01").status_code==404
        assert c.get("/growth-director").status_code==200


def test_public_insights_fail_closed_without_site_permission(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"closed-publication.db"))
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_SITE_PUBLISH_ENABLED","false")
    with TestClient(main.app) as c:
        assert c.get("/api/growth-director/distribution").json()["website"]["articles"] == 0
        assert c.get("/growth-director/insights/"+datetime.now(timezone.utc).date().isoformat()).status_code==404
