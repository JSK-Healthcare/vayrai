import pytest
from app.paypal_sandbox import sandbox_credentials

def test_sandbox_credential_whitespace(monkeypatch):
    monkeypatch.setenv("PAYPAL_CLIENT_ID","  synthetic-id\n")
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET","\tsynthetic-secret ")
    assert sandbox_credentials()==("synthetic-id","synthetic-secret")

@pytest.mark.parametrize("value",["", "bad value", "bad\nvalue"])
def test_sandbox_credential_validation(monkeypatch,value):
    monkeypatch.setenv("PAYPAL_CLIENT_ID","synthetic-id")
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET",value)
    with pytest.raises(ValueError):
        sandbox_credentials()
