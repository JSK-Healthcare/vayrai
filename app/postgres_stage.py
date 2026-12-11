"""PostgreSQL adapter for the controlled VAYRAI runtime pilot.
Preserves the existing SQLite row interface and explicit transaction boundaries.
Never logs connection secrets; requires the verified VAYRAI staging project.
"""
import os
import re
import sqlite3
from pathlib import Path
from contextlib import contextmanager
import psycopg
from psycopg.conninfo import conninfo_to_dict

SCHEMA = "vayrai_runtime_stage"
PROJECT = "tgyvhuvgyemicussiwme"
TABLE_COUNT = 44
# SQLite BEGIN IMMEDIATE serializes explicit write transactions. Keep the same
# coarse serialization for the initial staging implementation; measure contention.
LOCK_ID = 748112602611

RUNTIME_ROLE="vayrai_runtime_app"
def credential_path():
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():
        raise ValueError("Persistent mount unavailable")
    return mount/"runtime-role-credential.fernet"

def restricted_params():
    from cryptography.fernet import Fernet
    import json
    path=credential_path()
    if not path.is_file() or path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Private runtime credential unavailable")
    return json.loads(Fernet(os.environ["NEXUS_MEMORY_KEY"].encode("ascii")).decrypt(path.read_bytes()))

def open_connection(p,restricted=False):
    if (not re.fullmatch(r"aws-[a-z0-9-]+\\.pooler\\.supabase\\.com",p.get("host",""))
        or p.get("port")!="5432" or p.get("dbname")!="postgres"
        or not re.fullmatch(r"[A-Za-z0-9_]+\\."+PROJECT,p.get("user",""))
        or not p.get("password")):
        raise ValueError("unexpected project/session pooler")
    if restricted and p["user"]!=RUNTIME_ROLE+"."+PROJECT:
        raise ValueError("restricted user required")
    ca=Path("/etc/secrets/supabase-ca.crt")
    if not ca.is_file():
        raise ValueError("missing official CA")
    conn=psycopg.connect(host=p["host"],port=5432,dbname="postgres",
        user=p["user"],password=p["password"],sslmode="verify-full",
        sslrootcert=str(ca),connect_timeout=8,autocommit=True,
        prepare_threshold=None,application_name="vayrai-runtime-stage")
    try:
        conn.execute("SET search_path TO vayrai_runtime_stage, pg_catalog")
        conn.execute("SET statement_timeout TO '15s'")
        conn.execute("SET lock_timeout TO '10s'")
        n=conn.execute("SELECT count(*) FROM pg_catalog.pg_tables WHERE schemaname='vayrai_runtime_stage'").fetchone()[0]
        if n!=TABLE_COUNT:
            raise ValueError("unexpected staging schema")
        if restricted:
            row=conn.execute("""SELECT current_user, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls,
                has_schema_privilege(current_user,'vayrai_runtime_stage','CREATE'),
                has_schema_privilege(current_user,'vayrai_sandbox_billing','USAGE'),
                has_schema_privilege(current_user,'vayrai_private','USAGE'),
                has_table_privilege(current_user,'vayrai_runtime_stage.payment_receipts','UPDATE,DELETE'),
                has_table_privilege(current_user,'vayrai_runtime_stage.webhook_events','UPDATE,DELETE')
                FROM pg_roles WHERE rolname=current_user""").fetchone()
            if not row or row[0]!=RUNTIME_ROLE or any(row[1:]):
                raise ValueError("unexpected role privileges")
            conn.execute("SELECT count(*) FROM tenants").fetchone()
        return conn
    except Exception:
        conn.close()
        raise

def connect():
    try:
        restricted=os.getenv("VAYRAI_RUNTIME_ROLE_REQUIRED","false")=="true"
        p=restricted_params() if restricted else conninfo_to_dict(os.environ["SUPABASE_DATABASE_URL"].strip())
        return open_connection(p,restricted=restricted)
    except Exception:
        raise RuntimeError("PostgreSQL staging connection or schema verification failed") from None

