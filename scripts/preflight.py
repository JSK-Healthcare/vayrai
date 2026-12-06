"""Fail-closed deployment checklist. No secrets printed or transmitted."""
import json
import os
from urllib.parse import urlparse
from app import markets


def truthy(k): return os.getenv(k,'false').lower()=='true'

def present(*names): return all(len(os.getenv(x,''))>0 for x in names)

def inspect():
    url=os.getenv('APP_BASE_URL','')
    u=urlparse(url)
    domain=u.hostname or ''
    checks={
      'public_https_domain':u.scheme=='https' and bool(domain) and not domain.endswith('.localhost'),
      'legal_approval':truthy('LEGAL_APPROVED'),
      'business_contact_and_compliance':present('PUBLIC_LEGAL_ENTITY','PUBLIC_SUPPORT_EMAIL','PUBLIC_BUSINESS_ADDRESS'),
      'private_admin_key':len(os.getenv('AUTONOMY_OPS_SECRET',''))>=32,
      'private_growth_key':len(os.getenv('GROWTH_OPS_SECRET',''))>=32,
      'smtp':present('SMTP_HOST','SMTP_USERNAME','SMTP_PASSWORD','SMTP_FROM'),
      'paypal_sandbox_or_live_keys':present('PAYPAL_CLIENT_ID','PAYPAL_CLIENT_SECRET','PAYPAL_WEBHOOK_ID','PAYPAL_PLAN_STARTER','PAYPAL_PLAN_GROWTH'),
      'paypal_mode_valid':os.getenv('PAYPAL_MODE','sandbox') in ('sandbox','live'),
      'data_retention_documented':truthy('DATA_RETENTION_APPROVED'),
      'backup_verified':truthy('DATABASE_BACKUP_VERIFIED'),
      'billing_reconciliation_verified':truthy('PAYPAL_BILLING_RECONCILED'),
      'payment_webhook_tested':truthy('PAYPAL_WEBHOOK_TESTED'),
      'authentication_reviewed':truthy('PORTAL_SECURITY_REVIEWED'),
      'refund_cancel_tested':truthy('CANCELLATION_REFUND_TESTED'),
      'incident_owner':present('INCIDENT_CONTACT_EMAIL'),
      'privacy_legal_page_finalised':truthy('PRIVACY_TERMS_APPROVED'),
      'hosting_security_tested':truthy('HOSTING_SECURITY_TESTED'),
      'ai_cost_controls_verified':truthy('AI_PROVIDER_BUDGET_VERIFIED'),
      'us_primary_market':markets.PRIMARY=='US',
      'international_payment_market_gates': (not (markets.allowed_paid_markets()-{'US'}) or (truthy('INTERNATIONAL_MARKETS_REVIEWED') and truthy('PAYPAL_MARKETS_VERIFIED'))),
      'global_market_policy_configured':(os.getenv('PAID_MARKET_MODE','allowlist')!='verified_global' or bool(markets.allowed_paid_markets())), 
    }
    return {'ready_for_real_customers':all(checks.values()),
            'passed':sum(checks.values()),'total':len(checks),
            'failed':[k for k,v in checks.items() if not v],
            'important':'Flags are operator attestations, not independent proof. Confirm each test before enabling production.'}

if __name__=='__main__':
    result=inspect()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['ready_for_real_customers'] else 2)
