"""Single-use, private TikTok video review for the verified JSK account."""
import time, secrets, os, logging, re
from urllib.parse import urlencode, urlsplit
import httpx
from . import tenant_social as base, network_identity as net, pilot_access

TENANT = pilot_access.ID
COOKIE = "__Host-vayrai-tk-publish"
API = "https://open.tiktokapis.com/v2/post/publish/"
LIMIT = 16*1024*1024
log = logging.getLogger("vayrai.tiktok")
# Only documented, fixed codes are safe to emit. Never log provider messages,
# response bodies, upload URLs, access tokens, user IDs or publish IDs.
SAFE_CODES = frozenset({
    "ok", "invalid_param", "access_token_invalid", "scope_not_authorized",
    "privacy_level_option_mismatch", "reached_active_user_cap",
    "spam_risk_too_many_posts", "spam_risk_user_banned_from_posting",
    "unaudited_client_can_only_post_to_private_accounts",
    "url_ownership_unverified", "rate_limit_exceeded", "spam_risk_too_many_pending_share",
})
SAFE_PATHS = frozenset({"creator_info/query", "video/init", "inbox/video/init", "status/fetch"})

class FlowError(ValueError):
    def __init__(self, stage):
        super().__init__("TikTok private review check failed")
        self.stage = stage

def require(ok, stage="validation"):
    if not ok:
        raise FlowError(stage)

def report_failure(exc):
    # Never log str(exc) or exc_info; network exceptions may include signed URLs.
    stage = exc.stage if isinstance(exc, FlowError) else "unexpected"
    log.warning("tiktok_submit_failed stage=%s exception=%s", stage, type(exc).__name__)


def production_pilot(tenant):
    """A separate Direct Post approval is mandatory even with live Login Kit."""
    return bool(tenant == TENANT and pilot_access.enabled() and net.ready("TikTok")
                and os.getenv("TIKTOK_PRIVATE_DIRECT_POST_APPROVED") == "true"
                and not net.sandbox(tenant,"TikTok"))


def gate():
    sandbox = net.sandbox(TENANT,"TikTok")
    require((sandbox or production_pilot(TENANT)) and "TikTok" in net.listing(TENANT))
    return "SANDBOX_" if sandbox else ""


def binding(prefix):
    # Never reuse a sandbox grant after switching environments or accounts.
    name = "TikTok-sandbox" if prefix else "TikTok"
    with base.store() as c:
        row = c.execute("SELECT evidence FROM network_checks WHERE tenant=? AND network=? AND expires>?",
                        (TENANT,name,int(time.time()))).fetchone()
    require(row)
    uid = base.decode(TENANT,"check:"+name,row[0])["id"]
    return {"mode":name,"client":base.hashval(net.setting("TikTok",prefix+"CLIENT_ID")),"id":uid}


def checked_session(browser,nonce,stage):
    prefix = gate()
    saved = session(browser,nonce,stage)
    require(saved.get("binding")==binding(prefix), "account_binding")
    return prefix, saved

def session(browser,nonce,stage,data=None):
    require(base.valid_nonce(browser) and base.valid_nonce(nonce))
    now=int(time.time())
    with base.store() as c:
        c.execute("CREATE TABLE IF NOT EXISTS tiktok_pilot(browser TEXT PRIMARY KEY, nonce TEXT, stage TEXT, expires INTEGER, payload BLOB)")
        c.execute("DELETE FROM tiktok_pilot WHERE expires<=?",(now,))
        binding=(base.hashval(browser),base.hashval(nonce),stage)
        if data is not None:
            c.execute("INSERT OR REPLACE INTO tiktok_pilot VALUES(?,?,?,?,?)",
                      (*binding,now+900,base.encode(TENANT,stage,data)))
            return
        row=c.execute("DELETE FROM tiktok_pilot WHERE browser=? AND nonce=? AND stage=? AND expires>? RETURNING payload",(*binding,now)).fetchone()
        require(row, "session_expired_or_consumed")
        return base.decode(TENANT,stage,row[0])

def start(mode="publish"):
    prefix=gate()
    require(mode in ("publish","draft"))
    # Draft uploads are sandbox-only until separately approved for production.
    require(mode!="draft" or prefix=="SANDBOX_")
    browser,state=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
    session(browser,state,"login",{"binding":binding(prefix),"mode":mode})
    args=dict(client_key=net.setting("TikTok",prefix+"CLIENT_ID"),scope="video.upload" if mode=="draft" else "video.publish",
              state="post_"+state,response_type="code",redirect_uri=net.callback("TikTok"))
    return net.PROVIDERS["TikTok"][0]+"?"+urlencode(args),browser

