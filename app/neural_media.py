"""Gated public-brand neural background generation using a fixed Workers AI endpoint.
No private prompts, customer records, paid fallback or automatic billing changes.
The owner must confirm account-wide free-only enforcement and commercial terms.
"""
import base64,io,json,os,re
import httpx
from PIL import Image
from . import model_router
MODEL="@cf/black-forest-labs/flux-1-schnell"
PROMPT="Abstract premium technology campaign background, dark midnight navy and luminous cyan orbital light, flowing elegant geometric network, minimal clean composition, no text, no logos, no people, no letters."
def ready():
    return (os.getenv("CREATIVE_NEURAL_IMAGE_ENABLED")=="true"
            and os.getenv("CREATIVE_CF_FREE_ONLY_CONFIRMED")=="true"
            and os.getenv("CREATIVE_CF_MEDIA_TERMS_REVIEWED")=="true"
            and model_router.flag("PRIVACY_TERMS_APPROVED")
            and bool(re.fullmatch(r"[a-fA-F0-9]{32}",os.getenv("CLOUDFLARE_ACCOUNT_ID","")))
            and bool(os.getenv("CLOUDFLARE_AI_TOKEN")))
def decode(data):
    if not isinstance(data,dict) or data.get("success") is not True:raise ValueError("Provider image unavailable")
    s=data.get("result",{}).get("image")
    if not isinstance(s,str) or len(s)>5_500_000:raise ValueError("Invalid provider image")
    try:
        raw=base64.b64decode(s,validate=True)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("JPEG","PNG","WEBP") or not 256<=im.width<=2048 or not 256<=im.height<=2048:raise ValueError("Unexpected media dimensions")
            im.load();return im.convert("RGB")
    except (OSError,ValueError,Image.DecompressionBombError) as e:raise ValueError("Invalid provider image") from None
async def generate(db,client=None):
    if not ready():raise ValueError("Neural image provider not authorised")
    # One attempt per UTC day shared with the durable DB; failures consume the cap.
    from . import commercial_growth
    from datetime import datetime,timezone
    key="creative:neural:"+datetime.now(timezone.utc).date().isoformat()
    with db() as c:
        if not commercial_growth.reserve_once(c,key):raise ValueError("Daily neural image limit reached")
    url="https://api.cloudflare.com/client/v4/accounts/"+os.environ["CLOUDFLARE_ACCOUNT_ID"]+"/ai/run/"+MODEL
    async def perform(c):
        async with c.stream("POST",url,headers={"Authorization":"Bearer "+os.environ["CLOUDFLARE_AI_TOKEN"],"Accept":"application/json"},json={"prompt":PROMPT,"steps":4},follow_redirects=False) as r:
            if r.status_code!=200:raise ValueError("Neural image provider unavailable")
            buf=bytearray()
            async for b in r.aiter_bytes():
                buf.extend(b)
                if len(buf)>6_000_000:raise ValueError("Provider response too large")
        return decode(json.loads(buf))
    if client is not None:return await perform(client)
    async with httpx.AsyncClient(timeout=45,trust_env=False,follow_redirects=False) as c:return await perform(c)
