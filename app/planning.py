"""Evidence-based recommendations; recommendations cannot execute external actions."""

def recommend(growth_metrics,autonomy_score):
    plans=[]
    variants=growth_metrics.get('variant_metrics',{})
    traffic=sum(x.get('views',0) for x in variants.values())
    audits=sum(x.get('audits',0) for x in variants.values())
    if traffic<100:
        plans.append({'priority':1,'signal':'not_enough_traffic','idea':'Improve genuinely useful public guidance and referral visibility. Do not infer message effectiveness from low samples.','automatic_action':'none'})
    elif audits/traffic<.02:
        plans.append({'priority':2,'signal':'low_consent_conversion','idea':'Review clarity and placement of the free audit call to action. Test a preapproved alternative after sufficient traffic.','automatic_action':'only_existing_ab_optimizer'})
    else:
        plans.append({'priority':3,'signal':'audit_interest','idea':'Improve the usefulness and speed of actual audit responses, then measure paid conversions separately.','automatic_action':'none'})
    if autonomy_score.get('jobs_by_state',{}).get('review',0)>0 or autonomy_score.get('open_incidents',0)>0:
        plans.insert(0,{'priority':0,'signal':'service_exception','idea':'Resolve delivery or worker incidents before scaling acquisition.','automatic_action':'pause_exceptional_work'})
    if autonomy_score.get('last_30_days',{}).get('reports_delivered',0)==0 and autonomy_score.get('last_30_days',{}).get('consented_audits',0)>0:
        plans.append({'priority':1,'signal':'audit_delivery_not_live','idea':'Test the transactional email configuration and audit delivery gate before promoting the free audit funnel.','automatic_action':'none'})
    return sorted(plans,key=lambda x:x['priority'])
