"""Customer-controlled first activation. Uses existing encrypted knowledge and mission tables.
No website fetching, third-party data transfer, public publication or new billing."""
import hashlib, json
from urllib.parse import urlsplit
from . import nexus_intelligence, tenant_autopilot, workforce, growth_scorecard, content_studio

def profile_id(t):return hashlib.sha256(("plugplay-profile-v1:"+t).encode()).hexdigest()[:32]
def draft_id(t):return hashlib.sha256(("plugplay-draft-v1:"+t).encode()).hexdigest()[:32]
def fields(website,offering,audience):
    website,offering,audience=(str(x).strip() for x in (website,offering,audience))
    for val,limit in ((website,300),(offering,180),(audience,120)):
        if len(val)>limit or any(ord(ch)<32 for ch in val):raise ValueError("Invalid business profile field")
    if website:
        try:
            u=urlsplit(website)
            if u.scheme!="https" or not u.hostname or "." not in u.hostname or u.username or u.password or u.query or u.fragment or u.port not in (None,443):raise ValueError()
        except ValueError:raise ValueError("Enter a public HTTPS website without credentials, query or fragment") from None
    return {"website":website,"offering":offering,"audience":audience}

def profile(c,t):
    row=c.execute("SELECT ciphertext FROM nexus_knowledge WHERE id=? AND tenant_id=?",(profile_id(t),t)).fetchone()
    if not row:return fields("","","")
    try:
        data=json.loads(nexus_intelligence.cipher().decrypt(row[0]))
        if data["tenant"]!=t or data["id"]!=profile_id(t) or data["kind"]!="brand":raise ValueError()
        # Body is human-readable so the existing private workforce can use it.
        parts=data["body"].split(" | ")
        if len(parts)!=3 or not all(p.startswith(k) for p,k in zip(parts,("Website: ","Offering: ","Audience: "))):raise ValueError()
        return fields(parts[0][9:],parts[1][10:],parts[2][10:])
    except Exception:raise ValueError("Activation profile unavailable or invalid") from None

def save_profile(c,t,data):
    if not tenant_autopilot.eligible(c,t):raise ValueError("Activation unavailable")
    if any(" | " in v for v in data.values()):raise ValueError("Remove separator characters from profile fields")
    ident=profile_id(t)
    body="Website: "+data["website"]+" | Offering: "+data["offering"]+" | Audience: "+data["audience"]
    blob=nexus_intelligence.cipher().encrypt(json.dumps({"tenant":t,"id":ident,"kind":"brand","title":"Business activation profile","body":body},ensure_ascii=False).encode())
    c.execute("BEGIN IMMEDIATE")
    try:
        if not tenant_autopilot.eligible(c,t):raise ValueError("Account inactive")
        row=c.execute("SELECT 1 FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,ident)).fetchone()
        if not any(data.values()):
            if row:c.execute("DELETE FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,ident))
        elif row:
            c.execute("UPDATE nexus_knowledge SET ciphertext=?,created_at=? WHERE tenant_id=? AND id=?",(blob,nexus_intelligence.stamp(),t,ident))
        else:
            if c.execute("SELECT COUNT(*) FROM nexus_knowledge WHERE tenant_id=?",(t,)).fetchone()[0]>=30:raise ValueError("Private knowledge capacity reached")
            c.execute("INSERT INTO nexus_knowledge VALUES(?,?,?,?)",(ident,t,blob,nexus_intelligence.stamp()))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise

def evidence(c,t):
    scope=workforce.scope_for(t)
    row=c.execute("SELECT state FROM workforce_missions WHERE id=? AND scope=?",(workforce.activation_id(scope),scope)).fetchone()
    draft=c.execute("SELECT state FROM studio_posts WHERE id=? AND tenant_id=?",(draft_id(t),t)).fetchone()
    return {"mission":row[0] if row else None,"draft":draft[0] if draft else None,
            "baseline":bool(growth_scorecard.records(c,scope)),
            "worker_recent":growth_scorecard.last_heartbeat(c)["recent"]}

def first_draft(c,t):
    ident=draft_id(t);stamp=content_studio.stamp()
    c.execute("BEGIN IMMEDIATE")
    try:
        if not tenant_autopilot.gate(c,t):raise ValueError("Activation is paused or unavailable")
        cfg=tenant_autopilot.settings(c,t);prefs=tenant_autopilot.onboarding_preferences(c,t)
        if not prefs["onboarded"]:raise ValueError("Save onboarding first")
        channel=prefs["channel"] if prefs["channel"] in content_studio.PLATFORMS else "linkedin"
        topic={"growth":"Preparing for a productive customer enquiry","campaign":"Planning a useful educational campaign","operations":"Making business processes clearer","profit":"Making informed business purchasing decisions"}[prefs["objective"]]
        audience=workforce.INDUSTRIES[cfg["industry"]]+" customers"
        caption,media=content_studio._copy(channel,topic,audience,"educational","")
        # Never auto-publish this first draft; public scheduler uses its own IDs.
        created=c.execute("INSERT INTO studio_posts(id,tenant_id,platform,topic,audience,tone,caption,media_brief,state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(ident,t,channel,topic,audience,"educational",caption,media,"draft",stamp,stamp)).rowcount
        if created:c.execute("INSERT INTO studio_audit VALUES(?,?,?,?,?)",(hashlib.sha256((ident+"audit").encode()).hexdigest()[:32],t,ident,"activation_draft_created",stamp))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise

def activate(c,t):
    if not tenant_autopilot.gate(c,t):raise ValueError("Enable private autonomous work before activation")
    prefs=tenant_autopilot.onboarding_preferences(c,t);cfg=tenant_autopilot.settings(c,t)
    if not prefs["onboarded"]:raise ValueError("Save business priorities first")
    first_draft(c,t)
    # The normal worker processes the encrypted queue; no model call in this request.
    return workforce.create(c,workforce.scope_for(t),cfg["industry"],prefs["objective"],prefs["channel"],cfg["models"],include_context=True,initial_activation=True)
