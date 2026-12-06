"""VAYRAI Growth OS: privacy-minimised measurements and tightly bounded optimisations.

Autonomous decisions are restricted to traffic allocation between two fixed,
pre-reviewed homepage messages. This module has no payment, email, ads, or
publishing powers.
"""
import hashlib
import math
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

EXPERIMENT = "homepage_message_v1"
EVENTS = frozenset({"landing_view", "audit_requested", "subscription_paid", "client_lead_received", "client_alert_delivered", "client_alert_failed"})
ANON_RE = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
SCHEMA = """
CREATE TABLE IF NOT EXISTS growth_experiments (
 experiment TEXT PRIMARY KEY,
 b_share_percent INTEGER NOT NULL DEFAULT 50 CHECK (b_share_percent BETWEEN 10 AND 90),
 state TEXT NOT NULL DEFAULT 'testing' CHECK (state IN ('testing','promoted','paused')),
 updated_at TEXT,
 last_decision TEXT,
 last_winner TEXT NOT NULL DEFAULT '',
 baseline_win_rate REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS growth_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 event_name TEXT NOT NULL,
 experiment TEXT NOT NULL DEFAULT '',
 variant TEXT NOT NULL DEFAULT '',
 actor_hash TEXT NOT NULL,
 plan TEXT NOT NULL DEFAULT '',
 amount_cents INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL,
 UNIQUE(event_name, experiment, actor_hash));
CREATE INDEX IF NOT EXISTS ix_growth_events_created ON growth_events(created_at);
CREATE TABLE IF NOT EXISTS growth_decisions (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 experiment TEXT NOT NULL,
 action TEXT NOT NULL,
 reason TEXT NOT NULL,
 created_at TEXT NOT NULL);
"""

def utcnow():
    return datetime.now(timezone.utc)

def stamp():
    return utcnow().isoformat()

def initialize(conn):
    conn.executescript(SCHEMA)
    conn.execute("INSERT OR IGNORE INTO growth_experiments(experiment,b_share_percent,state) VALUES(?,50,'testing')", (EXPERIMENT,))

def new_visitor():
    return secrets.token_urlsafe(24)

def visitor_ok(value):
    return isinstance(value,str) and bool(ANON_RE.fullmatch(value))

def anonymize(value):
    if not visitor_ok(value):
        return None
    return hashlib.sha256(value.encode('utf-8')).hexdigest()

def choose_variant(conn, visitor):
    """Stable assignment for new visitors using server-selected allocation."""
    if not visitor_ok(visitor):
        raise ValueError("Invalid anonymous visitor ID")
    row=conn.execute("SELECT b_share_percent FROM growth_experiments WHERE experiment=?",(EXPERIMENT,)).fetchone()
    share=int(row["b_share_percent"] if row else 50)
    bucket=int.from_bytes(hashlib.sha256((EXPERIMENT+visitor).encode()).digest()[:4], 'big')%100
    return 'B' if bucket < share else 'A'

def add_event(conn, name, actor, variant='', experiment='', plan='', amount_cents=0, require_impression=False):
    """Only approved events; never store raw visitor IDs, lead details or email addresses."""
    if name not in EVENTS:
        raise ValueError('Unknown event')
    if not isinstance(actor,str) or len(actor)>180 or len(actor)<5:
        raise ValueError('Invalid actor')
    if variant not in ('','A','B'):
        raise ValueError('Invalid experiment variant')
    actor_hash=hashlib.sha256(actor.encode()).hexdigest()
    if require_impression:
        existing=conn.execute("SELECT 1 FROM growth_events WHERE event_name='landing_view' AND experiment=? AND variant=? AND actor_hash=?",(EXPERIMENT, variant, actor_hash)).fetchone()
        if not existing:
            return False
    result=conn.execute("INSERT OR IGNORE INTO growth_events(event_name,experiment,variant,actor_hash,plan,amount_cents,created_at) VALUES(?,?,?,?,?,?,?)",(name,experiment,variant,actor_hash,plan,int(amount_cents),stamp()))
    return result.rowcount>0

def wilson_bounds(successes, total, z=1.96):
    if total<=0: return (0.0,1.0)
    p=successes/total
    denom=1+z*z/total
    centre=(p+z*z/(2*total))/denom
    span=(z*math.sqrt(p*(1-p)/total+z*z/(4*total*total)))/denom
    return (max(0.0,centre-span),min(1.0,centre+span))

def counts(conn, days=30, since=None):
    since=since or (utcnow()-timedelta(days=days)).isoformat()
    matrix={v:{'views':0,'audits':0,'rate':0.0,'wilson':[0.0,1.0]} for v in ('A','B')}
    rows=conn.execute("SELECT variant,event_name,COUNT(*) AS n FROM growth_events WHERE experiment=? AND created_at>=? GROUP BY variant,event_name",(EXPERIMENT,since)).fetchall()
    for row in rows:
        if row['variant'] not in matrix: continue
        if row['event_name']=='landing_view': matrix[row['variant']]['views']=int(row['n'])
        if row['event_name']=='audit_requested': matrix[row['variant']]['audits']=int(row['n'])
    for v in matrix.values():
        v['rate']=round(v['audits']/v['views'],5) if v['views'] else 0.0
        v['wilson']=[round(x,5) for x in wilson_bounds(v['audits'],v['views'])]
    return matrix

