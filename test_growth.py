import os
import sqlite3
import tempfile
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import growth
from app import main as m


def test_pseudonymous_cookie_and_audit_conversion():
    with tempfile.TemporaryDirectory() as d:
        with patch.object(m, 'DATABASE', d + '/test.db'):
            m.init_db()
            client = TestClient(m.app)
            page = client.get('/')
            assert 'va_vid' not in page.cookies
            assert client.post('/preferences/analytics', data={'choice':'accept'}).status_code in (200,303)
            page = client.get('/')
            assert page.status_code == 200
            assert 'va_vid' in page.cookies
            assert 'va_home_variant' in page.cookies
            first = client.get('/')
            assert first.status_code == 200
            # Reload must not inflate the unique visitor metrics.
            with m.db() as c:
                snapshot = growth.metrics(c)
                assert sum(v['views'] for v in snapshot['variant_metrics'].values()) == 1
                assert sum(v['audits'] for v in snapshot['variant_metrics'].values()) == 0
                # Pseudonymous events must never store raw user names or contact information.
                assert '@' not in str(c.execute('SELECT * FROM growth_events').fetchall())
            response = client.post('/audit', data={'email':'owner@example.com','business':'Demo Business','website':'https://example.com','consent':'yes'})
            assert response.status_code == 200
            with m.db() as c:
                snapshot = growth.metrics(c)
                assert sum(v['audits'] for v in snapshot['variant_metrics'].values()) == 1
                assert 'owner@example.com' not in str([tuple(r) for r in c.execute('SELECT * FROM growth_events')])
            client.post('/audit', data={'email':'owner@example.com','business':'Demo Business','website':'https://example.com','consent':'yes'})
            with m.db() as c:
                assert sum(v['audits'] for v in growth.counts(c).values()) == 1


def test_privileged_api_is_closed_without_strong_secret():
    with tempfile.TemporaryDirectory() as d:
        with patch.object(m, 'DATABASE', d + '/test.db'), patch.dict(os.environ, {'GROWTH_OPS_SECRET':'short'}):
            m.init_db()
            client=TestClient(m.app)
            assert client.get('/internal/growth/status').status_code==403
            assert client.get('/internal/growth/status',headers={'x-vayrai-ops-key':'short'}).status_code==403
            assert client.post('/internal/growth/optimize',headers={'x-vayrai-ops-key':'short'}).status_code==403


def seed(c, variant, n, wins):
    # Use deterministic identifiers so test view and audit events have the same actor.
    for i in range(n):
        actor=f'{variant}-visitor-{i:04d}-sample-test'
        growth.add_event(c, 'landing_view', actor, variant=variant, experiment=growth.EXPERIMENT)
        if i < wins:
            growth.add_event(c, 'audit_requested', actor, variant=variant, experiment=growth.EXPERIMENT,require_impression=True)


def test_optimizer_does_not_make_unsupported_changes():
    with tempfile.TemporaryDirectory() as d:
        conn=sqlite3.connect(d+'/t.db')
        conn.row_factory=sqlite3.Row
        growth.initialize(conn)
        assert growth.optimize(conn,allow_change=False)['changed'] is False
        assert growth.optimize(conn,allow_change=True)['changed'] is False
        seed(conn, 'A', 160, 11)
        seed(conn, 'B', 160, 13)
        out=growth.optimize(conn,allow_change=True)
        assert out['changed'] is False
        assert growth.metrics(conn)['traffic_to_B_pct']==50
        conn.close()


def test_optimizer_promotes_only_strong_winner_and_then_stops():
    with tempfile.TemporaryDirectory() as d:
        conn=sqlite3.connect(d+'/t.db')
        conn.row_factory=sqlite3.Row
        growth.initialize(conn)
        seed(conn, 'A', 250, 6)
        seed(conn, 'B', 250, 66)
        out=growth.optimize(conn,allow_change=True)
        assert out['changed'] is True and out['winner']=='B'
        assert out['new_B_traffic_share_pct']==80
        again=growth.optimize(conn,allow_change=True)
        assert again['changed'] is False
        assert conn.execute('SELECT COUNT(*) FROM growth_decisions').fetchone()[0]==1
        conn.close()


