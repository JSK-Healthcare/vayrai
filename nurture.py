"""Opt-in only, double-confirmed educational drip for US prospects.

No purchased lists, cold email, undisclosed sender or unsupervised AI-written
marketing. Messages are fixed, reviewed text; capped. Unsubscribe is one click.
"""
import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

SCHEMA='''
CREATE TABLE IF NOT EXISTS marketing_contacts (
 email TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'pending',
 confirmation_hash TEXT, confirmation_expires_at TEXT,
 unsubscribe_hash TEXT NOT NULL UNIQUE,
 consent_at TEXT NOT NULL, confirmed_at TEXT, unsubscribed_at TEXT,
 step INTEGER NOT NULL DEFAULT 0, next_step_at TEXT,
 confirmation_state TEXT NOT NULL DEFAULT 'pending', confirmation_sent_at TEXT);
CREATE TABLE IF NOT EXISTS marketing_sends (
 id TEXT PRIMARY KEY, email TEXT NOT NULL, step INTEGER NOT NULL,
 sent_at TEXT NOT NULL, UNIQUE(email,step));
'''

STEPS=[
  ('Three places business enquiries get lost',
   'Check whether your website forms reach a monitored inbox, whether customers receive an accurate acknowledgement, and whether enquiries are followed through. These are practical starting points, not findings about your company.'),
  ('A simple lead-response automation checklist',
   'Start by consolidating enquiry capture, assigning responsibility, recording follow-through and offering genuine booking availability. Respect opt-outs and avoid invented results. Automate only the parts you can measure reliably.'),
  ('Is it time to automate your enquiry process?',
   'Before buying automation, check your monthly enquiry volume, missed messages, response times and client service goals. A small tested workflow is usually a better starting point than an unbounded all-in-one AI promise.'),
]

def utcnow(): return datetime.now(timezone.utc)
def stamp(t=None): return (t or utcnow()).isoformat()
def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def flag(k): return os.getenv(k,'false').lower()=='true'

def optout_token(email):
    secret=os.getenv('MARKETING_OPT_OUT_SECRET','')
    if len(secret)<32 or secret.startswith('REPLACE_'): return None
    return hmac.new(secret.encode(),email.lower().encode(),hashlib.sha256).hexdigest()

def setup(conn): conn.executescript(SCHEMA)

def register(conn,email):
    """Only call following a distinct optional marketing consent checkbox."""
    old=conn.execute('SELECT status FROM marketing_contacts WHERE email=?',(email,)).fetchone()
    if old and old['status'] in ('confirmed','unsubscribed'):
        return None # Never silently resubscribe somebody who opted out.
    # For an already-pending address re-use the pending flow without token spam.
    if old:
        return None
    unsubscribe=optout_token(email)
    if not unsubscribe:
        return None
    token=secrets.token_urlsafe(32)
    conn.execute('''INSERT INTO marketing_contacts(email,confirmation_hash,confirmation_expires_at,unsubscribe_hash,consent_at)
                    VALUES(?,?,?,?,?)''',(email,digest(token),stamp(utcnow()+timedelta(days=3)),digest(unsubscribe),stamp()))
    # Do not store raw tokens in the job queue. Confirmation links need to be
    # sent only after the token is generated; use a separate encrypted/secured
    # email provider in production for persistent outbox payloads. This starter
    # instead puts token only in a short-lived opaque job payload; DB access
    # must be trusted and encrypted at rest before public service.
    return token


def confirmation_message(email,token,site):
    return (f'You asked VAYRAI to send a small sequence of educational messages.\n\n'
            f'Confirm your subscription here (expires in 72 hours):\n'
            f'{site}/optin/confirm?token={quote(token)}\n\n'
            "If you did not request this, ignore the message. No marketing will be sent unless you confirm.")


def confirm(conn,token):
    if not isinstance(token,str) or len(token)<30 or len(token)>180:
        return False
    row=conn.execute('SELECT email,status,confirmation_expires_at FROM marketing_contacts WHERE confirmation_hash=?',(digest(token),)).fetchone()
    if not row or row['status']!='pending':
        return False
    try:
        if datetime.fromisoformat(row['confirmation_expires_at'])<utcnow():
            return False
    except (ValueError,TypeError):
        return False
    conn.execute('''UPDATE marketing_contacts SET status='confirmed',confirmed_at=?,next_step_at=?,confirmation_hash=NULL WHERE email=? AND status='pending' ''',
                 (stamp(),stamp(),row['email']))
    return True


