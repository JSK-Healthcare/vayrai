"""Read-only Supabase staging connectivity check; never changes the active database."""
import logging
import os
import re
from pathlib import Path

LOG = logging.getLogger("uvicorn.error")
SUPABASE_CA = Path("/etc/secrets/supabase-ca.crt")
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
    phase = "configuration"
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
        phase = "connection"
        with psycopg.connect(host=host, port=5432, dbname="postgres", user=user,
                             password=password, sslmode="verify-full",
                             sslrootcert=str(SUPABASE_CA) if SUPABASE_CA.is_file() else "system",
                             connect_timeout=5, application_name="vayrai-staging-probe",
                             prepare_threshold=None) as conn:
            phase = "query"
            conn.execute("SET TRANSACTION READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '5s'")
            rows = dict(conn.execute(QUERY).fetchall())
            if not all(rows.get(table) is True for table in TABLES):
                return "schema_verification_failed"
        return "connected_private_schema_verified"
    except Exception as exc:
        # Classify internally, but never emit the original exception or any credential.
        message = str(exc).lower()
        state = getattr(exc, "sqlstate", None)
        if phase == "configuration":
            return "invalid_connection_configuration"
        if state in ("28P01", "28000") or any(t in message for t in
                ("password authentication failed", "authentication failed", "tenant or user not found")):
            return "authentication_failed"
        if any(t in message for t in ("certificate", "ssl", "tls", "rootcert")):
            return "tls_verification_failed"
        if any(t in message for t in ("could not translate host", "name resolution", "getaddrinfo")):
            return "dns_resolution_failed"
        if any(t in message for t in ("timeout", "timed out", "connection refused", "network is unreachable")):
            return "network_or_timeout"
        if phase == "query":
            return "read_only_query_failed"
        return "connection_or_query_failed"

def run():
    status = check()
    if status != "not_configured":
        LOG.info("VAYRAI_SUPABASE_PROBE status=%s", status)
    return status
