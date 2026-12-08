"""Private infrastructure verification, independent of customer/AI activation.
Never handles subscriber records, creates accounts, sends messages or spends money.
"""
import os, secrets, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone
def enabled():
    return os.getenv("PRODUCTION_PROBE_ENABLED")=="true" and os.getenv("NEXUS_PUBLIC_DEMO_ONLY")=="true" and os.getenv("BILLING_CHECKOUT_ENABLED")=="false" and os.getenv("AUTONOMY_ENABLED")=="false" and os.getenv("AUTONOMY_KILL_SWITCH")=="true"
def authorized(value):
    key=os.getenv("AUTONOMY_OPS_SECRET","")
    return enabled() and len(key)>=32 and len(value)<=256 and secrets.compare_digest(key,value)
def mount_path(db):
    mount=Path(os.getenv("VAYRAI_PERSISTENT_MOUNT","/nonexistent")).resolve()
    p=Path(db).resolve()
    if not enabled() or not mount.is_mount() or not p.is_relative_to(mount) or not p.is_file():
        raise ValueError("Persistent mount not verified")
    return mount
def tick(db):
    mount=mount_path(db)
    probe=mount/"infrastructure-probe.sqlite3"
    # Independent synthetic DB; never modify or copy customer data.
    with sqlite3.connect(probe,timeout=10) as c:
        c.execute("CREATE TABLE IF NOT EXISTS probe (id INTEGER PRIMARY KEY CHECK(id=1), marker TEXT NOT NULL, ticks INTEGER NOT NULL, last_seen TEXT NOT NULL)")
        prior=c.execute("SELECT marker,ticks FROM probe WHERE id=1").fetchone()
        marker=prior[0] if prior else uuid.uuid4().hex
        c.execute("INSERT INTO probe VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET ticks=ticks+1,last_seen=excluded.last_seen",(marker,1,datetime.now(timezone.utc).isoformat()))
        row=c.execute("SELECT ticks FROM probe WHERE id=1").fetchone()
    # Test an online backup and separate restore on synthetic data only.
    if row[0]==1:
        backup=mount/"infrastructure-probe.backup.sqlite3"
        if backup.exists():raise ValueError("Unexpected existing backup")
        from scripts.backup_database import backup as copy_db
        copy_db(probe,backup)
        with sqlite3.connect(backup.as_uri()+"?mode=ro",uri=True) as restored:
            if restored.execute("SELECT marker FROM probe WHERE id=1").fetchone()[0]!=marker:
                raise ValueError("Synthetic restore mismatch")
    if not (mount/"infrastructure-probe.backup.sqlite3").is_file():raise ValueError("Probe backup missing")
    return {"persistent_mount":True,"ticks":row[0],"synthetic_backup_present":True,"external_actions":0}
