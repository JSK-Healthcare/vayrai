"""Commercial gate regression tests. No live money or provider requests."""
import pytest
from fastapi.testclient import TestClient
from app import main

@pytest.fixture
def configured(monkeypatch):
    values={"VAYRAI_DATABASE_BACKEND":"postgres_commercial","APP_ENV":"production",
        "PAYPAL_MODE":"live","VAYRAI_RUNTIME_ROLE_REQUIRED":"true",
        "NEXUS_PUBLIC_DEMO_ONLY":"false","RUNTIME_ROLE_BOOTSTRAP_ENABLED":"false",
        "BILLING_CHECKOUT_ENABLED":"true","AUTONOMY_ENABLED":"true",
        "AUTONOMY_KILL_SWITCH":"false","ENABLED_PAID_MARKETS":"US","APPROVED_US_ZERO_TAX_STATES":"OR",
        "NEXUS_KNOWLEDGE_ENABLED":"true","NEXUS_DURABLE_STORAGE_VERIFIED":"true",
        "WORKFORCE_ENABLED":"true","PORTAL_ACCESS_REQUESTS_ENABLED":"true",
        "PAYPAL_LIVE_BUTTON_ENABLED":"true","COMMERCIAL_RELEASE_APPROVED":"true",
        "OFFSITE_RECOVERY_VERIFIED":"true","CUSTOMER_WORKER_VERIFIED":"true",
        "SMTP_DELIVERY_VERIFIED":"true","US_MARKET_COMPLIANCE_APPROVED":"true",
        "LEGAL_APPROVED":"true","PRIVACY_TERMS_APPROVED":"true",
        "PAYPAL_WEBHOOK_TESTED":"true","PAYPAL_BILLING_RECONCILED":"true",
        "PORTAL_SECURITY_REVIEWED":"true","CANCELLATION_REFUND_TESTED":"true",
        "DATABASE_BACKUP_VERIFIED":"true","HOSTING_SECURITY_TESTED":"true",
        "PAYPAL_CLIENT_ID":"fixture","PAYPAL_CLIENT_SECRET":"fixture",
        "PAYPAL_WEBHOOK_ID":"fixture","PAYPAL_PLAN_PRO":main.PRO_PLAN_ID}
    for k,v in values.items():
        monkeypatch.setenv(k,v)
    for k in ("POSTHOG_ENABLED","SOCIAL_PUBLISH_ENABLED","CONTENT_AUTOPUBLISH_ENABLED",
        "AUDIT_EMAIL_ENABLED","NURTURE_EMAIL_ENABLED","CLIENT_LEAD_DELIVERY_ENABLED",
        "OPTIN_CONFIRMATION_ENABLED","GROWTH_AUTO_OPTIMIZE","WORKFORCE_BRAND_AUTOSCHEDULE",
        "GROWTH_RECURRING_DRAFTS_ENABLED","PRODUCTION_BILLING_REHEARSAL_ENABLED",
        "PRODUCTION_PG_SNAPSHOT_ENABLED"):
        monkeypatch.setenv(k,"false")
    monkeypatch.setattr(main,"PP_MODE","live")
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    monkeypatch.setattr(main,"smtp_configured",lambda:True)
    monkeypatch.setattr(main.workforce,"ready",lambda:True)
    return monkeypatch

def test_commercial_gate_all_evidence(configured):
    assert main.database_backend()=="postgres_commercial"
    assert main.payment_ready() is True

@pytest.mark.parametrize("gate",["BILLING_CHECKOUT_ENABLED","LEGAL_APPROVED","PRIVACY_TERMS_APPROVED",
    "PAYPAL_WEBHOOK_TESTED","PAYPAL_BILLING_RECONCILED","PORTAL_SECURITY_REVIEWED",
    "CANCELLATION_REFUND_TESTED","DATABASE_BACKUP_VERIFIED","HOSTING_SECURITY_TESTED",
    "COMMERCIAL_RELEASE_APPROVED","OFFSITE_RECOVERY_VERIFIED","CUSTOMER_WORKER_VERIFIED",
    "SMTP_DELIVERY_VERIFIED","US_MARKET_COMPLIANCE_APPROVED","PAYPAL_LIVE_BUTTON_ENABLED",
    "PORTAL_ACCESS_REQUESTS_ENABLED","WORKFORCE_ENABLED","NEXUS_KNOWLEDGE_ENABLED",
    "NEXUS_DURABLE_STORAGE_VERIFIED","AUTONOMY_ENABLED"])
def test_missing_approval_blocks_checkout(configured,gate):
    configured.setenv(gate,"false")
    assert not main.payment_ready()

def test_reject_admin_runtime_and_outbound_activation(configured):
    for key in ("VAYRAI_RUNTIME_ROLE_REQUIRED","SOCIAL_PUBLISH_ENABLED"):
        old="true" if key=="VAYRAI_RUNTIME_ROLE_REQUIRED" else "false"
        configured.setenv(key,"false" if old=="true" else "true")
        with pytest.raises(RuntimeError):
            main.database_backend()
        configured.setenv(key,old)

def test_paused_checkout_preserves_webhook_verification(configured):
    configured.setenv("BILLING_CHECKOUT_ENABLED","false")
    client=TestClient(main.app)
    assert client.post("/subscribe").status_code==503
    # No signature headers: must reach the real verification path, not a permissive test double.
    response=client.post("/paypal/webhook",json={"id":"fixture","event_type":"PAYMENT.SALE.COMPLETED","resource":{}})
    assert response.status_code==403
    assert client.post("/internal/autonomy/cycle").status_code==403
    assert client.post("/audit").status_code==403

