import asyncio,sqlite3,secrets
from contextlib import nullcontext
from urllib.parse import parse_qs,urlsplit
from pathlib import Path
import httpx,pytest
from cryptography.fernet import Fernet
from jinja2 import Template
from app import tiktok_post as tk

INFO=dict(creator_username="jskhealthcare",creator_nickname="JSK Healthcare",privacy_level_options=["PUBLIC_TO_EVERYONE","SELF_ONLY"],max_video_post_duration_sec=60,comment_disabled=False,duet_disabled=True,stitch_disabled=True)
FORM=dict(consent="yes",privacy="SELF_ONLY",title="An original",brand="on",commercial="on")

def mp4():
    num=lambda i:i.to_bytes(4,"big")
    box=lambda k,d:num(8+len(d))+k+d
    return box(b"ftyp",b"isom")+box(b"moov",box(b"mvhd",bytes(12)+num(1000)+num(6000)))

@pytest.mark.parametrize("change",[{"privacy":"PUBLIC_TO_EVERYONE"},{"privacy":""},{"consent":""},{"duet":"on"},{"partner":"on"},{"brand":""},{"commercial":""},{"title":"x"*2201}])
def test_block(change):
    with pytest.raises(ValueError):tk.metadata({**FORM,**change},INFO,6)

def test_bounds():
    assert tk.duration(mp4())==6
    for bad in (b"",mp4()[:-1],bytes(200)):
        with pytest.raises(ValueError):tk.duration(bad)
    for secs in (2,61):
        with pytest.raises(ValueError):tk.metadata(FORM,INFO,secs)
    out=Template((Path(__file__).parents[1]/"app/templates/tiktok_review.html").read_text()).render(creator=INFO,nonce="abc")
    assert "Only me" in out and 'value="PUBLIC_TO_EVERYONE" disabled' in out and 'name="duet" disabled' in out

def test_flow(monkeypatch):
    db=sqlite3.connect(":memory:",isolation_level=None)
    key=Fernet(Fernet.generate_key())
    monkeypatch.setattr(tk.base.nexus_intelligence,"cipher",lambda:key,raising=False)
    monkeypatch.setattr(tk.base,"store",lambda:nullcontext(db))
    monkeypatch.setattr(tk.net,"sandbox",lambda t,n:t==tk.TENANT and n=="TikTok")
    monkeypatch.setattr(tk.base,"enabled",lambda:True)
    with pytest.raises(ValueError):tk.start()
    tk.net.save(tk.TENANT,"TikTok","verified")
    url,browser=tk.start()
    args=parse_qs(urlsplit(url).query)
    assert args["scope"]==["video.publish"]
    state=args["state"][0]
    calls=[]
    def mock(req):
        path=req.url.path
        calls.append(path)
        data={}
        if path.endswith("/token/"):
            return httpx.Response(200,json=dict(scope="video.publish",open_id="verified",access_token="test-access"))
        if path.endswith("/query/"):data=INFO
        elif path.endswith("/init/"):
            assert b"SELF_ONLY" in req.content
            data=dict(upload_url="https://open-upload.tiktokapis.com/upload/",publish_id="xyz")
        elif path.endswith("/upload/"):
            assert "authorization" not in req.headers and req.content==mp4()
            return httpx.Response(201)
        elif path.endswith("/fetch/"):data=dict(status="PUBLISH_COMPLETE")
        else:raise AssertionError
        return httpx.Response(200,json=dict(data=data,error=dict(code="ok")))
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(mock),**kw))
    with pytest.raises(ValueError):asyncio.run(tk.connect(secrets.token_urlsafe(32),state,"code"))
    info,nonce=asyncio.run(tk.connect(browser,state,"code"))
    assert len(calls)==2
    form=dict(FORM,nonce=nonce)
    with pytest.raises(ValueError):asyncio.run(tk.publish(browser,dict(form,consent=""),mp4()))
    assert len(calls)==2
    receipt=asyncio.run(tk.publish(browser,form,mp4()))
    with pytest.raises(ValueError):asyncio.run(tk.publish(browser,form,mp4()))
    assert asyncio.run(tk.status(browser,receipt))==("PUBLISH_COMPLETE",None)
    assert calls.count("/upload/")==1

@pytest.mark.parametrize("mastodon",[True,False])
@pytest.mark.parametrize("verified",[True,False])
def test_live_social_template(mastodon,verified):
    src=(Path(__file__).parents[1]/"app/templates/tenant_social.html").read_text()
    tmpl=Template(src.replace("{% extends 'base.html' %}",""))
    item=dict(name="TikTok",anchor="tiktok",sandbox=True,observed="2026-12-17" if verified else None,identity_check=True,implemented=True,ready=True)
    page=tmpl.render(providers=[item],token="test",mastodon_publish=mastodon,data={},extra={})
    assert ("Review a TikTok video" in page)==verified
    assert ("Publish a Mastodon post" in page)==mastodon
    if verified:
        assert page.index('id="tiktok"')<page.index("Review a TikTok video")
