import asyncio,sqlite3,json
from contextlib import contextmanager
from urllib.parse import urlsplit,parse_qs
from datetime import timedelta
import httpx,pytest
from cryptography.fernet import Fernet
from app import reporting_oauth as ro,google_reporting as gr,growth_scorecard as gs

def test_reporting_private_oauth(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None);c.row_factory=sqlite3.Row
    @contextmanager
    def store():yield c
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(ro.base,"store",store)
    monkeypatch.setattr(ro.base,"enabled",lambda:True)
    monkeypatch.setattr(ro.pilot_access,"enabled",lambda:True)
    monkeypatch.setattr(ro.base,"encode",lambda t,k,d:cipher.encrypt(json.dumps([t,k,d]).encode()))
    def decode(t,k,b):
        a,j,d=json.loads(cipher.decrypt(b));assert (a,j)==(t,k);return d
    monkeypatch.setattr(ro.base,"decode",decode)
    for k,v in {"GOOGLE_REPORTING_PRIVATE_TEST_ENABLED":"true","GOOGLE_REPORTING_GA4_APPROVED":"false","GOOGLE_REPORTING_GSC_APPROVED":"false","GOOGLE_REPORTING_CLIENT_ID":"1234567890-test.apps.googleusercontent.com","GOOGLE_REPORTING_CLIENT_SECRET":"synthetic-secret-123"}.items():monkeypatch.setenv(k,v)
    t=ro.pilot_access.ID;week=(gs.week_start()-timedelta(days=14)).isoformat()
    assert ro.ready(t,"gsc") and not ro.ready("other","gsc") and not gr.ready("gsc")
    with pytest.raises(ValueError):ro.start("other","gsc","sc-domain:example.com",week)
    url,browser=ro.start(t,"gsc","sc-domain:example.com",week);q=parse_qs(urlsplit(url).query)
    assert q["scope"]==[gr.SCOPES["gsc"]] and q["code_challenge_method"]==["S256"]
    with pytest.raises(ValueError):ro.take(q["state"][0],"x"*43)
    tenant,d=ro.take(q["state"][0],browser);assert tenant==t
    with pytest.raises(ValueError):ro.take(q["state"][0],browser)
    def mock(r):
        if r.url.host=="oauth2.googleapis.com":
            assert "code_verifier" in r.content.decode()
            return httpx.Response(200,json={"access_token":"synthetic_access_token_123456789","scope":gr.SCOPES["gsc"]})
        assert r.headers["Authorization"]=="Bearer synthetic_access_token_123456789"
        if r.method=="GET":return httpx.Response(200,json={"siteEntry":[{"siteUrl":"sc-domain:example.com","permissionLevel":"siteOwner"},{"siteUrl":"sc-domain:unrelated.com","permissionLevel":"siteOwner"}]})
        return httpx.Response(200,json={"rows":[{"clicks":5,"impressions":100}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as h:return await ro.exchange(t,d,"test-code",h)
    report=asyncio.run(run());assert report["property_permission"]=="siteOwner" and "unrelated.com" not in str(report);ro.save(t,report)
    assert ro.listing(t)[0]["values"]=={"clicks":5,"impressions":100}
    assert ro.listing("other")==[]
    assert b"synthetic_access_token" not in c.execute("SELECT payload FROM reporting_evidence").fetchone()[0]
    ro.remove(t);assert ro.listing(t)==[]
    monkeypatch.setenv("GOOGLE_REPORTING_PRIVATE_TEST_ENABLED","false")
    assert not ro.ready(t,"gsc")

def test_empty_reports_and_safe_diagnostics(monkeypatch):
    monkeypatch.setenv("GOOGLE_REPORTING_GSC_APPROVED","true")
    week=(gs.week_start()-timedelta(days=14)).isoformat()
    async def run():
        for response,reason in [(httpx.Response(200,json={"responseAggregationType":"byProperty"}),None),(httpx.Response(403,json={"error":{"message":"private provider detail"}}),"report_permission_or_api_disabled")]:
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:response)) as h:
                if reason:
                    with pytest.raises(gr.ReportingFailure) as exc:
                        await gr.collect("gsc","sc-domain:example.com",week,"synthetic_token_123456789",[gr.SCOPES["gsc"]],client=h)
                    assert str(exc.value)==reason
                else:
                    out=await gr.collect("gsc","sc-domain:example.com",week,"synthetic_token_123456789",[gr.SCOPES["gsc"]],client=h)
                    assert out["observation"]=="no_rows" and out["values"]=={}
    asyncio.run(run())

@pytest.mark.parametrize("response,reason",[
    ({"siteEntry":[{"siteUrl":"sc-domain:example.com","permissionLevel":"siteUnverifiedUser"}]},"report_property_not_granted"),
    ({"siteEntry":[{"siteUrl":"sc-domain:other.com","permissionLevel":"siteOwner"}]},"report_property_not_granted"),
    ({"error":{"details":[{"reason":"SERVICE_DISABLED","metadata":{"consumer":"private-project"}}]}},"report_api_disabled_for_client"),
    ({"error":{"details":[{"reason":"ACCESS_TOKEN_SCOPE_INSUFFICIENT"}]}},"report_scope_denied")
])
def test_property_discovery_denials(monkeypatch,response,reason):
    monkeypatch.setenv("GOOGLE_REPORTING_GSC_APPROVED","true")
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(403 if "error" in response else 200,json=response))) as h:
            with pytest.raises(gr.ReportingFailure) as exc:
                await gr.discover_gsc("sc-domain:example.com","synthetic_token_123456789",[gr.SCOPES["gsc"]],h)
            assert str(exc.value)==reason
    asyncio.run(run())

@pytest.mark.parametrize("body,valid",[
    ({"kind":"analyticsData#runReport","metricHeaders":[{"name":n} for n in ("sessions","engagedSessions","keyEvents")]},True),
    ({"kind":"analyticsData#runReport","rows":[],"rowCount":0},True),
    ({"metricHeaders":[{"name":n} for n in ("sessions","engagedSessions","keyEvents")],"rowCount":"0"},True),
    ({},False),
    ({"kind":"analyticsData#runReport","rowCount":1},False),
    ({"kind":"analyticsData#runReport","metricHeaders":[{"name":"wrong"}]},False),
])
def test_ga4_empty_report_variants(monkeypatch,body,valid):
    monkeypatch.setenv("GOOGLE_REPORTING_GA4_APPROVED","true")
    week=(gs.week_start()-timedelta(days=14)).isoformat()
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,json=body))) as h:
            if valid:
                report=await gr.collect("ga4","123",week,"synthetic_token_123456789",[gr.SCOPES["ga4"]],client=h)
                assert report["observation"]=="no_rows" and report["values"]=={}
            else:
                with pytest.raises(gr.ReportingFailure) as exc:
                    await gr.collect("ga4","123",week,"synthetic_token_123456789",[gr.SCOPES["ga4"]],client=h)
                assert str(exc.value)=="report_invalid_response"
    asyncio.run(run())
