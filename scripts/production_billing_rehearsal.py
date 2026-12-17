"""Synthetic payment-to-entitlement rehearsal against the real PostgreSQL handler.
No provider calls, emails or real customer changes. Roll back all synthetic rows.
Run as a separate process, never in the serving application.
"""
import asyncio
import json
import os
import uuid
from contextlib import contextmanager
from datetime import timedelta
from urllib.parse import urlsplit, parse_qs
from starlette.requests import Request
from fastapi import HTTPException
from app.postgres_stage import connect, LOCK_ID
from scripts.postgres_runtime_rehearsal import RehearsalConnection, require

async def run():
    if os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_pilot" or os.getenv("BILLING_CHECKOUT_ENABLED")!="false" or os.getenv("APP_ENV")!="production":
        raise RuntimeError("Controlled pilot required")
    from app import main
    if main.payment_ready():
        raise RuntimeError("Checkout must be blocked")
    raw=connect()
    try:
        raw.execute("BEGIN")
        raw.execute("SELECT pg_advisory_xact_lock(%s)",(LOCK_ID,))
        for table in ("tenants","payment_receipts","webhook_events"):
            if raw.execute("SELECT count(*) FROM "+table).fetchone()[0]:
                raise RuntimeError("Empty customer tables required")
        c=RehearsalConnection(raw)
        @contextmanager
        def local_db():
            yield c
        main.db=local_db
        # Explicit fixture: bypass only provider signature call, not business logic.
        signed=False
        async def verify(request,event):
            return signed
        main.verify_paypal_event=verify
        messages=[]
        def fake_mail(to,subject,body):
            messages.append((to,subject,body))
            return True
        main.send_mail=fake_mail
        prefix=uuid.uuid4().hex
        a,b=prefix+"a",prefix+"b"
        sa,sb="I-"+a,"I-"+b
        # Exercise actual signup handler, in the same isolated transaction.
        # Mock only external PayPal requests; no real subscription is created.
        import httpx
        from unittest.mock import patch
        from starlette.requests import Request as SignupRequest
        from fastapi.responses import HTMLResponse
        original_payment_ready=main.payment_ready
        original_page=main.page
        async def fake_token():
            return "synthetic-token"
        calls=[]
        expected_plan=main.PRO_PLAN_ID
        valid_plan={"status":"ACTIVE","billing_cycles":[{"tenure_type":"REGULAR",
            "total_cycles":0,"frequency":{"interval_unit":"MONTH","interval_count":1},
            "pricing_scheme":{"fixed_price":{"currency_code":"USD","value":"300"}}}],
            "payment_preferences":{"setup_fee":{"value":"0"}},
            "taxes":{"percentage":"0"}}
        def transport(req):
            calls.append(req.method)
            if req.method=="GET" and req.url.path=="/v1/billing/plans/"+expected_plan:
                return httpx.Response(200,json=valid_plan)
            if req.method=="POST" and req.url.path=="/v1/billing/subscriptions":
                payload=json.loads(req.content)
                if payload["plan_id"]!=expected_plan or not payload.get("custom_id") or req.headers.get("PayPal-Request-Id")!=payload["custom_id"]:
                    raise RuntimeError("Bad checkout payload")
                return httpx.Response(201,json={"id":sa,"links":[{"rel":"approve","href":"https://www.paypal.com/webapps/billing/subscriptions?ba_token="+sa}]})
            raise RuntimeError("Unexpected provider request")
        real_client=httpx.AsyncClient
        def fixture_client(*args,**kwargs):
            return real_client(transport=httpx.MockTransport(transport))
        req=SignupRequest({"type":"http","method":"POST","path":"/subscribe","headers":[],"client":("127.0.0.1",12345)})
        main.payment_ready=lambda:True
        main.page=lambda *args,**kwargs:HTMLResponse("fixture")
        with patch.object(main,"paypal_token",fake_token), patch.object(main.httpx,"AsyncClient",fixture_client), patch.dict(os.environ,{"ENABLED_PAID_MARKETS":"US","PAYPAL_PLAN_PRO":expected_plan}):
            try:
                await main.subscribe(req,email="synthetic@example.invalid",business="Synthetic test",plan="professional",website_field="",consent="",country_code="US")
            except HTTPException as exc:
                require(exc.status_code==400 and not calls,"Checkout requires explicit consent")
            else:
                raise RuntimeError("Consent bypass")
            response=await main.subscribe(req,email="synthetic@example.invalid",business="Synthetic test",plan="professional",website_field="",consent="yes",country_code="ZA")
            require(response.status_code==200 and not calls,"Unapproved country does not create subscription")
            response=await main.subscribe(req,email="synthetic@example.invalid",business="Synthetic test",plan="professional",website_field="",consent="yes",country_code="US")
            require(response.status_code==303 and calls==["GET","POST"],"Checkout validates plan and creates provider subscription fixture")
        main.payment_ready=original_payment_ready
        main.page=original_page
        row=c.execute("SELECT id,status FROM tenants WHERE subscription_id=?",(sa,)).fetchone()
        require(row is not None and row["status"]=="pending","Checkout stores pending subscription before payment")
        a=row["id"]
        # Use synthetic account address for the existing onboarding assertions.
        c.execute("UPDATE tenants SET email=? WHERE id=?",(a+"@example.invalid",a))
        c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id,country_code) VALUES(?,?,?,?,?,?,?,?)",
            (b,b+"@example.invalid","Synthetic test","professional","pending",main.iso(),sb,"US"))
        def tenant(ident):
            return c.execute("SELECT * FROM tenants WHERE id=?",(ident,)).fetchone()
        async def deliver(kind,resource,eid):
            payload=json.dumps({"id":prefix+eid,"event_type":kind,"create_time":main.iso(),"resource":resource}).encode()
            async def receive():
                return {"type":"http.request","body":payload,"more_body":False}
            return await main.paypal_webhook(Request({"type":"http","method":"POST","path":"/paypal/webhook","headers":[]},receive))
        sale={"id":prefix+"sale","billing_agreement_id":sa,"amount":{"currency":"USD","total":"300.00"}}
        try:
            await deliver("PAYMENT.SALE.COMPLETED",sale,"unsigned")
        except HTTPException as exc:
            require(exc.status_code==403,"Unsigned event rejected")
        else:
            raise RuntimeError("Unsigned event accepted")
        signed=True
        await deliver("BILLING.SUBSCRIPTION.ACTIVATED",{"id":sa},"activate")
        require(not main.service_enabled(tenant(a)) and not messages,"Approval alone grants no access")
        await deliver("PAYMENT.SALE.COMPLETED",{**sale,"id":prefix+"wrong","amount":{"currency":"EUR","total":"300.00"}},"wrongcurrency")
        await deliver("PAYMENT.SALE.COMPLETED",{**sale,"id":prefix+"short","amount":{"currency":"USD","total":"299.00"}},"wrongamount")
        require(not main.service_enabled(tenant(a)),"Wrong amount and currency rejected")
        await deliver("PAYMENT.SALE.COMPLETED",sale,"pay")
        require(main.service_enabled(tenant(a)) and not main.service_enabled(tenant(b)),"Verified synthetic payment grants isolated entitlement")
        require(len(messages)==1 and messages[0][0]==a+"@example.invalid","Onboarding routed to correct synthetic customer")
        links=[urlsplit(v) for v in messages[0][2].split() if "/portal?token=" in v]
        require(len(links)==1 and (links[0].scheme,links[0].netloc,links[0].path)==
                ("https","www.vayrai.com","/portal"),"Direct first-party onboarding link")
        query=parse_qs(links[0].query)
        require(set(query)=={"token"} and len(query["token"])==1,"Single onboarding token")
        token=query["token"][0]
        require(main.portal_tenant(token)["id"]==a,"Hashed onboarding token resolves correct account")
        # The synthetic paid account may run a bounded, deterministic mission.
        # Change flags only inside this isolated child process, never the server.
        from app import workforce as w, nexus_intelligence as n
        from cryptography.fernet import Fernet
        os.environ.update(NEXUS_PUBLIC_DEMO_ONLY="false",NEXUS_KNOWLEDGE_ENABLED="true",
            NEXUS_DURABLE_STORAGE_VERIFIED="true",NEXUS_MEMORY_KEY=Fernet.generate_key().decode(),
            WORKFORCE_ENABLED="true",AUTONOMY_ENABLED="true",AUTONOMY_KILL_SWITCH="false",
            WORKFORCE_BRAND_ENABLED="false",WORKFORCE_BRAND_AUTOSCHEDULE="false")
        # Existing brand mission is awaiting review. Never claim a queued real mission.
        if c.execute("SELECT count(*) FROM workforce_missions WHERE state IN ('queued','running')").fetchone()[0]:
            raise RuntimeError("Existing queued work prevents isolated rehearsal")
        c.execute("UPDATE ops_state SET value='0' WHERE name='emergency_stop'")
        require(w.eligible(c,w.scope_for(a)) and not w.eligible(c,w.scope_for(b)),"Workforce access linked to synthetic payment")
        n.save(c,a,"brand","Synthetic","Synthetic test context")
        require(n.records(c,b)==[],"Customer knowledge isolated")
        ident=w.create(c,w.scope_for(a),"services","growth","website",use_models=False)
        for index in range(len(w.GRAPH)):
            job=w.claim(c)
            require(job is not None and job["id"]==ident,"Synthetic customer task claimed "+str(index+1))
            require(w.finish(c,job),"Synthetic customer task completed "+str(index+1))
        mission=w.get(c,w.scope_for(a),ident)
        require(mission["mission"]["state"]=="awaiting_review" and mission["mission"]["external_actions"]==0,"Paid customer seven-agent mission ready for review")
        require(w.listing(c,w.scope_for(b))==[],"Customer mission isolation verified")
        paid=tenant(a)["paid_until"]
        require((await deliver("PAYMENT.SALE.COMPLETED",sale,"pay")).get("duplicate") is True,"Duplicate webhook rejected")
        await deliver("PAYMENT.SALE.COMPLETED",sale,"duplicate-sale")
        require(tenant(a)["paid_until"]==paid and len(messages)==1,"Duplicate receipt does not extend access")
        await deliver("BILLING.SUBSCRIPTION.CANCELLED",{"id":sa},"cancel")
        require(tenant(a)["status"]=="cancelled" and main.service_enabled(tenant(a)),"Cancellation retains already paid period")
        await deliver("PAYMENT.SALE.REFUNDED",{"id":prefix+"refund","sale_id":sale["id"]},"refund")
        require(tenant(a)["status"]=="past_due" and not main.service_enabled(tenant(a)),"Refund sale-ID lookup revokes access")
        require(not w.eligible(c,w.scope_for(a)),"Refund revokes workforce eligibility")
        await deliver("BILLING.SUBSCRIPTION.CANCELLED",{"id":sa},"late-cancel")
        await deliver("PAYMENT.SALE.COMPLETED",sale,"late-sale")
        require(not main.service_enabled(tenant(a)),"Late cancellation and duplicate sale cannot restore access")
        c.execute("UPDATE tenants SET status='active',paid_until=? WHERE id=?",((main.now()-timedelta(days=1)).isoformat(),b))
        require(not main.service_enabled(tenant(b)),"Expired access denied")
        c.execute("UPDATE tenants SET portal_token_expires_at=? WHERE id=?",((main.now()-timedelta(days=1)).isoformat(),a))
        try:
            main.portal_tenant(token)
        except HTTPException as exc:
            require(exc.status_code==403,"Expired portal token denied")
        else:
            raise RuntimeError("Expired token accepted")
        raw.execute("ROLLBACK")
        require(raw.execute("SELECT count(*) FROM workforce_missions WHERE id=%s",(ident,)).fetchone()[0]==0,"Synthetic mission rolled back")
        require(all(raw.execute("SELECT count(*) FROM "+t).fetchone()[0]==0 for t in ("tenants","payment_receipts","webhook_events")),"Synthetic customer and billing rows rolled back")
        print("VAYRAI_PRODUCTION_BILLING_REHEARSAL PASSED provider_signature=fixture external_actions=0",flush=True)
    finally:
        raw.close()

if __name__=="__main__":
    try:
        asyncio.run(run())
    except Exception as exc:
        print("VAYRAI_PRODUCTION_BILLING_REHEARSAL FAILED "+type(exc).__name__,flush=True)
        raise SystemExit(1) from None
