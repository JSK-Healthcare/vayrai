import pytest
from app import main

def test_backend_default(monkeypatch):
    monkeypatch.delenv("VAYRAI_DATABASE_BACKEND",raising=False)
    assert main.database_backend()=="sqlite"

def test_staging_backend_fails_closed(monkeypatch):
    for key,value in {"VAYRAI_DATABASE_BACKEND":"postgres_stage","APP_ENV":"staging","NEXUS_PUBLIC_DEMO_ONLY":"true","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","AUTONOMY_KILL_SWITCH":"true","POSTHOG_ENABLED":"false"}.items():
        monkeypatch.setenv(key,value)
    assert main.database_backend()=="postgres_stage"
    for key,value in (("APP_ENV","production"),("BILLING_CHECKOUT_ENABLED","true"),("AUTONOMY_ENABLED","true"),("AUTONOMY_KILL_SWITCH","false"),("NEXUS_PUBLIC_DEMO_ONLY","false"),("POSTHOG_ENABLED","true")):
        with monkeypatch.context() as m:
            m.setenv(key,value)
            with pytest.raises(RuntimeError):
                main.database_backend()
