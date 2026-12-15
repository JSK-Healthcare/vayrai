"""Private, deterministic evidence review of the selected reporting property.
No persistence, cross-property joins, AI provider requests, or automated actions.
"""
from . import growth_workbench as gw
def review(reports):
    out=[]
    for r in reports:
        kind=r.get("source")
        if kind not in ("ga4","gsc") or r.get("provenance")!="provider_response":continue
        item={"source":kind,"property":r["property"],"week":r["week"],"metrics":{},"actions":[]}
        if r.get("observation")=="no_rows":
            item["actions"]=["No report rows were returned. Collect a completed period after measurement begins; do not infer zero traffic or conversions."]
        else:
            v=gw.counts(kind,r["values"])
            item["metrics"]=gw.measures(kind,v)
            if kind=="gsc":
                if v["impressions"]<500:item["actions"].append("Collect a larger search baseline before interpreting click-through rate.")
                elif item["metrics"]["Search click-through rate (%)"]<2:item["actions"].append("Review search snippets and page relevance; test one change against a comparable period.")
                else:item["actions"].append("Review search visibility and click-through rate in a comparable period.")
            else:
                if v["sessions"]<100:item["actions"].append("Collect a larger session baseline before evaluating engagement.")
                elif item["metrics"]["Engagement rate (%)"]<40:item["actions"].append("Investigate landing-page relevance and loading performance before proposing changes.")
                else:item["actions"].append("Review engagement across comparable periods.")
                item["actions"].append("Check configured key events; key events per session is not a customer conversion rate.")
        item["actions"].append("Recommendations are review-only; no advertising spend or publication is authorised.")
        out.append(item)
    return out
