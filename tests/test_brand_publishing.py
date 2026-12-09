import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app import publishing

def test_brand_publish_lifecycle(tmp_path, monkeypatch):
    key="w"*40
    ops="o"*40
    monkeypatch.setenv("PUBLISH_WORKER_SECRET",key)
    monkeypatch.setenv("VAYRAI_LINKEDIN_ORG","urn:li:organization:123")
    monkeypatch.setenv("SOCIAL_PUBLISH_ENABLED","false")
    @contextmanager
    def db():
        c=sqlite3.connect(tmp_path/"test.db",isolation_level=None)
        c.row_factory=sqlite3.Row
        try: yield c
        finally: c.close()
    class Autonomy:
        enabled=staticmethod(lambda:True)
        emergency_stopped=staticmethod(lambda c:False)
    def require_operator(request):
        if request.headers.get("x-vayrai-autonomy-key")!=ops:
            raise HTTPException(403)
    app=FastAPI()
    publishing.install(app,db,require_operator,Autonomy)
    c=TestClient(app)
    root="/internal/brand-publishing"
    op={"x-vayrai-autonomy-key":ops}
    worker={"x-vayrai-publish-worker":key}
    data={"platform":"linkedin","caption":"Approved brand update","scheduled_for":
          (datetime.now(timezone.utc)-timedelta(seconds=5)).isoformat(),
          "approve_exact_public_post":True}
    assert c.post(root+"/queue",json=data,headers=worker).status_code==403
    assert c.post(root+"/queue",json={**data,"approve_exact_public_post":False},headers=op).status_code==422
    first=c.post(root+"/queue",json=data,headers=op)
    assert first.status_code==201
    job_id=first.json()["id"]
    assert c.post(root+"/queue",json=data,headers=op).json()["id"]==job_id
    assert c.post(root+"/claim",headers=op).status_code==403
    assert c.post(root+"/claim",headers=worker).status_code==409
    monkeypatch.setenv("SOCIAL_PUBLISH_ENABLED","true")
    monkeypatch.setenv("NEXUS_DURABLE_STORAGE_VERIFIED","false")
    assert c.post(root+"/claim",headers=worker).status_code==409
    monkeypatch.setenv("NEXUS_DURABLE_STORAGE_VERIFIED","true")
    job=c.post(root+"/claim",headers=worker).json()["job"]
    assert job["id"]==job_id and job["target"]=="urn:li:organization:123"
    assert c.post(root+"/claim",headers=worker).json()["job"] is None
    endpoint=root+"/jobs/"+job_id+"/result"
    assert c.post(endpoint,headers=worker,json={"lease":"x"*40,"state":"published","receipt":"urn:li:share:123"}).status_code==409
    assert c.post(endpoint,headers=worker,json={"lease":job["lease"],"state":"published","receipt":""}).status_code==422
    assert c.post(endpoint,headers=worker,json={"lease":job["lease"],"state":"published","receipt":"urn:li:share:123"}).status_code==200
    assert c.get(root+"/jobs",headers=op).json()["jobs"][0]["state"]=="published"
    assert c.post(root+"/jobs/"+job_id+"/cancel",headers=op).status_code==409
    second=c.post(root+"/queue",json={**data,"caption":"Cancel this"},headers=op).json()["id"]
    assert c.post(root+"/jobs/"+second+"/cancel",headers=op).status_code==200
    assert c.post(root+"/claim",headers=worker).json()["job"] is None


def test_growth_director_draft_requires_exact_operator_approval(tmp_path,monkeypatch):
    secret="z"*40
    monkeypatch.setenv("VAYRAI_LINKEDIN_ORG","urn:li:organization:98765")
    monkeypatch.setenv("SOCIAL_PUBLISH_ENABLED","false")
    from app import publishing
    @contextmanager
    def database():
        conn=sqlite3.connect(tmp_path/"growth-publishing.db",isolation_level=None)
        conn.row_factory=sqlite3.Row
        try:yield conn
        finally:conn.close()
    with database() as conn:
        conn.execute("CREATE TABLE growth_director_drafts(id TEXT PRIMARY KEY,channel TEXT NOT NULL,state TEXT NOT NULL)")
        conn.execute("INSERT INTO growth_director_drafts VALUES ('2026-12-08:linkedin','linkedin','awaiting_review')")
    class Autonomy:
        enabled=staticmethod(lambda:True)
        emergency_stopped=staticmethod(lambda c:False)
    def operator(request):
        if request.headers.get("x-vayrai-autonomy-key") != secret:
            raise HTTPException(403)
    app=FastAPI()
    publishing.install(app,database,operator,Autonomy)
    c=TestClient(app)
    data={"source_draft_id":"2026-12-08:linkedin","platform":"linkedin",
          "caption":"A reviewed educational post from VAYRAI. Learn more at https://vayrai.com/assessment",
          "scheduled_for":datetime.now(timezone.utc).isoformat(),
          "approve_exact_public_post":True}
    route="/internal/growth-director/distribution/queue"
    assert c.post(route,json=data).status_code==403
    headers={"x-vayrai-autonomy-key":secret}
    assert c.post(route,json={**data,"approve_exact_public_post":False},headers=headers).status_code==422
    assert c.post(route,json={**data,"source_draft_id":"2026-12-08:missing"},headers=headers).status_code==404
    posted=c.post(route,json=data,headers=headers)
    assert posted.status_code==201
    assert posted.json()["note"].startswith("Approved job queued")
    assert c.post(route,json=data,headers=headers).json()["duplicate"] is True
    assert c.get("/internal/brand-publishing/jobs",headers=headers).json()["jobs"][0]["state"]=="queued"
