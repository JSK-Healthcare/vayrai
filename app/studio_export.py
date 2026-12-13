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
