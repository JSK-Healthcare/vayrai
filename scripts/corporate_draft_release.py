"""Weekly public-data-only VAYRAI website content release draft.

Runs existing workforce stages locally, with no database, credentials,
provider requests, or external publishing. Intended for website release review.
"""
from datetime import datetime, timezone
import os
from app import workforce

CAMPAIGNS=(
 ("Missed enquiries","How many sales opportunities go unanswered? Map the enquiry-to-booking journey, then measure completed sales and response time."),
 ("Administrative overhead","Find repeated work that consumes valuable hours. Record a baseline and compare actual time saved after implementing approved workflows."),
 ("Marketing consistency","Turn one business priority into a coordinated campaign, creative brief and content calendar. Measure qualified enquiries, not merely post counts."),
 ("Retention and profitability","Follow up with consent, encourage honest feedback and compare repeat sales and contribution profit against costs."),
)
def generate():
    year,week,_=datetime.now(timezone.utc).isocalendar()
    objective="campaign" if week%2 else "growth"
    p=workforce.demo("services",objective,"website",brand=True)
    if p["state"]!="awaiting_review" or p["external_actions"]!=0 or len(p["tasks"])!=7 or any(t["state"]!="complete" or t["model"] is not None for t in p["tasks"]):
        raise RuntimeError("Unexpected workforce state")
    report,_,_=workforce.export(p,"report")
    calendar,_,_=workforce.export(p,"calendar")
    theme,copy=CAMPAIGNS[(week-1)%len(CAMPAIGNS)]
    pitch=f"## Outcome-led campaign draft — {theme}\\n\\n{copy}\\n\\nVAYRAI Professional: one $300 USD monthly subscription for supported modules when commercially activated. Six additional sales at $50 contribution profit each would cover the fee before other costs; this is a scenario, not a customer result.\\n\\nCTA: Explore your complimentary business assessment at https://www.vayrai.com/assessment and model your break-even at https://www.vayrai.com/value.\\n\\nRelease check: confirm current capability status, avoid revenue guarantees, and obtain approval before publishing.\\n\\n"
    return f"# VAYRAI website release draft — {year}-W{week:02d}\n\nLocal structured workforce: seven completed stages. Model inference disabled. No external actions. Review required. Public, nonconfidential example content only.\n\n{pitch}```text\n{report}\n```\n\n## Draft calendar\n\n```csv\n{calendar}\n```\n"

if __name__=="__main__":
    if os.getenv("VAYRAI_PUBLIC_DRAFT_ONLY")!="true":raise SystemExit("Draft-only execution not authorized")
    report=generate()
    if len(report)>30000:raise SystemExit("Draft exceeds size limit")
    # Public GitHub Actions summary is the review surface. No artifact storage.
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:f.write(report)
    print("VAYRAI_CORPORATE_DRAFT completed_stages=7 model_calls=0 external_actions=0 review_required=true")