async def api(h,token,path,body):
    stage = path if path in SAFE_PATHS else "unknown_endpoint"
    try:
        res=await h.post(API+path+"/",headers=base.headers(token),json=body)
    except httpx.RequestError:
        log.warning("tiktok_provider_network_error endpoint=%s", stage)
        raise FlowError(stage) from None
    try:
        obj=res.json()
        raw_code=obj.get("error", {}).get("code")
        code=raw_code if isinstance(raw_code, str) and raw_code in SAFE_CODES else "unknown"
    except (ValueError, AttributeError, TypeError):
        obj,code={},"invalid_response"
    if not 200 <= res.status_code < 300 or code != "ok":
        log.warning("tiktok_provider_error endpoint=%s http_status=%s code=%s",
                    stage, res.status_code, code)
        raise FlowError(stage)
    require(isinstance(obj.get("data"), dict), stage)
    return obj["data"]

async def transfer(h, init, video):
    # Accept only upload-specific names within TikTok's API domain. The
    # provider supplies the URL; clients cannot choose the destination.
    allowed_hosts = {"open-upload.tiktokapis.com", "open-upload-i18n.tiktokapis.com",
                     "open-upload-sg.tiktokapis.com"}
    host_class = "invalid_url"
    diagnostic_host = "withheld"
    scheme_ok = port_ok = userinfo_ok = fragment_ok = False
    try:
        url = urlsplit(init["upload_url"])
        host = url.hostname or ""
        regional = bool(re.fullmatch(r"upload\.[a-z0-9-]{1,16}\.tiktokapis\.com", host))
        host_ok = host in allowed_hosts or regional
        if host in allowed_hosts:
            host_class = "canonical"
        elif regional:
            host_class = "regional_upload"
        elif host.endswith(".tiktokapis.com"):
            host_class = "other_tiktok_api"
        elif host.endswith(".tiktokcdn.com") or host.endswith(".tiktok.com"):
            host_class = "other_tiktok_domain"
        else:
            host_class = "untrusted"
        scheme_ok = url.scheme == "https"
        port_ok = url.port in (None, 443)
        userinfo_ok = url.username is None and url.password is None
        fragment_ok = not url.fragment
        allowed = host_ok and scheme_ok and port_ok and userinfo_ok and fragment_ok
        # A DNS hostname from the authenticated provider response is sufficient
        # to investigate a rejected TikTok API destination. Do not expose path,
        # query, fragment, credentials, untrusted names or malformed labels.
        if (host_class == "other_tiktok_api" and scheme_ok and port_ok and userinfo_ok and fragment_ok
                and len(host) <= 253 and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.){1,4}tiktokapis\.com", host)):
            diagnostic_host = host
    except (KeyError, TypeError, ValueError):
        allowed = False
    if not allowed:
        # Keep the allowlist unchanged. Log only the validated DNS name or a fixed placeholder.
        log.warning("tiktok_upload_destination_rejected host_class=%s https=%s port_ok=%s userinfo_ok=%s fragment_ok=%s diagnostic_host=%s",
                    host_class, scheme_ok, port_ok, userinfo_ok, fragment_ok, diagnostic_host)
        raise FlowError("upload_host")
    log.info("tiktok_upload_destination host_class=%s", host_class)
    try:
        result=await h.put(init["upload_url"],content=video,follow_redirects=False,headers={
            "Content-Type":"video/mp4","Content-Range":f"bytes 0-{len(video)-1}/{len(video)}"})
    except httpx.RequestError:
        log.warning("tiktok_transfer_network_error")
        raise FlowError("upload_put") from None
    if result.status_code != 201:
        log.warning("tiktok_transfer_error http_status=%s", result.status_code)
        raise FlowError("upload_put")

async def creator(h,token):
    info=await api(h,token,"creator_info/query",{})
    require(info.get("creator_nickname") and info.get("creator_username","").lower()=="jskhealthcare")
    require("SELF_ONLY" in info["privacy_level_options"] and info["max_video_post_duration_sec"]>=3)
    return info

async def connect(browser,state,code):
    gate()
    require(state.startswith("post_") and 0<len(code)<=4096)
    prefix,saved=checked_session(browser,state[5:],"login")
    async with httpx.AsyncClient(timeout=15,trust_env=False) as h:
        auth=base.result(await h.post(net.PROVIDERS["TikTok"][1],data=dict(
            client_key=net.setting("TikTok",prefix+"CLIENT_ID"),
            client_secret=net.setting("TikTok",prefix+"CLIENT_SECRET"),code=code,
            grant_type="authorization_code",redirect_uri=net.callback("TikTok"))))
        mode=saved.get("mode","publish")
        require(mode in ("publish","draft") and (mode!="draft" or prefix=="SANDBOX_"))
        scope="video.upload" if mode=="draft" else "video.publish"
        require(scope in auth["scope"].split(","))
        require(saved["binding"]["id"]==auth["open_id"])
        token=auth["access_token"]
        # Creator info requires video.publish. Do not request it for a draft-only grant.
        info={"draft":True,"max_video_post_duration_sec":60} if mode=="draft" else await creator(h,token)
    nonce=secrets.token_urlsafe(32)
    session(browser,nonce,"consent",{"token":token,"binding":saved["binding"],"mode":mode})
    return info,nonce