def test_non_us_market_disallowed(configured):
    configured.setenv("ENABLED_PAID_MARKETS","ZA")
    assert not main.payment_ready()

@pytest.mark.parametrize("changes",[{"recurring_consent":""},{"business_authority":""},{"terms_version":"old"},{"consent":""}])
def test_commercial_signup_rejects_missing_separate_consent(configured,changes):
    configured.setattr(main,"throttle",lambda *args:None)
    def denied():
        raise AssertionError("No account write or provider request permitted")
    configured.setattr(main,"db",denied)
    form={"email":"synthetic@example.invalid","business":"Fixture LLC","country_code":"US",
          "consent":"yes","recurring_consent":"yes","business_authority":"yes","terms_version":"2026-12-12.1"}
    form.update(changes)
    assert TestClient(main.app).post("/subscribe",data=form).status_code==400

def test_public_processor_terms(configured):
    configured.setenv("BILLING_CHECKOUT_ENABLED","false")
    response=TestClient(main.app).get("/data-processing")
    assert response.status_code==200
    assert "Supabase" in response.text and "independent payment controller" in response.text

@pytest.mark.parametrize("states",["","ALL","OR,INVALID"])
def test_empty_or_invalid_tax_allowlist_keeps_checkout_closed(configured,states):
    configured.setenv("APPROVED_US_ZERO_TAX_STATES",states)
    assert not main.payment_ready()

@pytest.mark.parametrize("changes",[{"billing_state":"CA"},{"billing_state":""},{"export_confirmation":""}])
def test_unapproved_jurisdiction_or_missing_export_declaration_rejected(configured,changes):
    configured.setattr(main,"throttle",lambda *args:None)
    def denied():
        raise AssertionError("No account write or provider request permitted")
    configured.setattr(main,"db",denied)
    form={"email":"synthetic@example.invalid","business":"Fixture LLC","country_code":"US",
          "consent":"yes","recurring_consent":"yes","business_authority":"yes","terms_version":"2026-12-12.1",
          "billing_state":"OR","export_confirmation":"yes"}
    form.update(changes)
    assert TestClient(main.app).post("/subscribe",data=form).status_code==422

def test_tax_eligibility_fixture_only(configured):
    from app.tax_market import eligibility
    assert eligibility("US","OR","yes")
    assert not eligibility("ZA","OR","yes")
    assert not eligibility("US","CA","yes")
    assert not eligibility("US","OR","")

def test_owner_managed_global_policy(configured):
    configured.setenv("PAID_MARKET_MODE","owner_managed_global")
    configured.setenv("OWNER_MANAGED_TAX","true")
    configured.setenv("PAYPAL_DOCUMENTED_BUYER_MARKETS","US,GB,ZA,AU")
    configured.setenv("BLOCKED_PAID_MARKETS","ZA")
    configured.setenv("APPROVED_US_ZERO_TAX_STATES","")
    configured.setenv("US_MARKET_COMPLIANCE_APPROVED","false")
    assert main.markets.allowed_paid_markets()=={"US","GB","AU"}
    assert main.payment_ready()
    configured.setenv("OWNER_MANAGED_TAX","false")
    assert not main.payment_ready()
    configured.setenv("OWNER_MANAGED_TAX","true")
    configured.setenv("PAYPAL_DOCUMENTED_BUYER_MARKETS","*")
    assert not main.payment_ready()

def test_first_payment_release_does_not_fake_reconciliation(configured):
    configured.setenv("PAYPAL_BILLING_RECONCILED","false")
    configured.setenv("FIRST_LIVE_PAYMENT_RELEASE_APPROVED","true")
    configured.setenv("LIVE_NOTIFICATION_CREATED_VERIFIED","true")
    assert main.payment_ready()
    assert main.first_live_payment_release()
    configured.setenv("LIVE_NOTIFICATION_CREATED_VERIFIED","false")
    assert not main.payment_ready()
    configured.setenv("LIVE_NOTIFICATION_CREATED_VERIFIED","true")
    configured.setenv("PRIVACY_TERMS_APPROVED","false")
    assert not main.payment_ready()

def test_initial_payment_release_serializes_one_attempt(configured):
    from contextlib import contextmanager
    configured.setenv("PAYPAL_BILLING_RECONCILED","false")
    configured.setenv("FIRST_LIVE_PAYMENT_RELEASE_APPROVED","true")
    configured.setenv("LIVE_NOTIFICATION_CREATED_VERIFIED","true")
    configured.setattr(main,"throttle",lambda *args:None)
    calls=[]
    class ExistingCheckout:
        def execute(self,sql,*args):
            calls.append(sql)
            assert not sql.startswith("INSERT")
            return self
        def fetchone(self):return (1,)
    @contextmanager
    def db():
        yield ExistingCheckout()
    configured.setattr(main,"db",db)
    form={"email":"synthetic@example.invalid","business":"Fixture LLC","country_code":"US",
          "consent":"yes","recurring_consent":"yes","business_authority":"yes","terms_version":"2026-12-12.1",
          "billing_state":"OR","export_confirmation":"yes"}
    assert TestClient(main.app).post("/subscribe",data=form).status_code==409
    assert calls==["BEGIN IMMEDIATE","SELECT COUNT(*) FROM tenants","ROLLBACK"]
