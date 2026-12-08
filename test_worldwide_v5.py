"""Regression checks for global reach without blanket PayPal assertions."""
import os
import tempfile
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import markets
from app import main as m
from scripts import preflight


def test_worldwide_iso_catalog_and_priority():
    assert len(markets.COUNTRY_CODES)==249
    opts=markets.country_options()
    assert opts[0]['code']=='US'
    assert opts[0]['tier']=='primary'
    assert len(opts)==250 and opts[-1]['code']=='OTHER'
    for code in ('BR','DE','JP','AE','EG','FJ','ZA','CA','GB','AU','NZ','IN'):
        assert markets.normalize_country(code.lower())==code
    assert markets.normalize_country('OTHER')=='OTHER'


def test_verified_global_requires_double_real_country_allowlist_and_flags():
    values={'PAID_MARKET_MODE':'verified_global',
         'PAYPAL_BUYER_MARKETS_VERIFIED':'US,CA,AU,JP',
         'COMPLIANCE_PAID_MARKETS_APPROVED':'US,CA,GB,JP',
         'BLOCKED_PAID_MARKETS':'JP',
         'INTERNATIONAL_MARKETS_REVIEWED':'true','PAYPAL_MARKETS_VERIFIED':'true'}
    with patch.dict(os.environ,values):
        assert markets.allowed_paid_markets()=={'US','CA'}
        assert markets.checkout_country_enabled('CA')
        assert not markets.checkout_country_enabled('JP')
        assert not markets.checkout_country_enabled('OTHER')
    for flag in ('INTERNATIONAL_MARKETS_REVIEWED','PAYPAL_MARKETS_VERIFIED'):
        with patch.dict(os.environ,{**values,flag:'false'}):
            assert markets.allowed_paid_markets()==set()
    with patch.dict(os.environ,{**values,'PAYPAL_BUYER_MARKETS_VERIFIED':'*'}):
        assert markets.allowed_paid_markets()==set()
    with patch.dict(os.environ,{**values,'COMPLIANCE_PAID_MARKETS_APPROVED':'XX'}):
        assert markets.allowed_paid_markets()==set()
    with patch.dict(os.environ,{**values,'BLOCKED_PAID_MARKETS':'JP,??'}):
        assert markets.allowed_paid_markets()==set()


def test_international_audit_accepts_countries_without_payment_config():
    with tempfile.TemporaryDirectory() as tmp,patch.object(m,'DATABASE',tmp+'/v.db'):
        m.init_db()
        c=TestClient(m.app)
        r=c.post('/audit',data={'business':'Demo Global','email':'client@example.com',
             'website':'https://example.com','consent':'yes','country_code':'JP'})
        assert r.status_code==200
        with m.db() as con:
            assert con.execute('select country_code from audit_requests').fetchone()[0]=='JP'


def test_market_block_avoids_paypal_api_or_tenant_creation():
    with tempfile.TemporaryDirectory() as tmp,patch.object(m,'DATABASE',tmp+'/v.db'),patch.object(m,'payment_ready',return_value=True):
        m.init_db();c=TestClient(m.app)
        flags={'PAID_MARKET_MODE':'verified_global','PAYPAL_BUYER_MARKETS_VERIFIED':'US,CA',
         'COMPLIANCE_PAID_MARKETS_APPROVED':'US','INTERNATIONAL_MARKETS_REVIEWED':'true',
         'PAYPAL_MARKETS_VERIFIED':'true'}
        with patch.dict(os.environ,flags):
            resp=c.post('/subscribe',data={'business':'Demo','email':'x@example.com','plan':'professional',
                                        'consent':'yes','country_code':'CA'})
            assert resp.status_code==200 and 'No payment was taken' in resp.text
        with m.db() as con:
            assert con.execute('SELECT count(*) FROM tenants').fetchone()[0]==0


def test_default_preview_preflight_global_checkout_stays_closed():
    with patch.dict(os.environ,{'PAID_MARKET_MODE':'verified_global','BILLING_CHECKOUT_ENABLED':'false',
       'PAYPAL_BUYER_MARKETS_VERIFIED':'','COMPLIANCE_PAID_MARKETS_APPROVED':'',
       'INTERNATIONAL_MARKETS_REVIEWED':'false','PAYPAL_MARKETS_VERIFIED':'false'}):
        assert markets.allowed_paid_markets()==set()
        assert not preflight.inspect()['ready_for_real_customers']
        assert not m.payment_ready()
