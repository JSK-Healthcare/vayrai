import httpx, pytest
from scripts import publish_worker as w
from app import publishing

def test_facebook_receipt_and_identity(monkeypatch):
    monkeypatch.setenv("VAYRAI_FACEBOOK_PAGE_ID","123456")
    monkeypatch.setenv("FACEBOOK_GRAPH_VERSION","v27.0")
    monkeypatch.setenv("FACEBOOK_PAGE_ACCESS_TOKEN","synthetic-token")
    assert publishing.target("facebook")=="123456"
    calls=[]
    def handler(req):
        calls.append(req.method)
        assert req.url.host=="graph.facebook.com"
        assert req.headers["authorization"]=="Bearer synthetic-token"
        if req.method=="GET":return httpx.Response(200,json={"id":"123456"})
        return httpx.Response(200,json={"id":"123456_987654"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        assert w.publish(c,{"platform":"facebook","target":"123456","caption":"Sample"})=="123456_987654"
        with pytest.raises(ValueError):w.publish(c,{"platform":"facebook","target":"654321","caption":"Sample"})
    assert calls==["GET","POST"]
    with httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"id":"654321"}))) as c:
        with pytest.raises(ValueError):w.publish(c,{"platform":"facebook","target":"123456","caption":"Sample"})