def test_delivery_guardrail_pauses_optimization():
    with tempfile.TemporaryDirectory() as d:
        conn=sqlite3.connect(d+'/t.db')
        conn.row_factory=sqlite3.Row
        growth.initialize(conn)
        seed(conn,'A',250,6)
        seed(conn,'B',250,66)
        for i in range(4):growth.add_event(conn,'client_alert_failed',f'failed-message-{i}')
        for i in range(20):growth.add_event(conn,'client_alert_delivered',f'sent-message-{i}')
        out=growth.optimize(conn,allow_change=True)
        assert out['action']=='paused'
        assert growth.metrics(conn)['state']=='paused'
        conn.close()


def test_verified_sales_count_revenue_not_checkout_redirect():
    with tempfile.TemporaryDirectory() as d:
        with patch.object(m,'DATABASE',d+'/test.db'):
            m.init_db()
            client=TestClient(m.app)
            with m.db() as c:
                c.execute('INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id,public_id) VALUES(?,?,?,?,?,?,?,?)',('g1','owner@example.com','Good Demo','professional','pending',m.iso(),'SUB-ONE','public-good'))
            assert client.get('/checkout-return').status_code==200
            with m.db() as c:
                assert growth.metrics(c)['verified_payments_gross_usd']==0
            event={'id':'valid-test-payment-1','create_time':m.iso(),'event_type':'PAYMENT.SALE.COMPLETED','resource':{'id':'SALE-ONE','billing_agreement_id':'SUB-ONE','amount':{'total':'300.00','currency':'USD'}}}
            with patch.object(m,'verify_paypal_event',new=AsyncMock(return_value=True)),patch.object(m,'issue_portal_link',return_value=True):
                assert client.post('/paypal/webhook',json=event).status_code==200
                assert client.post('/paypal/webhook',json=event).json()['duplicate'] is True
            with m.db() as c:
                assert growth.metrics(c)['verified_payments_gross_usd']==300
            renewal=dict(event,id='valid-test-payment-2',resource={**event['resource'],'id':'SALE-TWO'})
            with patch.object(m,'verify_paypal_event',new=AsyncMock(return_value=True)):
                assert client.post('/paypal/webhook',json=renewal).status_code==200
            with m.db() as c:
                assert growth.metrics(c)['verified_payments_gross_usd']==600


def test_rollback_on_large_decline_after_sufficient_new_traffic():
    with tempfile.TemporaryDirectory() as d:
        conn=sqlite3.connect(d+'/t.db')
        conn.row_factory=sqlite3.Row
        growth.initialize(conn)
        seed(conn,'A',250,6)
        seed(conn,'B',250,66)
        out=growth.optimize(conn,allow_change=True)
        assert out['winner']=='B'
        # New visiting audience after promotion with zero new conversions.
        for i in range(180):
            growth.add_event(conn, 'landing_view',f'B-post-visitor-{i:04d}',variant='B',experiment=growth.EXPERIMENT)
        # Reset updated_at to a just-before-new-impressions timestamp for stable millisecond ordering
        from datetime import datetime, timezone, timedelta
        baseline_at=(growth.utcnow()-timedelta(seconds=2)).isoformat()
        conn.execute('UPDATE growth_experiments SET updated_at=? WHERE experiment=?',(baseline_at,growth.EXPERIMENT))
        # New audience all recorded after timestamp, original seed events also recent:
        # treat old events as before baseline to isolate post promotion measurements.
        conn.execute('UPDATE growth_events SET created_at=? WHERE actor_hash NOT IN (SELECT actor_hash FROM growth_events WHERE event_name="landing_view" AND id>500)', ((growth.utcnow()-timedelta(days=5)).isoformat(),))
        result=growth.optimize(conn,allow_change=True)
        assert result['action']=='rollback_and_pause'
        assert growth.metrics(conn)['state']=='paused'
        assert growth.metrics(conn)['traffic_to_B_pct']==50
        conn.close()
