"""Free studio: bounded, local demonstrations and role policy evaluation."""
ROLES={
 "owner":("view","draft","review","manage_team","manage_billing"),
 "admin":("view","draft","review","manage_team"),
 "editor":("view","draft"),
 "reviewer":("view","review"),
 "viewer":("view",),
}
PERMISSIONS=("view","draft","review","manage_team","manage_billing","publish","charge")
PACKS=(
 {"id":"launch","title":"Product launch","team":["Positioning","Content","Social","Governance"],"tasks":["Confirm offer facts and target audience","Draft launch messaging and three creative concepts","Prepare calendar and evidence checks","Submit for human review"]},
 {"id":"sales","title":"Lead conversion","team":["CRM","Sales","Analytics","Governance"],"tasks":["Review aggregate pipeline","Identify gaps in qualification","Draft follow-up templates","Check consent before any use"]},
 {"id":"commerce","title":"Margin improvement","team":["Commerce","Finance","Market Intelligence"],"tasks":["Collect verified unit costs","Model price and fee scenarios","Compare contribution margins","Review proposed changes"]},
 {"id":"research","title":"Competitor research","team":["Market Intelligence","SEO","Governance"],"tasks":["Define comparison criteria","Collect dated source URLs","Record evidence and limitations","Review conclusions"]},
 {"id":"service","title":"Customer experience","team":["Customer Success","Service","Analytics"],"tasks":["Review verified FAQ themes","Draft service improvements","Define measures and review cadence"]},
 {"id":"website","title":"Landing page launch","team":["Creative","Content","Software","Governance"],"tasks":["Draft approved headline and value proposition","Build a static preview","Review accessibility and claims","Obtain approval before publishing"]},
)
def permission(role,action):
    if role not in ROLES or action not in PERMISSIONS:raise ValueError("Unknown role or action")
    return action in ROLES[role]
def catalog():
    return [{"id":p["id"],"title":p["title"],"team":list(p["team"]),"tasks":list(p["tasks"])} for p in PACKS]
