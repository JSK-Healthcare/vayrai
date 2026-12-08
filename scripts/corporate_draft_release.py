"""Daily public-data-only VAYRAI corporate growth review.

Runs existing workforce stages locally, with no database, credentials,
paid model requests, or external publishing. Adds a bounded public-data retrieval.
"""
from datetime import datetime, timezone
import os
import asyncio
import httpx
from app import workforce, research_live

CAMPAIGNS=(
 ("Missed enquiries","How many sales opportunities go unanswered? Map the enquiry-to-booking journey, then measure completed sales and response time."),
 ("Administrative overhead","Find repeated work that consumes valuable hours. Record a baseline and compare actual time saved after implementing approved workflows."),
 ("Marketing consistency","Turn one business priority into a coordinated campaign, creative brief and content calendar. Measure qualified enquiries, not merely post counts."),
 ("Retention and profitability","Follow up with consent, encourage honest feedback and compare repeat sales and contribution profit against costs."),
)
def generate():
    date=datetime.now(timezone.utc).date()
    year,week,_=date.isocalendar()
    objective=("campaign","growth","operations","profit")[date.toordinal()%4]
    channel=("linkedin","website","instagram")[date.toordinal()%3]
    p=workforce.demo("services",objective,channel,brand=True)
    if p["state"]!="awaiting_review" or p["external_actions"]!=0 or len(p["tasks"])!=7 or any(t["state"]!="complete" or t["model"] is not None for t in p["tasks"]):
        raise RuntimeError("Unexpected workforce state")
    report,_,_=workforce.export(p,"report")
    calendar,_,_=workforce.export(p,"calendar")
    theme,copy=CAMPAIGNS[date.toordinal()%len(CAMPAIGNS)]
    pitch=f"## Outcome-led campaign draft — {theme}\n\n{copy}\n\nVAYRAI Professional: one $300 USD monthly subscription for supported modules when commercially activated. Six additional sales at $50 contribution profit each would cover the fee before other costs; this is a scenario, not a customer result.\n\nCTA: Explore your complimentary business assessment at https://www.vayrai.com/assessment and model your break-even at https://www.vayrai.com/value.\n\nRelease check: confirm current capability status, avoid revenue guarantees, and obtain approval before publishing.\n\n"
    return f"# VAYRAI website release draft — {date.isoformat()} (week {year}-W{week:02d})\n\nLocal structured workforce: seven completed stages. Model inference disabled. No external actions. Review required. Public, nonconfidential example content only.\n\n{pitch}```text\n{report}\n```\n\n## Draft calendar\n\n```csv\n{calendar}\n```\n"


async def daily_report(client=None):
    """Five-function review pack, with one real market source retrieval.
    Never sends enquiries, posts externally, accesses accounts or uses secrets.
    """
    report=generate()
    market=("ZA","US","GB","IN","AU","CA")[datetime.now(timezone.utc).date().toordinal()%6]
    evidence=[]
    try:
        async def retrieve(c):
            return await asyncio.wait_for(research_live.market(c,market),timeout=25)
        if client is not None:observed=await retrieve(client)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(8,connect=4),follow_redirects=False,trust_env=False) as c:
                observed=await retrieve(c)
        evidence=observed["rows"]
        report+="\n## Source evidence — "+observed["title"]+"\n\nRetrieved "+observed["retrieved"]+" UTC. "+observed["note"]+"\n\n"
        for row in evidence:
            report+=f"- {row['label']}: {row['value']:,.2f} ({row['period']}); [World Bank]({row['url']})\n"
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError,TimeoutError):
        report+="\n## Source evidence\n\nSource unavailable for the selected market. No observations invented.\n"
    report+="""
## Daily five-function operating review

| Function | Prepared work | Evidence needed before execution |
| --- | --- | --- |
| Social media | Use the campaign draft and editorial calendar above | Brand review, authorized account, provider receipt |
| Sales | Review enquiry qualification and follow-up playbook | Actual qualified enquiries, consent, conversion records |
| Customer service | Review booking and FAQ handoff wording | Approved facts, real availability and customer response times |
| Research | Review the source evidence and research checklist | Comparable sources, date and scope; no inferred demand |
| Executive | Select one improvement test and baseline measure | Actual revenue, margin, hours or conversions; no invented results |

**Next step:** review the work products, then implement only approved actions through verified channels. This public daily report does not access subscriber data, perform live AI inference, send messages, publish posts, spend money or establish business improvement.
"""
    return report,len(evidence)

if __name__=="__main__":
    if os.getenv("VAYRAI_PUBLIC_DRAFT_ONLY")!="true":raise SystemExit("Draft-only execution not authorized")
    report,evidence_rows=asyncio.run(daily_report())
    if len(report)>30000:raise SystemExit("Draft exceeds size limit")
    # Public GitHub Actions summary is the review surface. No artifact storage.
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:f.write(report)
    print("VAYRAI_CORPORATE_DRAFT completed_stages=7 model_calls=0 external_actions=0 review_required=true")
    print("VAYRAI_CORPORATE_DAILY functions=5 evidence_rows="+str(evidence_rows)+" outbound_actions=0 review_required=true",flush=True)
