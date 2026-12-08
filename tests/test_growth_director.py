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