def duration(video):
    require(16<=len(video)<=LIMIT and video[4:8]==b"ftyp")
    def number(b):return int.from_bytes(b,"big")
    def find(data,kind):
        pos=0
        for _ in range(1024):
            require(pos+8<=len(data))
            size=number(data[pos:pos+4])
            require(size>=8 and pos+size<=len(data))
            if data[pos+4:pos+8]==kind:return data[pos+8:pos+size]
            pos+=size
        raise ValueError
    header=find(find(memoryview(video),b"moov"),b"mvhd")
    require(header and header[0] in (0,1))
    offset=20 if header[0] else 12
    end=offset+(12 if header[0] else 8)
    require(len(header)>=end)
    scale=number(header[offset:offset+4])
    require(scale)
    return number(header[offset+4:end])/scale

def metadata(f,info,seconds):
    require(f.get("consent")=="yes" and f.get("privacy")=="SELF_ONLY")
    require("SELF_ONLY" in info["privacy_level_options"] and 3<=seconds<=info["max_video_post_duration_sec"])
    require(not f.get("partner") and bool(f.get("commercial"))==bool(f.get("brand")))
    title=f.get("title","").strip()
    require(len(title.encode("utf-16-le"))<=4400)
    post=dict(title=title,privacy_level="SELF_ONLY",brand_content_toggle=False,
              brand_organic_toggle=bool(f.get("brand")),is_aigc=bool(f.get("ai")))
    for key in ("comment","duet","stitch"):
        require(not f.get(key) or info.get(key+"_disabled",True) is False)
        post["disable_"+key]=not bool(f.get(key))
    return post

async def publish(browser,f,video):
    gate()
    require(f.get("consent")=="yes")
    seconds=duration(video)
    _,saved=checked_session(browser,f["nonce"],"consent")
    require(saved.get("mode","publish")=="publish")
    token=saved["token"]
    async with httpx.AsyncClient(timeout=45,trust_env=False,follow_redirects=False) as h:
        post=metadata(f,await creator(h,token),seconds)
        size=len(video)
        init=await api(h,token,"video/init",dict(post_info=post,source_info=dict(
            source="FILE_UPLOAD",video_size=size,chunk_size=size,total_chunk_count=1)))
        await transfer(h, init, video)
        nonce=secrets.token_urlsafe(32)
        session(browser,nonce,"status",dict(token=token,publish_id=init["publish_id"],binding=saved["binding"],mode="publish"))
        return nonce

async def upload_draft(browser,f,video):
    require(f.get("consent")=="yes")
    require(3<=duration(video)<=60)
    prefix,saved=checked_session(browser,f["nonce"],"consent")
    require(prefix=="SANDBOX_" and saved.get("mode")=="draft")
    token=saved["token"]
    async with httpx.AsyncClient(timeout=45,trust_env=False,follow_redirects=False) as h:
        size=len(video)
        init=await api(h,token,"inbox/video/init",dict(source_info=dict(
            source="FILE_UPLOAD",video_size=size,chunk_size=size,total_chunk_count=1)))
        await transfer(h, init, video)
        nonce=secrets.token_urlsafe(32)
        session(browser,nonce,"status",dict(token=token,publish_id=init["publish_id"],
                  binding=saved["binding"],mode="draft"))
        return nonce

async def status(browser,nonce):
    gate()
    prefix,saved=checked_session(browser,nonce,"status")
    mode=saved.get("mode","publish")
    require(mode in ("publish","draft") and (mode!="draft" or prefix=="SANDBOX_"))
    async with httpx.AsyncClient(timeout=15,trust_env=False) as h:
        data=await api(h,saved["token"],"status/fetch",{"publish_id":saved["publish_id"]})
    if data["status"]=="FAILED":
        return "FAILED",None
    if mode=="draft" and data["status"] in ("SEND_TO_USER_INBOX","PUBLISH_COMPLETE"):
        return ("SEND_TO_USER_INBOX" if data["status"]=="SEND_TO_USER_INBOX" else "DRAFT_PUBLISHED_BY_USER"),None
    if mode=="publish" and data["status"]=="PUBLISH_COMPLETE":
        return "PUBLISH_COMPLETE",None
    new=secrets.token_urlsafe(32)
    session(browser,new,"status",saved)
    return "PROCESSING",new
