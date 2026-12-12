"""Create and deliver a tested ciphertext-only recovery copy to the verified owner.
The private key, customer plaintext, database password and app credentials are never emailed.
"""
import hashlib
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from datetime import datetime, timezone
from scripts.postgres_pilot_snapshot import run as snapshot

def run():
    if (os.getenv("APP_ENV")!="production" or os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_commercial" or
        os.getenv("BILLING_CHECKOUT_ENABLED")!="false" or os.getenv("VAYRAI_RUNTIME_ROLE_REQUIRED")!="true"):
        raise RuntimeError("Closed restricted commercial runtime required")
    owner=os.getenv("OWNER_RECOVERY_COPY_TO","").strip()
    nonce=os.getenv("OWNER_RECOVERY_COPY_ID","")
    if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",owner) or not re.fullmatch(r"[A-Za-z0-9_-]{8,64}",nonce):
        raise RuntimeError("Invalid owner recovery configuration")
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():raise RuntimeError("Persistent mount required")
    mark=mount/("owner-recovery-"+nonce+".attempt")
    try:
        fd=os.open(mark,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        print("VAYRAI_OFFSITE_COPY already_attempted",flush=True)
        return
    with os.fdopen(fd,"w") as f:f.write(datetime.now(timezone.utc).isoformat())
    path=snapshot()
    ciphertext=path.read_bytes()
    if len(ciphertext)>8*1024*1024 or not ciphertext.startswith(b"gAAAA"):
        raise RuntimeError("Unexpected archive")
    digest=hashlib.sha256(ciphertext).hexdigest()
    msg=EmailMessage()
    msg["From"]=os.environ["SMTP_FROM"].strip()
    msg["To"]=owner
    msg["Subject"]="VAYRAI encrypted recovery copy "+nonce
    msg.set_content("Independent encrypted database row archive. Store offline and keep the separately held NEXUS_MEMORY_KEY secure. Do not reply with the key. The archived rows were restored and compared in an isolated PostgreSQL transaction. This is not a full schema dump or a copy of application secrets. SHA256: "+digest)
    msg.add_attachment(ciphertext,maintype="application",subtype="octet-stream",filename="vayrai-"+nonce+".fernet")
    if os.getenv("SMTP_USE_TLS","true").lower()!="true":raise RuntimeError("TLS required")
    with smtplib.SMTP(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","587")),timeout=20) as server:
        server.ehlo()
        server.starttls(context=ssl.create_default_context())
        server.ehlo()
        server.login(os.environ["SMTP_USERNAME"].strip(),os.environ["SMTP_PASSWORD"].strip())
        if server.send_message(msg):raise RuntimeError("Owner recipient rejected")
    print("VAYRAI_OFFSITE_COPY smtp_accepted=true sha256="+digest+" bytes="+str(len(ciphertext))+" id="+nonce+" key_included=false",flush=True)
