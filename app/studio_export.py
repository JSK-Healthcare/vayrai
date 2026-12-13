"""Reviewable private campaign exports; no provider calls or publishing."""
import csv,io,re
from datetime import datetime,timezone
from . import content_studio

def cell(v):
    s=str(v or "")
    # Spreadsheet formula injection protection for user-supplied fields.
    if s.lstrip(" \t\r\n").startswith(("=","+","-","@")) or s.startswith(("\t","\r","\n")):return "'"+s
    return s

def review(post):
    caption=post["caption"]
    issues=[]
    if not isinstance(caption,str) or not caption.strip():issues.append("Caption is empty")
    elif post["platform"]=="x" and len(caption)>275:issues.append("Review X caption length")
    elif post["platform"]=="threads" and len(caption)>500:issues.append("Review Threads caption length")
    elif post["platform"]=="instagram" and len(caption)>2200:issues.append("Review Instagram caption length")
    if not post["media_brief"].strip():issues.append("Creative brief is empty")
    return {"checks":issues,"human_review":["Verify factual claims and offers","Confirm asset rights and brand identity","Check accessibility and platform requirements"],"approved":post["state"] in ("approved","calendar_planned")}

def export_calendar(c,t):
    rows=content_studio.listing(c,t)["posts"]
    out=io.StringIO(newline="")
    w=csv.writer(out)
    w.writerow(["Status","Platform","Topic","Audience","Tone","Caption","Creative brief","Target time UTC","Quality notes"])
    for p in rows:
        q=review(p)
        if not q["approved"]:continue
        w.writerow([cell(v) for v in [p["state"],p["platform"],p["topic"],p["audience"],p["tone"],p["caption"],p["media_brief"],p["scheduled_for"],"; ".join(q["checks"]+q["human_review"])]])
    return out.getvalue()

def local_pack(c,t,ident):
    """Create a deterministic draft pack without transmitting customer content."""
    import json,uuid
    if not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{32}",ident):raise ValueError("Unknown draft")
    c.execute("BEGIN IMMEDIATE")
    try:
        p=c.execute("SELECT * FROM studio_posts WHERE tenant_id=? AND id=? AND state='draft'",(t["id"],ident)).fetchone()
        if not p:raise ValueError("Only private drafts can be adapted")
        if c.execute("SELECT 1 FROM studio_campaigns WHERE tenant_id=? AND post_id=?",(t["id"],ident)).fetchone():raise ValueError("Campaign pack already exists")
        assets={}
        for platform in content_studio.PLATFORMS:
            caption,brief=content_studio._copy(platform,p["topic"],p["audience"],p["tone"],"")
            assets[platform]=caption+"\n\nCreative brief: "+brief
        assets["review_note"]="Locally generated templates, not model-generated or published. Original factual claims are intentionally omitted from adapted drafts; review and add substantiated facts before use."
        stamp=content_studio.stamp()
        c.execute("INSERT INTO studio_campaigns(post_id,tenant_id,assets,created_at) VALUES(?,?,?,?)",(ident,t["id"],json.dumps(assets),stamp))
        c.execute("INSERT INTO studio_audit VALUES(?,?,?,?,?)",(uuid.uuid4().hex,t["id"],ident,"local_campaign_pack",stamp))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
