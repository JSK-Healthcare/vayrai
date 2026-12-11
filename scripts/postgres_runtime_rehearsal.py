"""Live PostgreSQL staging rehearsal, no live money, email or provider calls.
All synthetic writes are rolled back using an outer PostgreSQL transaction.
Nested module transactions are represented as savepoints; this does not test
cross-session concurrency or actual worker deployments.
"""
import os
import uuid
from contextlib import contextmanager
from datetime import timedelta
from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.postgres_stage import connect, Connection, Result, LOCK_ID

class RehearsalConnection(Connection):
    def execute(self, statement, params=()):
        command=statement.strip().upper()
        if command=="BEGIN IMMEDIATE":
            return Result(self.raw.execute("SAVEPOINT module_transaction"))
        if command=="COMMIT":
            return Result(self.raw.execute("RELEASE SAVEPOINT module_transaction"))
        if command=="ROLLBACK":
            self.raw.execute("ROLLBACK TO SAVEPOINT module_transaction")
            return Result(self.raw.execute("RELEASE SAVEPOINT module_transaction"))
        return super().execute(statement,params)

def require(ok,label):
    if not ok:
        raise RuntimeError(label)
    print(label+": True",flush=True)

def run():
    # Process-local settings only. Never change Render environment variables.
    os.environ.update(VAYRAI_DATABASE_BACKEND="postgres_stage",APP_ENV="staging",
        NEXUS_PUBLIC_DEMO_ONLY="true",BILLING_CHECKOUT_ENABLED="false",
        AUTONOMY_ENABLED="false",AUTONOMY_KILL_SWITCH="true",POSTHOG_ENABLED="false",
        PAYPAL_LIVE_BUTTON_ENABLED="false",PAYPAL_MODE="sandbox")
    from app import main, nexus_intelligence as n, workforce as w, growth
    with TestClient(main.app) as client:
        h=client.get("/health").json()
        require(h["database_backend"]=="postgres_stage" and not h["live_payment_enabled"],"PostgreSQL application backend")
        for path in ("/","/subscription","/growth-director","/api/growth-director","/growth-director/insights"):
            require(client.get(path).status_code==200,"Application route "+path)
        require(client.post("/subscribe").status_code==403,"Public checkout blocked")
    os.environ.update(NEXUS_PUBLIC_DEMO_ONLY="false",NEXUS_KNOWLEDGE_ENABLED="true",
        NEXUS_DURABLE_STORAGE_VERIFIED="true",NEXUS_MEMORY_KEY=Fernet.generate_key().decode(),
        WORKFORCE_ENABLED="true",AUTONOMY_ENABLED="true",AUTONOMY_KILL_SWITCH="false",
        WORKFORCE_BRAND_ENABLED="false")
    raw=connect()
    try:
        raw.execute("BEGIN")
        raw.execute("SELECT pg_advisory_xact_lock(%s)",(LOCK_ID,))
        # Isolated staging only; never claim a customer's actual queued job.
        for table in ("tenants","workforce_missions","payment_receipts","nexus_knowledge"):
            if raw.execute("SELECT count(*) FROM "+table).fetchone()[0]:
                raise RuntimeError("Staging synthetic test requires empty customer tables")
        c=RehearsalConnection(raw)
        a,b=uuid.uuid4().hex,uuid.uuid4().hex
        token=uuid.uuid4().hex+uuid.uuid4().hex
        expiry=(main.now()+timedelta(days=1)).isoformat()
        paid=(main.now()+timedelta(days=30)).isoformat()
        for ident in (a,b):
            c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,paid_until,portal_token_hash,portal_token_expires_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (ident,"synthetic@example.invalid","Synthetic","professional","active",main.iso(),paid,main.digest_token(token) if ident==a else None,expiry))
        @contextmanager
        def isolated_db():
            yield c
        original=main.db
        try:
            main.db=isolated_db
            require(main.portal_tenant(token)["id"]==a,"Portal token lookup")
            require(main.service_enabled(main.portal_tenant(token)),"Paid account entitlement")
            c.execute("UPDATE tenants SET portal_token_expires_at=? WHERE id=?",((main.now()-timedelta(days=1)).isoformat(),a))
            try:
                main.portal_tenant(token)
            except HTTPException as exc:
                require(exc.status_code==403,"Expired portal token denied")
            else:
                raise RuntimeError("Expired token accepted")
        finally:
            main.db=original
        n.save(c,a,"brand","Synthetic","Synthetic memory")
        require(n.records(c,a)[0]["body"]=="Synthetic memory","Encrypted knowledge retrieval")
        require(n.records(c,b)==[],"Knowledge tenant isolation")
        require(b"Synthetic memory" not in c.execute("SELECT ciphertext FROM nexus_knowledge WHERE tenant_id=?",(a,)).fetchone()[0],"Knowledge encrypted at rest")
        key=uuid.uuid4().hex
        args=(key,a,30000,main.iso())
        require(c.execute("INSERT OR IGNORE INTO payment_receipts VALUES(?,?,?,?)",args).rowcount==1,"Synthetic receipt recorded")
        require(c.execute("INSERT OR IGNORE INTO payment_receipts VALUES(?,?,?,?)",args).rowcount==0,"Duplicate receipt rejected")
        c.execute("UPDATE ops_state SET value='0' WHERE name='emergency_stop'")
        ident=w.create(c,w.scope_for(a),"services","growth","website",use_models=False)
        require(w.listing(c,w.scope_for(b))==[],"Mission tenant isolation")
        for index in range(len(w.GRAPH)):
            job=w.claim(c)
            require(job is not None and job["id"]==ident,"Mission task claimed "+str(index+1))
            require(w.finish(c,job),"Mission task completed "+str(index+1))
            require(not w.finish(c,job),"Stale lease rejected "+str(index+1))
        item=w.get(c,w.scope_for(a),ident)
        require(item["mission"]["state"]=="awaiting_review" and item["mission"]["external_actions"]==0,"Seven-agent mission completed without external actions")
        w.review(c,w.scope_for(a),ident,item["version"],"approve")
        require(w.get(c,w.scope_for(a),ident)["mission"]["state"]=="reviewed","Mission review recorded")
        c.execute("UPDATE tenants SET paused=1 WHERE id=?",(a,))
        require(not w.eligible(c,w.scope_for(a)),"Paused tenant denied")
        raw.execute("ROLLBACK")
        require(raw.execute("SELECT count(*) FROM tenants").fetchone()[0]==0 and raw.execute("SELECT count(*) FROM workforce_missions").fetchone()[0]==0 and raw.execute("SELECT count(*) FROM payment_receipts").fetchone()[0]==0,"Synthetic records rolled back")
    finally:
        raw.close()
    print("PostgreSQL runtime rehearsal: PASSED",flush=True)

if __name__=="__main__":
    try:
        run()
    except Exception as exc:
        print("PostgreSQL runtime rehearsal failed:",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
