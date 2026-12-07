"""Non-secret launch readiness checks. Configuration is not proof of activation."""
import os
from pathlib import Path
from . import model_router, workforce, autonomy, nexus_intelligence
def flag(name):return os.getenv(name,"false").lower()=="true"
def present(*keys):return all(bool(os.getenv(k,"").strip()) for k in keys)
def snapshot(db_path,site,mode,smtp_ready,payment_ready,worker_ready):
    # An operator must verify the real mount and a restore; no flag is set by this checker.
    required=("LEGAL_APPROVED","PRIVACY_TERMS_APPROVED","PAYPAL_WEBHOOK_TESTED","PAYPAL_BILLING_RECONCILED","PORTAL_SECURITY_REVIEWED","CANCELLATION_REFUND_TESTED","DATABASE_BACKUP_VERIFIED","HOSTING_SECURITY_TESTED")
    p=Path(db_path)
    mount=os.getenv("VAYRAI_PERSISTENT_MOUNT","")
    disk_ok=bool(mount and p.is_absolute() and Path(mount).is_absolute() and p.resolve().is_relative_to(Path(mount).resolve()) and p.is_file())
    rows={
      "demo_only":flag("NEXUS_PUBLIC_DEMO_ONLY"),
      "https_origin_configured":site.startswith("https://"),
      "database_on_declared_storage_path":disk_ok,
      "durable_storage_attested":flag("NEXUS_DURABLE_STORAGE_VERIFIED"),
      "backup_restore_attested":flag("DATABASE_BACKUP_VERIFIED"),
      "private_encryption_configured":nexus_intelligence.knowledge_ready(),
      "model_provider_configuration":model_router.catalog(),
      "ai_available_by_configuration":model_router.available(),
      "worker_authorized":bool(worker_ready),
      "worker_heartbeat_verified":False, # not inferred from enable flag
      "email_configured":bool(smtp_ready),
      "paypal_mode":mode,
      "paypal_configuration_present":present("PAYPAL_CLIENT_ID","PAYPAL_CLIENT_SECRET","PAYPAL_PLAN_STARTER","PAYPAL_PLAN_GROWTH","PAYPAL_WEBHOOK_ID"),
      "billing_configuration_ready":bool(payment_ready),
      "social_publishing_authorized":flag("SOCIAL_PUBLISH_ENABLED"),
      "unconfirmed_launch_approvals":[k for k in required if not flag(k)],
    }
    # Do not claim commercial readiness: provider authentication, delivery, uptime and
    # end-to-end payment reconciliation need separate observed evidence.
    return {"checks":rows,"commercial_readiness_verified":False,"note":"Read-only configuration report. No secrets, external API calls or customer records. Runtime tests and documented approvals are required."}