def unsubscribe(conn,token):
    if not isinstance(token,str) or len(token)<30 or len(token)>180:
        return False
    row=conn.execute('SELECT email FROM marketing_contacts WHERE unsubscribe_hash=?',(digest(token),)).fetchone()
    if not row:
        return False
    conn.execute("UPDATE marketing_contacts SET status='unsubscribed',unsubscribed_at=?,next_step_at=NULL WHERE email=?",(stamp(),row['email']))
    return True


def due(conn,limit=10):
    limit=max(1,min(limit,25))
    return [dict(x) for x in conn.execute("SELECT email,step FROM marketing_contacts WHERE status='confirmed' AND step<? AND next_step_at<=? ORDER BY next_step_at LIMIT ?",(len(STEPS),stamp(),limit))]


def send_confirmation(conn,email,token,site,send_mail):
    conn.execute('BEGIN IMMEDIATE')
    r=conn.execute('SELECT confirmation_hash,confirmation_state,confirmation_expires_at,status FROM marketing_contacts WHERE email=?',(email,)).fetchone()
    if not r or r['status']!='pending' or not secrets.compare_digest(r['confirmation_hash'] or '',digest(token)) or datetime.fromisoformat(r['confirmation_expires_at'])<=utcnow():
        conn.execute('ROLLBACK')
        raise ValueError('Invalid or expired marketing confirmation task')
    if r['confirmation_state']!='pending':
        conn.execute('COMMIT')
        return 'already_attempted'
    conn.execute("UPDATE marketing_contacts SET confirmation_state='sending' WHERE email=?",(email,))
    conn.execute('COMMIT')
    ok=send_mail(email,'Please confirm your VAYRAI updates',confirmation_message(email,token,site))
    if ok:
        conn.execute("UPDATE marketing_contacts SET confirmation_state='sent',confirmation_sent_at=? WHERE email=?",(stamp(),email))
        return 'sent'
    conn.execute("UPDATE marketing_contacts SET confirmation_state='unknown' WHERE email=?",(email,))
    raise RuntimeError('Confirmation delivery uncertain; manual review required')


def send_step(conn,email,step,site,send_mail,physical_address):
    if not 0<=step<len(STEPS): raise ValueError('Invalid campaign step')
    conn.execute('BEGIN IMMEDIATE')
    r=conn.execute('SELECT email,status,step,unsubscribe_hash FROM marketing_contacts WHERE email=?',(email,)).fetchone()
    if not r or r['status']!='confirmed' or r['step']!=step:
        conn.execute('ROLLBACK')
        return 'not_eligible'
    # Stable HMAC-derived opt-out tokens keep every previous email's
    # unsubscribe link working; raw tokens are never stored in the database.
    unsubscribe_token=optout_token(email)
    if not unsubscribe_token or not secrets.compare_digest(digest(unsubscribe_token),r['unsubscribe_hash']):
        conn.execute('ROLLBACK')
        raise RuntimeError('Stable opt-out secret missing or rotated unexpectedly')
    conn.execute('UPDATE marketing_contacts SET next_step_at=NULL WHERE email=?',(email,))
    conn.execute('COMMIT')
    title,content=STEPS[step]
    body=(content+'\n\nExplore VAYRAI: '+site+'/#pricing\n\n'
          'VAYRAI | Educational marketing email\n'
          +physical_address+'\nUnsubscribe immediately: '+site+'/optin/unsubscribe?token='+quote(unsubscribe_token)+'\n')
    if send_mail(email,title,body):
        next_time=stamp(utcnow()+timedelta(days=7)) if step+1<len(STEPS) else None
        conn.execute('UPDATE marketing_contacts SET step=?,next_step_at=? WHERE email=? AND status=\'confirmed\'',(step+1,next_time,email))
        conn.execute('INSERT OR IGNORE INTO marketing_sends(id,email,step,sent_at) VALUES(?,?,?,?)',(uuid.uuid4().hex,email,step,stamp()))
        return 'sent'
    raise RuntimeError('Marketing email outcome uncertain. Contact paused; no automatic retry')
