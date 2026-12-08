import os
import tempfile
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import main as m,markets

def test_country_registry_and_fail_closed_paid_markets():
    assert markets.normalize_country(' us ')=='US'
    assert markets.normalize_country('gb')=='GB'
    assert markets.normalize_country('other')=='OTHER'
    try: markets.normalize_country('XX')
    except ValueError: pass
    else: assert False
    with patch.dict(os.environ,{'ENABLED_PAID_MARKETS':'US,GB,CA','INTERNATIONAL_MARKETS_REVIEWED':'false','PAYPAL_MARKETS_VERIFIED':'false'}):
        assert markets.allowed_paid_markets()=={'US'}
        assert not markets.checkout_country_enabled('GB')
    with patch.dict(os.environ,{'ENABLED_PAID_MARKETS':'US,GB,CA','INTERNATIONAL_MARKETS_REVIEWED':'true','PAYPAL_MARKETS_VERIFIED':'true'}):
        assert markets.checkout_country_enabled('GB')
        assert not markets.checkout_country_enabled('OTHER')

def test_opt_in_only_analytics_and_visitor_control():
    with tempfile.TemporaryDirectory() as d,patch.object(m,'DATABASE',d+'/t.db'):
        m.init_db(); c=TestClient(m.app)
        r=c.get('/'); assert r.status_code==200
        assert 'va_vid' not in r.cookies and 'va_home_variant' not in r.cookies
        with m.db() as db:
            assert db.execute('SELECT COUNT(*) FROM growth_events').fetchone()[0]==0
        c.post('/preferences/analytics',data={'choice':'accept'})
        r=c.get('/'); assert 'va_vid' in r.cookies
        with m.db() as db:
            assert db.execute('SELECT COUNT(*) FROM growth_events').fetchone()[0]>0
        c.post('/preferences/analytics',data={'choice':'decline'})
        r=c.get('/'); assert 'va_vid' not in r.cookies

def test_non_us_audit_and_country_reporting_without_cold_marketing():
    with tempfile.TemporaryDirectory() as d,patch.object(m,'DATABASE',d+'/t.db'):
        m.init_db();c=TestClient(m.app)
        r=c.post('/audit',data={'business':'Demo Ltd','email':'team@example.org','website':'https://example.org','consent':'yes','country_code':'AU'})
        assert r.status_code==200
        with m.db() as db:
            row=db.execute('SELECT country_code FROM audit_requests').fetchone()
            assert row['country_code']=='AU'
            metrics=markets.funnel_summary(db)
            assert metrics['audit_requests_by_country']==[{'country_code':'AU','count':1}]
            assert metrics['us_share_of_audit_requests_pct']==0
        bad=c.post('/audit',data={'business':'Demo Ltd','email':'team@example.org','website':'https://example.org','consent':'yes','country_code':'ZZ'})
        assert bad.status_code==422

def test_worldwide_paid_access_requires_market_clearance():
    with tempfile.TemporaryDirectory() as d,patch.object(m,'DATABASE',d+'/t.db'),patch.object(m,'payment_ready',return_value=True):
        m.init_db(); c=TestClient(m.app)
        with patch.dict(os.environ,{'ENABLED_PAID_MARKETS':'US,GB','INTERNATIONAL_MARKETS_REVIEWED':'false','PAYPAL_MARKETS_VERIFIED':'false'}):
            r=c.post('/subscribe',data={'business':'Test Ltd','email':'hello@example.org','plan':'professional','consent':'yes','country_code':'GB'})
            assert r.status_code==200 and 'No payment was taken' in r.text
            with m.db() as db:
                assert db.execute('SELECT COUNT(*) FROM tenants').fetchone()[0]==0


def test_markets_page_and_decline_persists_without_tracking():
    with tempfile.TemporaryDirectory() as d,patch.object(m,'DATABASE',d+'/t.db'):
        m.init_db(); c=TestClient(m.app)
        r=c.get('/markets')
        assert r.status_code==200 and 'United States' in r.text and 'Canada' in r.text
        c.post('/preferences/analytics',data={'choice':'decline'})
        r=c.get('/')
        assert 'Optional analytics:' not in r.text
        assert 'va_vid' not in r.cookies
        with m.db() as db:
            assert db.execute('SELECT COUNT(*) FROM growth_events').fetchone()[0]==0
