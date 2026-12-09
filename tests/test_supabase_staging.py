"""Non-executable safeguards for the staged PostgreSQL schema.

This does not test a real Supabase project, connectivity, or a database restore.
Those tests require a connected staging project.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SQL=ROOT/"supabase/migrations/20261208_000001_vayrai_private_core.sql"

def test_staging_supabase_migration_is_private_and_rls_protected():
    text=SQL.read_text()
    tables=("tenants","audit_requests","leads","webhook_events",
            "payment_receipts","growth_director_cycles","growth_director_drafts")
    assert "CREATE SCHEMA IF NOT EXISTS vayrai_private" in text
    assert "REVOKE ALL ON SCHEMA vayrai_private FROM PUBLIC, anon, authenticated" in text
    assert "REVOKE ALL ON ALL TABLES IN SCHEMA vayrai_private FROM PUBLIC, anon, authenticated" in text
    for t in tables:
        assert f"CREATE TABLE IF NOT EXISTS vayrai_private.{t} (" in text
        assert f"ALTER TABLE vayrai_private.{t} ENABLE ROW LEVEL SECURITY" in text
    assert "GRANT SELECT TO anon" not in text
    assert "GRANT ALL ON SCHEMA" not in text
    assert "CREATE TABLE public." not in text
    assert "UPDATE tenants SET status='active'" not in text

def test_supabase_staging_has_no_automatic_sqlite_cutover():
    main=(ROOT/"app/main.py").read_text()
    requirements=(ROOT/"requirements.txt").read_text()
    assert "sqlite3.connect(DATABASE" in main
    assert "SUPABASE_DATABASE_URL" not in main
    assert "psycopg[binary]==" in requirements
    assert "supabase_probe.run" in main
    assert "psycopg.connect" not in main
    assert "SUPABASE_DATABASE_URL" in (ROOT/"docs/SUPABASE_MIGRATION_READINESS.md").read_text()
