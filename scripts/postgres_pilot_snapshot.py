"""Pilot-only encrypted PostgreSQL row snapshot and temporary-table restore.
Not a substitute for an independently stored full PostgreSQL backup.
No customer tables are altered. Do not export plaintext or the encryption key.
"""
import os
import json
import uuid
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from psycopg import sql
from app.postgres_stage import connect, SCHEMA, TABLE_COUNT

LIMIT=16*1024*1024

def encode(v):
    if isinstance(v, (bytes, bytearray, memoryview)):
        return {"bytes_hex":bytes(v).hex()}
    if v is None or isinstance(v,(str,int,float)):
        return v
    raise ValueError("Unsupported database value")

def decode(v):
    if isinstance(v,dict) and set(v)=={"bytes_hex"}:
        return bytes.fromhex(v["bytes_hex"])
    return v

def canonical(row):
    return json.dumps([encode(v) for v in row],ensure_ascii=False,allow_nan=False,separators=(",",":"))

def run():
    if (os.getenv("VAYRAI_DATABASE_BACKEND") not in ("postgres_pilot","postgres_commercial") or
        os.getenv("APP_ENV")!="production" or os.getenv("BILLING_CHECKOUT_ENABLED")!="false"):
        raise RuntimeError("Controlled pilot required")
    if os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_commercial" and os.getenv("VAYRAI_RUNTIME_ROLE_REQUIRED")!="true":
        raise RuntimeError("Restricted runtime required")
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():
        raise RuntimeError("Persistent mount not verified")
    folder=mount/"postgres-pilot-backups"
    folder.mkdir(mode=0o700,exist_ok=True)
    if folder.is_symlink() or not folder.is_dir() or folder.resolve().parent!=mount:
        raise RuntimeError("Unexpected backup directory")
    os.chmod(folder,0o700)
    cipher=Fernet(os.environ["NEXUS_MEMORY_KEY"].encode("ascii"))
    c=connect()
    path=None
    try:
        c.execute("BEGIN ISOLATION LEVEL REPEATABLE READ")
        if c.execute("SELECT count(*) FROM tenants").fetchone()[0]:
            raise RuntimeError("Pilot snapshot requires empty customer accounts")
        names=[r[0] for r in c.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname=%s ORDER BY tablename",(SCHEMA,)).fetchall()]
        if len(names)!=TABLE_COUNT:
            raise RuntimeError("Unexpected schema table count")
        archive={}
        total=0
        for name in names:
            cur=c.execute(sql.SQL("SELECT * FROM {}.{}").format(sql.Identifier(SCHEMA),sql.Identifier(name)))
            cols=[d.name for d in cur.description]
            rows=[]
            for row in cur:
                data=canonical(row)
                total+=len(data.encode("utf8"))
                if total>LIMIT:
                    raise RuntimeError("Pilot snapshot exceeds safe size")
                rows.append(json.loads(data))
            archive[name]={"columns":cols,"rows":rows}
        plain=json.dumps({"schema":SCHEMA,"tables":archive},ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
        if len(plain)>LIMIT:
            raise RuntimeError("Pilot snapshot exceeds safe size")
        path=folder/("snapshot-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]+".fernet")
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as out:
            out.write(cipher.encrypt(plain))
            out.flush()
            os.fsync(out.fileno())
        restored=json.loads(cipher.decrypt(path.read_bytes()))
        if restored["schema"]!=SCHEMA or set(restored["tables"])!=set(names):
            raise RuntimeError("Snapshot manifest mismatch")
        count=0
        for index,name in enumerate(names):
            entry=restored["tables"][name]
            tmp="vayrai_restore_"+str(index)
            c.execute(sql.SQL("CREATE TEMP TABLE {} ON COMMIT DROP AS SELECT * FROM {}.{} WITH NO DATA").format(sql.Identifier(tmp),sql.Identifier(SCHEMA),sql.Identifier(name)))
            cols=entry["columns"]
            statement=sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(sql.Identifier(tmp),sql.SQL(",").join(map(sql.Identifier,cols)),sql.SQL(",").join(sql.Placeholder()*len(cols)))
            for row in entry["rows"]:
                c.execute(statement,tuple(decode(v) for v in row))
            restored_rows=Counter(canonical(r) for r in c.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(tmp))).fetchall())
            source_rows=Counter(canonical(r) for r in c.execute(sql.SQL("SELECT * FROM {}.{}").format(sql.Identifier(SCHEMA),sql.Identifier(name))).fetchall())
            if source_rows!=restored_rows:
                raise RuntimeError("Restored row comparison failed")
            count+=sum(source_rows.values())
        c.execute("ROLLBACK")
        print("VAYRAI_PG_SNAPSHOT PASSED tables="+str(len(names))+" rows="+str(count)+" encrypted=true temp_restore=true offsite=false",flush=True)
        return path
    except Exception:
        c.execute("ROLLBACK")
        if path is not None and path.exists():
            path.unlink()
        raise
    finally:
        c.close()

if __name__=="__main__":
    try:
        run()
    except Exception as exc:
        print("VAYRAI_PG_SNAPSHOT FAILED "+type(exc).__name__,flush=True)
        raise SystemExit(1) from None
