"""Stateless, zero-provider-cost NEXUS demonstrations. All inputs are bounded."""
from . import nexus

AUDIENCES={"retail":"shoppers comparing practical products","services":"customers comparing local service options","consulting":"business owners evaluating professional advice"}
TOPICS={"retail":"Choosing the right product","services":"Preparing for your first appointment","consulting":"Planning your next business improvement"}
CHANNELS=("linkedin","instagram","facebook","x","youtube","tiktok")
TRIGGER_STEPS={"manual":"Operator starts a review","new_lead":"A synthetic enquiry enters the queue","weekly_review":"A simulated weekly review becomes due"}
ACTION_STEPS={"prepare_campaign":"Prepare an editorial brief and caption for review","review_leads":"Prepare qualification questions and routing suggestions","draft_report":"Summarize provided metrics and identify missing evidence","review_service":"Prepare service-quality questions and escalation rules"}

def campaign(industry,channel):
    if industry not in AUDIENCES or channel not in CHANNELS:raise ValueError("Unsupported demo option")
    topic=TOPICS[industry]
    audience=AUDIENCES[industry]
    captions={
      "linkedin":f"{topic}: start with a clear objective, compare the available options and write down your questions. What would help you make a more informed decision?",
      "instagram":f"{topic} ✦ Three steps: clarify your needs, compare options, ask questions. Save this checklist for later.",
      "facebook":f"Thinking about {topic.lower()}? Start by writing down what matters to you. Share a question you would like answered.",
      "x":f"{topic}: define your needs, compare options and ask questions before deciding.",
      "youtube":f"{topic} | A practical checklist for a more informed decision. Explore the three steps in this example guide.",
      "tiktok":f"{topic} in three steps: identify what matters, compare options, ask before deciding."}
    return {"topic":topic,"audience":audience,"channel":channel,"caption":captions[channel],
      "script":[{"time":"0–3s","shot":"Open with the question: "+topic+"?"},
                {"time":"3–12s","shot":"Show three checklist items: define needs, compare options, ask questions."},
                {"time":"12–20s","shot":"Invite viewers to save the checklist or ask a question."}],
      "creative":"Square or vertical branded checklist. Use original or licensed graphics, readable contrast and accurate alt text.",
      "calendar":[{"day":"Monday","asset":"Educational post","goal":"Awareness"},
                  {"day":"Wednesday","asset":"Short video script","goal":"Engagement"},
                  {"day":"Friday","asset":"FAQ or comparison guide","goal":"Qualified enquiries"}],
      "checks":["Confirm actual product or service facts","Check usage rights and accessibility","Approve exact copy before release"],
      "mode":"Template-generated example; no model call, media rendering or publishing."}

def workflow(trigger,action):
    if trigger not in TRIGGER_STEPS or action not in ACTION_STEPS:raise ValueError("Unsupported workflow")
    return {"trigger":trigger,"action":action,"steps":[
      {"label":"Trigger","detail":TRIGGER_STEPS[trigger],"state":"simulated"},
      {"label":"Policy check","detail":"Check scope, consent, permissions and budget","state":"simulated"},
      {"label":"Prepare draft","detail":ACTION_STEPS[action],"state":"simulated"},
      {"label":"Review gate","detail":"Human approval required; execution deliberately blocked","state":"blocked"}],
      "external_actions":0,"spend":0}

def economics(visitors,conversion,close,order,margin,cost):
    values=(visitors,conversion,close,order,margin,cost)
    bounds=((0,1000000),(0,100),(0,100),(0,100000),(0,100),(0,100000))
    if any(not isinstance(v,(int,float)) or not lo<=v<=hi for v,(lo,hi) in zip(values,bounds)):raise ValueError("Value outside demo range")
    leads=visitors*conversion/100
    orders=leads*close/100
    revenue=orders*order
    contribution=revenue*margin/100-cost
    return {"leads":round(leads,1),"orders":round(orders,1),"revenue":round(revenue,2),
      "contribution":round(contribution,2),"break_even_orders":round(cost/(order*margin/100),2) if order*margin>0 else None,
      "mode":"Illustrative scenario, not a forecast; excludes costs not represented in the margin or monthly cost."}
