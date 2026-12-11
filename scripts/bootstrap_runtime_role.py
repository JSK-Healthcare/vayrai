"""One-time private credential bootstrap for the pre-created least-privilege role.
Runs only in isolated pilot; never outputs credentials or changes admin password.
"""
import json
import os
import secrets
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from cryptography.fernet import Fernet
from app.postgres_stage import open_connection, credential_path, restricted_params, RUNTIME_ROLE, PROJECT

def run():
    if (os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_pilot" or
            os.getenv("BILLING_CHECKOUT_ENABLED")!="false" or os.getenv("NEXUS_PUBLIC_DEMO_ONLY")!="true"):
        raise RuntimeError("Pilot required")
    path=credential_path()
    if path.exists():
        with open_connection(restricted_params(),restricted=True):
            pass
        print("VAYRAI_RUNTIME_ROLE existing_credential_verified",flush=True)
        return
    phase="admin_connection"
    p=conninfo_to_dict(os.environ["SUPABASE_DATABASE_URL"].strip())
    c=open_connection(p)
    enabled=False
    temporary=path.with_name(path.name+".pending")
    try:
        phase="role_precheck"
        row=c.execute("SELECT rolcanlogin,rolsuper,rolbypassrls,rolcreaterole,rolcreatedb FROM pg_roles WHERE rolname=%s",(RUNTIME_ROLE,)).fetchone()
        if not row or any(row):
            raise RuntimeError("Role not in expected initial state")
        pw=secrets.token_urlsafe(48)
        scoped={"host":p["host"],"port":"5432","dbname":"postgres","user":RUNTIME_ROLE+"."+PROJECT,"password":pw}
        cipher=Fernet(os.environ["NEXUS_MEMORY_KEY"].encode("ascii"))
        phase="private_storage"
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as out:
            out.write(cipher.encrypt(json.dumps(scoped).encode()))
            out.flush()
            os.fsync(out.fileno())
        phase="role_activation"
        verifier=c.pgconn.encrypt_password(pw.encode(),RUNTIME_ROLE.encode(),b"scram-sha-256").decode()
        c.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(RUNTIME_ROLE),sql.Literal(verifier)))
        enabled=True
        phase="restricted_tls_connection"
        with open_connection(scoped,restricted=True) as test:
            test.execute("SELECT count(*) FROM tenants").fetchone()
        phase="finalize_storage"
        os.rename(temporary,path)
        print("VAYRAI_RUNTIME_ROLE private_bootstrap_verified",flush=True)
    except Exception:
        print("VAYRAI_RUNTIME_ROLE bootstrap_failed phase="+phase,flush=True)
        if enabled:
            try:
                c.execute(sql.SQL("ALTER ROLE {} NOLOGIN PASSWORD NULL").format(sql.Identifier(RUNTIME_ROLE)))
            except Exception:
                print("VAYRAI_RUNTIME_ROLE cleanup_requires_review",flush=True)
        if temporary.exists():
            temporary.unlink()
        raise
    finally:
        c.close()
if __name__=="__main__":
    try:
        run()
    except Exception as exc:
        print("VAYRAI_RUNTIME_ROLE FAILED "+type(exc).__name__,flush=True)
        raise SystemExit(1) from None
