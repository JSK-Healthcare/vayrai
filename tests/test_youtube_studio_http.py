"""Exercise the portal middleware and real HTML templates without contacting providers."""
import asyncio
import sqlite3
from contextlib import nullcontext

import httpx
from cryptography.fernet import Fernet

from app import main, youtube_publishing as studio


def test_youtube_portal(monkeypatch):
    conn=sqlite3.connect(":memory:",isolation_level=None)
    conn.row_factory=sqlite3.Row
    conn.execute("CREATE TABLE counters(key TEXT PRIMARY KEY,count INTEGER)")
    monkeypatch.setattr(main,"db",lambda:nullcontext(conn))
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(studio.base,"enabled",lambda:True)
    monkeypatch.setattr(studio.base,"store",lambda:nullcontext(conn))
    monkeypatch.setattr(studio.base.nexus_intelligence,"cipher",lambda:cipher)
    monkeypatch.setattr(main,"portal_tenant",lambda token:{"id":"workspace"})
    monkeypatch.setattr(main,"nexus_tenant",lambda token:{"id":"workspace"})
    monkeypatch.setattr(main,"yt_workspace_eligible",lambda t:True)
    monkeypatch.setattr(main,"database_backend",lambda:"postgres_commercial")
    monkeypatch.setenv("YOUTUBE_CLIENT_ID","123456789-example.apps.googleusercontent.com")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET","mock-private-credential")
    monkeypatch.setenv("YOUTUBE_STUDIO_MODE","approved")
    monkeypatch.setenv("YOUTUBE_STUDIO_SEND","false")
    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url=studio.base.ORIGIN) as h:
            data={"token":"fake"*10}
            denied=await h.post(studio.PATH,data=data,headers={"origin":"https://other.example"})
            assert denied.status_code==403
            h.headers["origin"]=studio.base.ORIGIN
            page=await h.post(studio.PATH,data=data)
            assert page.status_code==200 and "Connect with Google" in page.text
            assert "no-store" in page.headers["cache-control"]
            data["action"]="connect"
            missing=await h.post(studio.PATH,data=data)
            assert "accounts.google.com/o/oauth2" not in missing.text
            data["consent"]=studio.NOTICE
            consent=await h.post(studio.PATH,data=data)
            assert "accounts.google.com/o/oauth2" in consent.text and "youtube.force-ssl" in consent.text
            assert studio.COOKIE in consent.cookies
            assert data["token"] not in consent.text
            assert "mock-private-credential" not in consent.text
            notice=await h.get("/privacy")
            assert "Optional YouTube publishing" in notice.text and studio.NOTICE in notice.text
    try:
        asyncio.run(exercise())
    finally:
        conn.close()