class Row:
    def __init__(self,names,values):
        self._names=tuple(names)
        self._values=tuple(values)
    def keys(self):
        return self._names
    def __getitem__(self,key):
        return self._values[self._names.index(key)] if isinstance(key,str) else self._values[key]
    def __iter__(self):
        return iter(self._values)
    def __len__(self):
        return len(self._values)

class Result:
    def __init__(self,cursor):
        self.cursor=cursor
        self.rowcount=cursor.rowcount
        self.names=tuple(d.name for d in cursor.description or ())
    def fetchone(self):
        row=self.cursor.fetchone()
        return None if row is None else Row(self.names,row)
    def fetchall(self):
        return [Row(self.names,r) for r in self.cursor.fetchall()]
    def __iter__(self):
        for r in self.cursor:
            yield Row(self.names,r)

# Existing runtime SQL uses single-quoted literals and question-mark binds.
# Quoted literals/identifiers and comments are never treated as placeholders.
TOKENS=re.compile(r"""'(?:''|[^'])*'|"(?:""|[^"])*"|--[^\n]*|/\*[\s\S]*?\*/|\?""")
def translate(sql,params=()):
    s=sql.strip().rstrip(";").strip()
    if re.match(r"(?is)^(PRAGMA|CREATE|ALTER|DROP|ATTACH|DETACH|VACUUM|REINDEX)\b",s):
        raise ValueError("Schema and SQLite maintenance SQL must use explicit migrations")
    if re.match(r"(?is)^INSERT\s+OR\s+IGNORE\s+INTO\b",s):
        s=re.sub(r"(?is)^INSERT\s+OR\s+IGNORE\s+INTO\b","INSERT INTO",s,count=1)+" ON CONFLICT DO NOTHING"
    # PostgreSQL requires qualification when both target and excluded have
    # the incremented column. These are the three audited legacy upserts.
    for table,column in (("counters","count"),("model_attempts","attempts"),("agent_incidents","occurrences")):
        if re.match(r"(?is)^INSERT\s+INTO\s+"+table+r"\b",s) and re.search(r"(?is)\bON\s+CONFLICT\b",s):
            s=re.sub(r"\b"+column+r"\s*=\s*"+column+r"\s*\+\s*1\b",column+"="+table+"."+column+"+1",s)
    # Preserve literal percent signs for psycopg's parameter parser.
    if params:
        s=s.replace("%","%%")
    count=0
    def replace(m):
        nonlocal count
        if m.group()=="?":
            count+=1
            return "%s"
        return m.group()
    s=TOKENS.sub(replace,s)
    if count!=len(params):
        raise ValueError("Unexpected bind parameter count")
    return s

class Connection:
    def __init__(self,raw):
        self.raw=raw
    def execute(self,sql,params=()):
        try:
            if sql.strip().upper()=="BEGIN IMMEDIATE":
                self.raw.execute("BEGIN")
                try:
                    return Result(self.raw.execute("SELECT pg_advisory_xact_lock(%s)",(LOCK_ID,)))
                except Exception:
                    self.raw.execute("ROLLBACK")
                    raise
            translated=translate(sql,params)
            # Existing explicit COMMIT / ROLLBACK are sent as SQL.
            return Result(self.raw.execute(translated,params or None))
        except psycopg.IntegrityError:
            raise sqlite3.IntegrityError("PostgreSQL constraint violation") from None
        except psycopg.Error:
            raise sqlite3.OperationalError("PostgreSQL statement failed") from None
    def __enter__(self):
        return self
    def __exit__(self,kind,value,traceback):
        # Match sqlite3 autocommit context-manager semantics: only finish
        # an existing transaction; do not close the underlying connection.
        if self.raw.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            self.raw.execute("ROLLBACK" if kind else "COMMIT")
        return False
    def close(self):
        self.raw.close()
    def commit(self):
        self.raw.execute("COMMIT")
    def rollback(self):
        self.raw.execute("ROLLBACK")

@contextmanager
def staging_db():
    conn=Connection(connect())
    try:
        yield conn
    finally:
        conn.close()