def metrics(conn):
    window=(utcnow()-timedelta(days=30)).isoformat()
    rows=conn.execute('SELECT event_name,COUNT(*) n,COALESCE(SUM(amount_cents),0) value FROM growth_events WHERE created_at>=? GROUP BY event_name',(window,)).fetchall()
    event_totals={r['event_name']:int(r['n']) for r in rows}
    gross_cents=sum(int(r['value']) for r in rows if r['event_name']=='subscription_paid')
    exp=conn.execute('SELECT * FROM growth_experiments WHERE experiment=?',(EXPERIMENT,)).fetchone()
    return {'window_days':30,'experiment':EXPERIMENT,'variant_metrics':counts(conn),'traffic_to_B_pct':int(exp['b_share_percent']),'state':exp['state'],'last_decision':exp['last_decision'],'events':event_totals,'verified_payments_gross_usd':round(gross_cents/100,2),'money_note':'Gross verified payment events, NOT profit, MRR or refunded-adjusted revenue','client_notice_delivery_rate':round(event_totals.get('client_alert_delivered',0)/(event_totals.get('client_alert_delivered',0)+event_totals.get('client_alert_failed',0)),4) if event_totals.get('client_alert_delivered',0)+event_totals.get('client_alert_failed',0)>0 else None}

def optimize(conn, allow_change=False):
    """One bounded, statistical promotion; never rewrite creative, prices or budgets."""
    row=conn.execute('SELECT * FROM growth_experiments WHERE experiment=?',(EXPERIMENT,)).fetchone()
    if not allow_change:
        return {'changed':False,'reason':'Automatic changes disabled (GROWTH_AUTO_OPTIMIZE=false)'}
    if row['state']=='promoted':
        winner=row['last_winner']
        if winner not in ('A','B') or not row['updated_at']:
            return {'changed':False,'reason':'Promoted experiment has no valid baseline; no automatic change'}
        recent=counts(conn,since=row['updated_at'])[winner]
        if recent['views']<150:
            return {'changed':False,'reason':'Monitoring promoted variant; insufficient post-change evidence to consider rollback'}
        # A substantial observed regression triggers a conservative traffic rollback.
        # It is not proof of cause; the pause allows an owner to investigate.
        if recent['rate']<float(row['baseline_win_rate'])*0.50:
            reason=f'Post-promotion {winner} conversion rate declined below 50% of pre-promotion baseline after 150+ views'
            conn.execute("UPDATE growth_experiments SET b_share_percent=50,state='paused',updated_at=?,last_decision=? WHERE experiment=?",(stamp(),reason,EXPERIMENT))
            conn.execute('INSERT INTO growth_decisions(experiment,action,reason,created_at) VALUES(?,?,?,?)',(EXPERIMENT,'rollback_and_pause',reason,stamp()))
            return {'changed':True,'action':'rollback_and_pause','reason':reason}
        return {'changed':False,'reason':'Promoted experiment performing above rollback threshold; no new change'}
    if row['state']!='testing' or row['b_share_percent']!=50:
        return {'changed':False,'reason':'Experiment is paused or has a nonstandard allocation; no automatic change'}
    samples=counts(conn,days=30)
    a,b=samples['A'],samples['B']
    min_views=max(120,int(os.getenv('GROWTH_MIN_VIEWS_PER_VARIANT','150')))
    if min(a['views'],b['views'])<min_views:
        return {'changed':False,'reason':f'Insufficient evidence: minimum {min_views} views per arm','data':samples}
    if max(a['audits'],b['audits'])<10:
        return {'changed':False,'reason':'Need at least 10 verified form submissions in winning arm','data':samples}
    # Avoid optimising while the core customer's notification service is degraded.
    m=metrics(conn)
    n_success=m['events'].get('client_alert_delivered',0)
    n_fail=m['events'].get('client_alert_failed',0)
    if n_fail>=3 and n_success/(n_fail+n_success)<0.98:
        conn.execute("UPDATE growth_experiments SET state='paused',last_decision=? WHERE experiment=?",('Paused: delivery reliability below 98%',EXPERIMENT))
        conn.execute('INSERT INTO growth_decisions(experiment,action,reason,created_at) VALUES(?,?,?,?)',(EXPERIMENT,'pause','Delivery reliability below 98%',stamp()))
        return {'changed':True,'action':'paused','reason':'Customer notification delivery below 98%; do not optimise traffic'}
    if b['wilson'][0]>a['wilson'][1]:
        winner='B'
    elif a['wilson'][0]>b['wilson'][1]:
        winner='A'
    else:
        return {'changed':False,'reason':'No statistically convincing winner (nonoverlapping 95% Wilson intervals required)','data':samples}
    share=80 if winner=='B' else 20
    reason=f'{winner} has a demonstrably higher 30-day opted-in audit conversion rate; bounded to 80/20 traffic allocation'
    conn.execute('UPDATE growth_experiments SET b_share_percent=?,state=?,updated_at=?,last_decision=?,last_winner=?,baseline_win_rate=? WHERE experiment=?',(share,'promoted',stamp(),reason,winner,samples[winner]['rate'],EXPERIMENT))
    conn.execute('INSERT INTO growth_decisions(experiment,action,reason,created_at) VALUES(?,?,?,?)',(EXPERIMENT,'promote',reason,stamp()))
    return {'changed':True,'action':'promote','winner':winner,'new_B_traffic_share_pct':share,'reason':reason,'data':samples}

def prune(conn):
    cutoff=(utcnow()-timedelta(days=90)).isoformat()
    return conn.execute('DELETE FROM growth_events WHERE created_at<?',(cutoff,)).rowcount
