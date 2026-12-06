"""Bounded privacy-data retention. Disabled until policy reviewed and approved."""
import os
from datetime import datetime, timezone, timedelta

def enabled():
    return os.getenv('DATA_RETENTION_APPROVED','false').lower()=='true' and os.getenv('RETENTION_JOBS_ENABLED','false').lower()=='true'

def stamp(t): return t.isoformat()

def prune(conn):
    if not enabled():
        return {'enabled':False,'deleted':{}}
    now=datetime.now(timezone.utc)
    audit_days=max(30,min(int(os.getenv('AUDIT_RETENTION_DAYS','90')),730))
    lead_days=max(30,min(int(os.getenv('LEAD_RETENTION_DAYS','90')),730))
    cutoff_audit=stamp(now-timedelta(days=audit_days))
    cutoff_leads=stamp(now-timedelta(days=lead_days))
    counts={}
    conn.execute('BEGIN IMMEDIATE')
    try:
        # Only delete completed/old audit requests (do not destroy an active queued report).
        res=conn.execute("""DELETE FROM audit_reports WHERE audit_id IN (
            SELECT a.id FROM audit_requests a JOIN audit_reports r ON a.id=r.audit_id
            WHERE a.created_at<? AND r.delivery_state='sent')""",(cutoff_audit,))
        counts['completed_audit_reports']=res.rowcount
        res=conn.execute("""DELETE FROM audit_context WHERE audit_id IN (
            SELECT a.id FROM audit_requests a
            WHERE a.created_at<? AND NOT EXISTS(SELECT 1 FROM audit_reports r WHERE r.audit_id=a.id))""",(cutoff_audit,))
        counts['audit_context']=res.rowcount
        res=conn.execute("""DELETE FROM audit_requests WHERE created_at<? AND
            NOT EXISTS(SELECT 1 FROM audit_reports r WHERE r.audit_id=audit_requests.id)
            AND NOT EXISTS(SELECT 1 FROM audit_context x WHERE x.audit_id=audit_requests.id)""",(cutoff_audit,))
        counts['audit_request_contacts']=res.rowcount
        # Respect existing live tenant service data: only prune old leads where
        # the tenant is cancelled/expired/past_due; live tenant retention is a
        # contract and per-client policy decision requiring separate migration.
        res=conn.execute("""DELETE FROM leads WHERE created_at<? AND tenant_id IN
          (SELECT id FROM tenants WHERE status IN ('cancelled','expired','suspended','past_due'))""",(cutoff_leads,))
        counts['inactive_tenant_leads']=res.rowcount
        conn.execute('COMMIT')
    except Exception:
        conn.execute('ROLLBACK')
        raise
    return {'enabled':True,'deleted':counts,'policy_note':'Live paid tenants are excluded from automatic lead deletion.'}
