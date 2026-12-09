from unittest.mock import MagicMock
import psycopg
from app import supabase_probe

URI = "postgresql://postgres.example:dummy-test-password@aws-0-us-east-2.pooler.supabase.com:5432/postgres"

def test_no_configuration(monkeypatch):
    monkeypatch.delenv("SUPABASE_DATABASE_URL", raising=False)
    assert supabase_probe.check() == "not_configured"

def test_reject_wrong_port_and_host(monkeypatch):
    for uri in (URI.replace(":5432", ":6543"), URI.replace("pooler.supabase.com", "example.com")):
        monkeypatch.setenv("SUPABASE_DATABASE_URL", uri)
        connect = MagicMock()
        monkeypatch.setattr(psycopg, "connect", connect)
        assert supabase_probe.check() == "invalid_session_pooler_configuration"
        connect.assert_not_called()

def test_read_only_tls_and_schema(monkeypatch):
    monkeypatch.setenv("SUPABASE_DATABASE_URL", URI + "?sslmode=disable")
    connect = MagicMock()
    conn = connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchall.return_value = [(t, True) for t in supabase_probe.TABLES]
    monkeypatch.setattr(psycopg, "connect", connect)
    assert supabase_probe.check() == "connected_private_schema_verified"
    assert connect.call_args.kwargs["sslmode"] == "verify-full"
    assert connect.call_args.kwargs["sslrootcert"] == "system"
    assert conn.execute.call_args_list[0].args == ("SET TRANSACTION READ ONLY",)
    assert conn.execute.call_args_list[1].args == ("SET LOCAL statement_timeout = '5s'",)
    conn.execute.return_value.fetchall.return_value = []
    assert supabase_probe.check() == "schema_verification_failed"

def test_no_exception_or_secret_logging(monkeypatch, caplog):
    monkeypatch.setenv("SUPABASE_DATABASE_URL", URI)
    monkeypatch.setattr(psycopg, "connect", MagicMock(side_effect=RuntimeError(URI)))
    assert supabase_probe.run() == "connection_or_query_failed"
    assert URI not in caplog.text
    assert "dummy-test-password" not in caplog.text

def test_safe_failure_classification(monkeypatch):
    monkeypatch.setenv("SUPABASE_DATABASE_URL", URI)
    for error, expected in [
        ("password authentication failed", "authentication_failed"),
        ("certificate verify failed", "tls_verification_failed"),
        ("could not translate host name", "dns_resolution_failed"),
        ("connection timed out", "network_or_timeout"),
    ]:
        monkeypatch.setattr(psycopg, "connect", MagicMock(side_effect=RuntimeError(error)))
        assert supabase_probe.check() == expected


def test_project_ca_retains_hostname_verification(monkeypatch, tmp_path):
    ca = tmp_path / "supabase-ca.crt"
    ca.write_text("test fixture only")
    monkeypatch.setattr(supabase_probe, "SUPABASE_CA", ca)
    monkeypatch.setenv("SUPABASE_DATABASE_URL", URI + "?sslmode=disable")
    connect = MagicMock()
    conn = connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchall.return_value = [(t, True) for t in supabase_probe.TABLES]
    monkeypatch.setattr(psycopg, "connect", connect)
    assert supabase_probe.check() == "connected_private_schema_verified"
    assert connect.call_args.kwargs["sslrootcert"] == str(ca)
    assert connect.call_args.kwargs["sslmode"] == "verify-full"
