"""Copy a verified SQLite snapshot into the isolated PostgreSQL staging schema.
Dry run by default, including full row reconciliation before rollback.
Never changes SQLite, emits customer records, or activates the runtime.
"""
import argparse
import sqlite3
from pathlib import Path
from collections import Counter
from psycopg import sql
from app.postgres_stage import connect, SCHEMA, TABLE_COUNT, LOCK_ID

def quote(name):
    return '"' + name.replace('"','""') + '"'

def inventory(src):
    tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    if len(tables)!=TABLE_COUNT:
        raise ValueError("Unexpected source table count")
    cols={t:[r[1] for r in src.execute("PRAGMA table_info("+quote(t)+")")] for t in tables}
    deps={t:{r[2] for r in src.execute("PRAGMA foreign_key_list("+quote(t)+")")} for t in tables}
    order=[]
    remaining=set(tables)
    while remaining:
        ready=sorted(t for t in remaining if deps[t]<=set(order))
        if not ready:
            raise ValueError("Unsupported foreign-key cycle")
        order+=ready
        remaining.difference_update(ready)
    return cols,order

def run(snapshot,commit=False):
    path=Path(snapshot).resolve(strict=True)
    if not path.is_relative_to(Path("/var/data/backups").resolve()) or not path.is_file():
        raise ValueError("Choose a verified backup under /var/data/backups")
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as src:
        if src.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or src.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Source integrity failed")
        cols,order=inventory(src)
        target=connect()
        try:
            target.execute("BEGIN")
            target.execute("SELECT pg_advisory_xact_lock(%s)",(LOCK_ID,))
            target_cols={}
            for table,name in target.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema=%s ORDER BY table_name,ordinal_position",(SCHEMA,)):
                target_cols.setdefault(table,[]).append(name)
            if target_cols!=cols:
                raise ValueError("Source and target columns do not match exactly")
            counts={}
            for table in order:
                name=sql.Identifier(SCHEMA,table)
                target.execute(sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(name))
                if target.execute(sql.SQL("SELECT count(*) FROM {}").format(name)).fetchone()[0]:
                    raise ValueError("Staging target not empty; no rows overwritten")
            for table in order:
                name=sql.Identifier(SCHEMA,table)
                records=src.execute("SELECT * FROM "+quote(table)).fetchall()
                # Initial migration has no identity records. Do not silently move
                # sequence state in a rollback-only rehearsal.
                if table in ("growth_events","growth_decisions") and records:
                    raise ValueError("Identity sequence reconciliation required")
                if records:
                    stmt=sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(name,
                        sql.SQL(",").join(map(sql.Identifier,cols[table])),
                        sql.SQL(",").join(sql.Placeholder() for _ in cols[table]))
                    with target.cursor() as cur:
                        cur.executemany(stmt,records)
                actual=target.execute(sql.SQL("SELECT * FROM {}").format(name)).fetchall()
                if Counter(records)!=Counter(actual):
                    raise ValueError("Row reconciliation failed")
                counts[table]=len(records)
            target.execute("COMMIT" if commit else "ROLLBACK")
            print("Tables reconciled:",len(counts))
            print("Rows reconciled:",sum(counts.values()))
            print("Staging committed:",commit)
            return counts
        except Exception:
            target.execute("ROLLBACK")
            raise
        finally:
            target.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot")
    p.add_argument("--commit",action="store_true",help="Explicitly retain reconciled rows in staging only")
    a=p.parse_args()
    try:
        run(a.snapshot,a.commit)
    except Exception as exc:
        # Never emit DB driver errors which may include private row values.
        print("Migration stopped:",type(exc).__name__)
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
