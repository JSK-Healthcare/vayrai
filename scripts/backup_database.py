"""Online SQLite backup to an explicitly chosen restricted local destination.

Run only on authorized infrastructure, never against a public artifact directory.
This verifies the snapshot's integrity but does not attest off-site recovery.
"""
import argparse
import os
import sqlite3
from pathlib import Path

def backup(source,destination):
    src=Path(source).resolve(strict=True)
    dst=Path(destination).resolve()
    if not src.is_file() or src==dst or not dst.parent.is_dir():
        raise ValueError("Choose an existing source and separate backup path")
    # Exclusive creation; never overwrite an existing backup.
    fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        with sqlite3.connect(src.as_uri()+"?mode=ro",uri=True,timeout=15) as a, sqlite3.connect(dst,timeout=15) as b:
            a.backup(b,pages=128,sleep=0.1)
            if b.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Backup integrity check failed")
            if b.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Backup foreign key check failed")
        return True
    except Exception:
        dst.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("destination")
    a=p.parse_args()
    backup(a.source,a.destination)
    print("SQLite snapshot integrity verified. Encrypt and retain off-site; perform a separate restore rehearsal before attestation.")

if __name__=="__main__":main()
