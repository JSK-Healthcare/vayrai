"""Read-only Supabase staging connectivity check; never changes the active database."""
import logging
import os
import re

LOG = logging.getLogger("uvicorn.error")
TABLES = frozenset(("tenants", "audit_requests", "leads", "webhook_events",
                    "payment_receipts", "growth_director_cycles", "growth_director_drafts"))
QUERY = """
SELECT c.relname, c.relrowsecurity
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'vayrai_private' AND c.relkind = 'r'
"""

def check():
    """Report a fixed status only. Do not log credentials, exceptions or row data."""
    uri = os.getenv("SUPABASE_DATABASE_URL", "").strip()
    if not uri:
        return "not_configured"
    try:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        parts = conninfo_to_dict(uri)
        host = parts.get("host", "")
        user = parts.get("user", "")
        password = parts.get("password", "")
        if (not re.fullmatch(r"aws-[a-z0-9-]+\.pooler\.supabase\.com", host)
                or parts.get("port") != "5432"
                or parts.get("dbname") != "postgres"
                or not re.fullmatch(r"[a-zA-Z0-9_]+\.[a-z0-9]+", user)
                or not password or password == "[YOUR-PASSWORD]"):
            return "invalid_session_pooler_configuration"
        # Explicit parameters prevent URI options from weakening TLS or changing the host.
        with psycopg.connect(host=host, port=5432, dbname="postgres", user=user,
                             password=password, sslmode="verify-full", sslrootcert="system",
                             connect_timeout=5, application_name="vayrai-staging-probe",
                             prepare_threshold=None) as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '5s'")
            rows = dict(conn.execute(QUERY).fetchall())
            if not all(rows.get(table) is True for table in TABLES):
                return "schema_verification_failed"
        return "connected_private_schema_verified"
    except Exception:
        # Even connection exception messages can contain sensitive configuration.
        return "connection_or_query_failed"

def run():
    status = check()
    if status != "not_configured":
        LOG.info("VAYRAI_SUPABASE_PROBE status=%s", status)
    return status
