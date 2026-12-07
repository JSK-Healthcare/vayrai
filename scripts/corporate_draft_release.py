"""Weekly public-data-only VAYRAI website content release draft.

Runs existing workforce stages locally, with no database, credentials,
provider requests, or external publishing. Intended for website release review.
"""
from datetime import datetime, timezone
import os
from app import workforce

def generate():
    year,week,_=datetime.now(timezone.utc).isocalendar()
    objective="campaign" if week%2 else "growth"
    p=workforce.demo("services",objective,"website",brand=True)
    if p["state"]!="awaiting_review" or p["external_actions"]!=0 or len(p["tasks"])!=7 or any(t["state"]!="complete" or t["model"] is not None for t in p["tasks"]):
        raise RuntimeError("Unexpected workforce state")
    report,_,_=workforce.export(p,"report")
    calendar,_,_=workforce.export(p,"calendar")
    return f"# VAYRAI website release draft — {year}-W{week:02d}\n\nLocal structured workforce: seven completed stages. Model inference disabled. No external actions. Review required. Public, nonconfidential example content only.\n\n```text\n{report}\n```\n\n## Draft calendar\n\n```csv\n{calendar}\n```\n"

if __name__=="__main__":
    if os.getenv("VAYRAI_PUBLIC_DRAFT_ONLY")!="true":raise SystemExit("Draft-only execution not authorized")
    report=generate()
    if len(report)>30000:raise SystemExit("Draft exceeds size limit")
    # Public GitHub Actions summary is the review surface. No artifact storage.
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:f.write(report)
    print("VAYRAI_CORPORATE_DRAFT completed_stages=7 model_calls=0 external_actions=0 review_required=true")
