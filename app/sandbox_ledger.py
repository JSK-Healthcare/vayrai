"""Append-only signed sandbox webhook evidence; never accesses production tables."""
import os
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit, unquote
import psycopg

SCHEMA = "vayrai_sandbox_billing"
ROLE = "vayrai_sandbox_ledger"
PROJECT = "tgyvhuvgyemicussiwme"
ALLOWED = {"PAYMENT.SALE.COMPLETED", "PAYMENT.SALE.REFUNDED", "PAYMENT.SALE.REVERSED",
    "BILLING.SUBSCRIPTION.CREATED", "BILLING.SUBSCRIPTION.ACTIVATED",
    "BILLING.SUBSCRIPTION.CANCELLED", "BILLING.SUBSCRIPTION.SUSPENDED",
    "BILLING.SUBSCRIPTION.EXPIRED", "BILLING.SUBSCRIPTION.PAYMENT.FAILED"}

def enabled():
    return os.getenv("SANDBOX_LEDGER_REQUIRED") == "true"

def connect():
    if not enabled() or os.getenv("PAYPAL_MODE") != "sandbox":
        raise ValueError("Sandbox ledger not enabled")
    url = os.environ["SANDBOX_DATABASE_URL"]
    u = urlsplit(url)
    if (u.scheme not in ("postgresql", "postgres") or u.username != ROLE+"."+PROJECT
            or not u.password or u.path != "/postgres" or u.port != 5432
            or not re.fullmatch(r"aws-[0-9]+-us-east-2\.pooler\.supabase\.com", u.hostname or "")
            or u.query or u.fragment):
        raise ValueError("Sandbox role and project required")
    c = psycopg.connect(host=u.hostname, port=5432, dbname="postgres",
        user=unquote(u.username), password=unquote(u.password),
        sslmode="verify-full", sslrootcert="/etc/secrets/sandbox-supabase-ca.crt",
        connect_timeout=8, prepare_threshold=None, options="-c statement_timeout=10000")
    try:
        role, has_runtime = c.execute("SELECT current_user, has_schema_privilege(current_user,'vayrai_runtime_stage','USAGE')").fetchone()
        if role != ROLE or has_runtime:
            raise ValueError("Unexpected database privileges")
        c.commit()
        return c
    except Exception:
        c.close()
        raise

def safe_id(value, subscription=False):
    pattern = r"I-[A-Za-z0-9-]{1,90}" if subscription else r"[A-Za-z0-9_-]{1,120}"
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else None

def facts(event):
    kind = event.get("event_type")
    if kind not in ALLOWED:
        return None
    resource = event["resource"]
    event_id = safe_id(event["id"])
    if not event_id:
        raise ValueError("Invalid event identifier")
    ident = safe_id(resource.get("billing_agreement_id"), True)
    sale = None
    valid = False
    if kind.startswith("BILLING.SUBSCRIPTION."):
        ident = safe_id(resource.get("id"), True)
    elif kind == "PAYMENT.SALE.COMPLETED":
        sale = safe_id(resource.get("id"))
        amount = resource.get("amount", {})
        try:
            valid = bool(sale and ident and amount.get("currency") == "USD" and Decimal(str(amount.get("total"))) == Decimal("300.00"))
        except (InvalidOperation, TypeError, ValueError, AttributeError):
            valid = False
    else:
        sale = safe_id(resource.get("sale_id"))
    return (event_id, kind, ident, sale, valid)

def add_subscription(ident, plan):
    if not safe_id(ident, True) or plan != "professional":
        raise ValueError("Invalid sandbox subscription")
    with connect() as c:
        c.execute("INSERT INTO vayrai_sandbox_billing.subscriptions(id,plan) VALUES (%s,%s) ON CONFLICT DO NOTHING", (ident,plan))

def record(event):
    row = facts(event)
    if row is None:
        return False
    with connect() as c:
        r = c.execute("INSERT INTO vayrai_sandbox_billing.events(event_id,kind,subscription_id,sale_id,payment_valid) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING RETURNING event_id", row)
        return r.fetchone() is not None

def summarize(subs, rows):
    output = {}
    for ident, plan in subs:
        linked = [r for r in rows if r[2] == ident]
        sales = {r[3] for r in linked if r[1] == "PAYMENT.SALE.COMPLETED" and r[3] and r[4]}
        linked = [r for r in rows if r[2] == ident or (r[3] in sales and r[1] in ("PAYMENT.SALE.REFUNDED","PAYMENT.SALE.REVERSED"))]
        kinds = sorted({r[1] for r in linked})
        substate = "pending"
        for k, state in (("ACTIVATED","active"),("SUSPENDED","suspended"),("EXPIRED","expired"),("CANCELLED","cancelled")):
            if "BILLING.SUBSCRIPTION."+k in kinds:
                substate = state
        review = any(k in kinds for k in ("PAYMENT.SALE.REFUNDED","PAYMENT.SALE.REVERSED","BILLING.SUBSCRIPTION.PAYMENT.FAILED"))
        output[ident] = {"plan":plan,"subscription_state":substate,
            "payment_state":"review_required" if review else ("sandbox_payment_verified" if sales else "pending"),
            "unique_verified_sales":len(sales),"verified_events":kinds,"event_count":len(linked)}
    return output

def snapshot():
    with connect() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        subs = c.execute("SELECT id,plan FROM vayrai_sandbox_billing.subscriptions ORDER BY created_at,id LIMIT 51").fetchall()
        rows = c.execute("SELECT event_id,kind,subscription_id,sale_id,payment_valid FROM vayrai_sandbox_billing.events ORDER BY received_at,event_id LIMIT 5001").fetchall()
        if len(subs)>50 or len(rows)>5000:
            raise ValueError("Sandbox ledger capacity exceeded")
        return summarize(subs,rows)
