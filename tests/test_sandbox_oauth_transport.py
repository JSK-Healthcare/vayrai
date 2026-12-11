import base64
import httpx
import pytest
from urllib.error import HTTPError
from scripts import paypal_sandbox_setup as setup

@pytest.mark.parametrize("status",[200,401])
def test_oauth_request_matches_curl(monkeypatch,status):
    real=httpx.Client
    def handler(req):
        assert str(req.url)==setup.BASE+"/v1/oauth2/token"
        assert req.method=="POST"
        assert req.headers["authorization"]=="Basic "+base64.b64encode(b"test-id:test-secret").decode()
        assert req.content==b"grant_type=client_credentials"
        assert req.headers["content-type"]=="application/x-www-form-urlencoded"
        return httpx.Response(status,json={"access_token":"synthetic-token"} if status==200 else {"error":"invalid_client"})
    def client(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return real(transport=httpx.MockTransport(handler),**kwargs)
    monkeypatch.setattr(setup.httpx,"Client",client)
    if status==200:
        assert setup.request("/v1/oauth2/token",credentials=("test-id","test-secret"))["access_token"]=="synthetic-token"
    else:
        with pytest.raises(HTTPError) as exc:
            setup.request("/v1/oauth2/token",credentials=("test-id","test-secret"))
        assert exc.value.code==401
