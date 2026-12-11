"""Verify an existing encrypted PostgreSQL snapshot after a separate deployment.
Read only the prior snapshot on the independent Render disk, not live row contents.
This is an independent copy from the Supabase database, but not an offline key backup.
"""
import json
import os
from pathlib import Path
from collections import Counter
from cryptography.fernet import Fernet
from psycopg import sql
from app.postgres_stage import connect,SCHEMA,TABLE_COUNT
from scripts.postgres_pilot_snapshot import canonical,decode

def run():
    if (os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_pilot" or os.getenv("BILLING_CHECKOUT_ENABLED")!="false" or os.getenv("VAYRAI_RUNTIME_ROLE_REQUIRED")!="true"):
        raise RuntimeError("Restricted pilot required")
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():raise RuntimeError("Persistent mount required")
    root=mount/"postgres-pilot-backups"
    if not root.is_dir() or root.is_symlink():raise RuntimeError("Snapshot directory missing")
    paths=sorted(root.glob("snapshot-*.fernet"))
    if not paths:raise RuntimeError("No previous snapshot")
    path=paths[-1]
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077 or path.stat().st_size>24*1024*1024:
        raise RuntimeError("Unsafe snapshot file")
    archive=json.loads(Fernet(os.environ["NEXUS_MEMORY_KEY"].encode("ascii")).decrypt(path.read_bytes()))
    if archive.get("schema")!=SCHEMA or len(archive["tables"])!=TABLE_COUNT:
        raise RuntimeError("Wrong archive")
    c=connect()
    try:
        c.execute("BEGIN")
        expected={r[0] for r in c.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname=%s",(SCHEMA,)).fetchall()}
        if expected!=set(archive["tables"]):raise RuntimeError("Snapshot schema differs")
        count=0
        for index,(name,entry) in enumerate(archive["tables"].items()):
            tmp="vayrai_recovery_"+str(index)
            c.execute(sql.SQL("CREATE TEMP TABLE {} ON COMMIT DROP AS SELECT * FROM {}.{} WITH NO DATA").format(sql.Identifier(tmp),sql.Identifier(SCHEMA),sql.Identifier(name)))
            columns=entry["columns"]
            insert=sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(sql.Identifier(tmp),sql.SQL(",").join(map(sql.Identifier,columns)),sql.SQL(",").join(sql.Placeholder()*len(columns)))
            expected_rows=Counter()
            for row in entry["rows"]:
                values=tuple(decode(v) for v in row)
                c.execute(insert,values)
                expected_rows[canonical(values)]+=1
            restored=Counter(canonical(r) for r in c.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(tmp))).fetchall())
            if restored!=expected_rows:raise RuntimeError("Restore mismatch")
            count+=sum(restored.values())
        c.execute("ROLLBACK")
        print("VAYRAI_INDEPENDENT_BACKUP PASSED existing_archive=true restricted_role=true tables="+str(len(expected))+" rows="+str(count)+" temp_restore=true offline_key=false",flush=True)
    finally:
        c.close()
if __name__=="__main__":
    try:
        run()
    except Exception as exc:
        print("VAYRAI_INDEPENDENT_BACKUP FAILED "+type(exc).__name__,flush=True)
        raise SystemExit(1) from None
