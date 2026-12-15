from app import reporting_insights as ri

def test_property_specific_review():
    reports=[{"source":"gsc","property":"sc-domain:example.com","week":"2026-12-07","values":{"impressions":1000,"clicks":10},"provenance":"provider_response","observation":"metrics"},{"source":"ga4","property":"123","week":"2026-12-07","values":{},"provenance":"provider_response","observation":"no_rows"}]
    out=ri.review(reports)
    assert out[0]["metrics"]["Search click-through rate (%)"]==1
    assert "Review search snippets" in out[0]["actions"][0]
    assert out[1]["metrics"]=={} and "do not infer zero" in out[1]["actions"][0]
    assert out[0]["property"]!=out[1]["property"]
    assert ri.review([{**reports[0],"provenance":"subscriber_reported"}])==[]

def test_small_baseline_and_key_events():
    report={"source":"ga4","property":"123","week":"2026-12-07","values":{"sessions":2,"engaged_sessions":1,"key_events":4},"provenance":"provider_response","observation":"metrics"}
    out=ri.review([report])[0]
    assert out["metrics"]["Key events per session"]==2
    assert "larger session baseline" in out["actions"][0]
    assert "not a customer conversion rate" in out["actions"][1]

def test_all_specialist_routes_no_invented_evidence():
    rows=ri.specialist_review([])
    assert len(rows)==len({r["id"] for r in rows})==100
    assert all(r["status"] in ("evidence_required","not_applicable") for r in rows)
    assert not any(r["actions"] for r in rows)
