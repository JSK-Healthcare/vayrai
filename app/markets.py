"""Worldwide English-language market routing (country != payment-provider permission).

US-first acquisition. Subscription eligibility needs per-country provider + regulatory
verification. No blanket global switch can enable unreviewed territories.
"""
import json
import os
from pathlib import Path

CATALOG=json.loads((Path(__file__).with_name('country_catalog.json')).read_text(encoding='utf8'))
MARKETS=tuple((m['code'],m['name'],m['tier']) for m in CATALOG)+(('OTHER','Other country / territory (enquiries only)','review'),)
NAMES={code:name for code,name,_ in MARKETS}
TIERS={code:tier for code,_,tier in MARKETS}
PRIMARY='US'
COUNTRY_CODES=set(NAMES)-{'OTHER'}

def normalize_country(raw):
    code=str(raw or '').strip().upper()
    if code not in NAMES:
        raise ValueError('Please select a valid business country')
    return code

def country_options():
    return tuple({'code':code,'name':name,'tier':tier} for code,name,tier in MARKETS)

def country_codes_env(var):
    raw=os.getenv(var,'')
    codes={x.strip().upper() for x in raw.split(',') if x.strip()}
    # Safety: invalid codes or wildcard are an invalid policy, not an excuse
    # to silently enable every possible place.
    if codes-COUNTRY_CODES:
        return None
    return codes

def allowed_paid_markets():
    mode=os.getenv('PAID_MARKET_MODE','allowlist').lower()
    if mode=='owner_managed_global':
        # Operator accepts tax administration; this is NOT a declaration of
        # tax exemption or verified local compliance. Provider approval is
        # still required for every individual subscription.
        if os.getenv('OWNER_MANAGED_TAX','false')!='true':
            return set()
        documented=country_codes_env('PAYPAL_DOCUMENTED_BUYER_MARKETS')
        blocked=country_codes_env('BLOCKED_PAID_MARKETS')
        if not documented or blocked is None:
            return set()
        return documented-blocked
    if mode=='allowlist':
        configured=country_codes_env('ENABLED_PAID_MARKETS')
        if not configured:
            return set()
        if configured-{'US'} and not (
            os.getenv('INTERNATIONAL_MARKETS_REVIEWED','false').lower()=='true'
            and os.getenv('PAYPAL_MARKETS_VERIFIED','false').lower()=='true'
        ):
            return {'US'} if 'US' in configured else set()
        return configured
    if mode=='verified_global':
        if not (
            os.getenv('INTERNATIONAL_MARKETS_REVIEWED','false').lower()=='true'
            and os.getenv('PAYPAL_MARKETS_VERIFIED','false').lower()=='true'
        ):
            return set()
        # For global eligibility, provider+compliance teams approve *country lists*.
        # A single yes/no box or wildcard must not unlock the entire world.
        paypal=country_codes_env('PAYPAL_BUYER_MARKETS_VERIFIED')
        compliance=country_codes_env('COMPLIANCE_PAID_MARKETS_APPROVED')
        blocked=country_codes_env('BLOCKED_PAID_MARKETS')
        if any(x is None for x in (paypal,compliance,blocked)):
            return set()
        return (paypal & compliance)-blocked
    return set()

def checkout_country_enabled(code):
    return code in allowed_paid_markets()

def funnel_summary(conn, minimum=0):
    audits=[dict(row) for row in conn.execute('SELECT country_code,COUNT(*) count FROM audit_requests GROUP BY country_code ORDER BY count DESC')]
    paying=[dict(row) for row in conn.execute("SELECT country_code,COUNT(*) count FROM tenants WHERE status='active' GROUP BY country_code ORDER BY count DESC")]
    audit_total=sum(x['count'] for x in audits)
    us_count=sum(x['count'] for x in audits if x['country_code']=='US')
    return {'primary_market':'US','available_language':'English','currency':'USD',
        'us_share_of_audit_requests_pct':round(100*us_count/audit_total,1) if audit_total else None,
        'us_share_target_pct':max(50,min(95,int(os.getenv('US_AUDIT_SHARE_TARGET_PCT','70')))),
        'audit_requests_by_country':audits,'active_subscriptions_by_country':paying,
        'paid_markets_enabled':sorted(allowed_paid_markets()),
        'catalog_country_count':len(COUNTRY_CODES),
        'note':'Country self-reported; no IP geolocation, tax computation, or PayPal buyer-country attestation.'}
