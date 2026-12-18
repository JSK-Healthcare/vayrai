"""Offline integration tests. Never use a real Google token or customer channel."""
import os
import sqlite3
import unittest
from contextlib import nullcontext
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

import httpx
import jinja2
from cryptography.fernet import Fernet

from app import youtube_publishing as y

CID = "UC"+"x"*22
MEDIA = b"0000ftypmp42private-video"
FORM = dict(title="Launch",description="Company",visibility="private",kids="no",synthetic="yes")
TOKEN = "mock-private-refresh-"+"a"*30


class Publishing(unittest.IsolatedAsyncioTestCase):
    def mock(self, r):
        path = r.url.path
        self.calls.append(r)
        if path == "/token":
            if self.revoked:
                return httpx.Response(400,json={"error":"invalid_grant"})
            data = dict(access_token="z"*40,scope=self.scope,refresh_token=TOKEN)
        elif path == "/revoke":
            data = {}
        elif path.endswith("/channels"):
            data = {"items":[dict(id=self.channel,snippet=dict(title="Channel"))]}
        elif path.endswith("commentThreads"):
            parent = dict(id="parent",snippet=dict(textDisplay="<hello>", authorDisplayName="Tester"))
            data = {"items":[dict(snippet=dict(videoId="vid",canReply=True,topLevelComment=parent))]}
        elif path.endswith("videos") and r.method == "GET":
            data = {"items":[dict(id="vid",snippet=dict(channelId=CID,title="The video"))]}
        elif path.endswith("comments") and r.method == "GET":
            data = {"items":[dict(id="parent",snippet=dict(videoId="vid",textDisplay=self.comment))]}
        else:
            assert path in ("/youtube/v3/comments","/upload/youtube/v3/videos")
            self.writes.append(r)
            if self.timeout:
                raise httpx.ReadTimeout("ambiguous")
            data = dict(id="receipt",status=dict(privacyStatus="private"))
        return httpx.Response(200,json=data)

    async def asyncSetUp(self):
        c = sqlite3.connect(":memory:",isolation_level=None)
        c.row_factory=sqlite3.Row
        self.c=c
        self.addCleanup(c.close)
        self.calls,self.writes=[],[]
        self.scope,self.channel,self.comment=y.SCOPE,CID,"<hello>"
        self.revoked=self.timeout=False
        self.enterContext(patch.dict(os.environ,YOUTUBE_CLIENT_ID="0123456789.apps.googleusercontent.com",
            YOUTUBE_CLIENT_SECRET="sample-secret-123",YOUTUBE_STUDIO_MODE="approved",YOUTUBE_STUDIO_SEND="true"))
        self.enterContext(patch.object(y.base,"enabled",return_value=True))
        self.enterContext(patch.object(y.base,"store",side_effect=lambda:nullcontext(c)))
        self.enterContext(patch.object(y.base.nexus_intelligence,"cipher",return_value=Fernet(Fernet.generate_key()),create=True))
        self.enterContext(patch.object(y,"client",side_effect=lambda:httpx.AsyncClient(transport=httpx.MockTransport(self.mock))))
        self.clock=self.enterContext(patch.object(y,"now",return_value=1800000000))
        self.ok=lambda t:t=="a"
        url,self.browser=y.start("a")
        self.q=parse_qs(urlsplit(url).query)
        self.state=self.q["state"][0]
        with self.assertRaises(ValueError):
            await y.finish(self.state,"b"*43,"code",self.ok)
        await y.finish(self.state,self.browser,"code",self.ok)
        self.ref=y.dashboard("a")["ref"]

    def draft(self,**changes):
        y.draft("a",self.ref,{**FORM,**changes},MEDIA)
        return y.dashboard("a")["items"][0]["id"]

    def approve(self,item):
        y.control("a",self.ref,"approve",item,True)

    async def test_oauth_and_secrecy(self):
        self.assertEqual(self.q["scope"],[y.SCOPE])
        self.assertEqual(self.q["access_type"],["offline"])
        self.assertEqual(self.q["code_challenge_method"],["S256"])
        with self.assertRaises(ValueError):
            await y.finish(self.state,self.browser,"code",self.ok)
        self.assertNotIn(TOKEN.encode(), self.c.execute("SELECT secret FROM y_account").fetchone()[0])
        self.assertNotIn(TOKEN,str(y.dashboard("a")))
        self.assertFalse(y.dashboard("other")["connected"])

    async def test_approval_and_isolation(self):
        item=self.draft()
        self.assertEqual(y.preview("a",self.ref,item),MEDIA)
        self.assertNotIn(MEDIA,self.c.execute("SELECT media FROM y_item").fetchone()[0])
        with self.assertRaises(ValueError):
            y.preview("other",self.ref,item)
        with self.assertRaises(ValueError):
            y.control("a",self.ref,"approve",item)
        with self.assertRaises(ValueError):
            y.control("b",self.ref,"approve",item,True)
        await y.tick(self.ok)
        self.assertFalse(self.writes)
        self.approve(item)
        with self.assertRaises(ValueError):
            self.approve(item)
        await y.tick(self.ok)
        await y.tick(self.ok)
        self.assertEqual(len(self.writes),1)
        self.assertIn(MEDIA,self.writes[0].content)
        self.assertIn(b'"privacyStatus": "private"',self.writes[0].content)
        self.assertEqual(y.dashboard("a")["items"][0]["status"],"accepted")
        self.assertIsNone(self.c.execute("SELECT media FROM y_item").fetchone()[0])

    async def test_schedule(self):
        target=y.now()+3600
        item=self.draft(when=datetime.fromtimestamp(target,timezone.utc).strftime("%Y-%m-%dT%H:%M"))
        self.approve(item)
        await y.tick(self.ok)
        self.assertFalse(self.writes)
        self.clock.return_value=target
        await y.tick(self.ok)
        self.assertEqual(len(self.writes),1)

    async def test_pause_resume_cancel(self):
        item=self.draft()
        self.approve(item)
        y.control("a",self.ref,"pause")
        y.control("a",self.ref,"resume")
        await y.tick(self.ok)
        self.assertFalse(self.writes)
        self.approve(item)
        y.control("a",self.ref,"cancel",item)
        await y.tick(self.ok)
        self.assertFalse(self.writes)

    async def test_ambiguous_no_retry(self):
        self.timeout=True
        self.approve(self.draft())
        await y.tick(self.ok)
        await y.tick(self.ok)
        self.assertEqual(len(self.writes),1)
        self.assertEqual(y.dashboard("a")["items"][0]["status"],"unconfirmed")

    async def test_changed_channel(self):
        self.approve(self.draft())
        self.channel="UC"+"q"*22
        await y.tick(self.ok)
        self.assertFalse(self.writes)

    async def test_invalid_grant(self):
        self.approve(self.draft())
        self.revoked=True
        await y.tick(self.ok)
        self.assertFalse(y.dashboard("a")["connected"])
        self.assertFalse(self.writes)

    async def test_disconnect(self):
        self.approve(self.draft())
        self.assertTrue(await y.disconnect("a",self.ref))
        self.assertEqual(self.calls[-1].url.path,"/revoke")
        self.assertFalse(y.dashboard("a")["connected"])
        await y.tick(self.ok)
        self.assertFalse(self.writes)

    async def test_approval_gate(self):
        item=self.draft()
        os.environ["YOUTUBE_STUDIO_SEND"]="false"
        with self.assertRaises(ValueError):
            self.approve(item)
        os.environ["YOUTUBE_STUDIO_MODE"]="off"
        self.assertFalse(y.allowed("a"))

    async def test_expiry(self):
        self.approve(self.draft())
        self.clock.return_value+=901
        await y.tick(self.ok)
        self.assertEqual(y.dashboard("a")["items"][0]["status"],"expired")
        self.assertFalse(self.writes)

    async def test_comment_review(self):
        y.control("a",self.ref,"watch")
        await y.tick(self.ok)
        self.assertEqual(y.dashboard("a")["inbox"][0]["title"],"The video")
        y.draft("a",self.ref,dict(parent="parent",reply="Approved response"))
        self.approve(y.dashboard("a")["items"][0]["id"])
        await y.tick(self.ok)
        self.assertEqual(len(self.writes),1)
        self.assertIn(b"Approved response",self.writes[0].content)

    async def test_edited_comment(self):
        await y.monitor("a",self.ref)
        y.draft("a",self.ref,dict(parent="parent",reply="Approved response"))
        self.approve(y.dashboard("a")["items"][0]["id"])
        self.comment="edited"
        await y.tick(self.ok)
        self.assertFalse(self.writes)

    async def test_dashboard(self):
        self.draft()
        await y.monitor("a",self.ref)
        env=jinja2.Environment(loader=jinja2.ChoiceLoader([jinja2.DictLoader({"base.html":"{% block content %}{% endblock %}"}),
            jinja2.FileSystemLoader("app/templates")]),autoescape=True,undefined=jinja2.StrictUndefined)
        html=env.get_template("youtube_studio.html").render(studio=y.dashboard("a"),token="private",notice=y.NOTICE,message="")
        self.assertIn("&lt;hello&gt;",html)
        self.assertIn("Approve video",html)
        self.assertNotIn(TOKEN,html)

    async def test_inactive_workspace(self):
        self.approve(self.draft())
        await y.tick(lambda t:False)
        self.assertTrue(y.dashboard("a")["paused"])
        self.assertFalse(self.writes)

    async def test_pilot_scope(self):
        os.environ["YOUTUBE_STUDIO_MODE"]="pilot"
        with patch.object(y.pilot_access,"enabled",return_value=True):
            self.assertTrue(y.allowed(y.pilot_access.ID))
            self.assertFalse(y.allowed("a"))

    async def test_private_scope_is_insufficient(self):
        self.scope=y.youtube_identity.SCOPE
        self.approve(self.draft())
        await y.tick(self.ok)
        self.assertFalse(self.writes)
        self.assertEqual(y.dashboard("a")["items"][0]["status"],"blocked")

    async def test_no_early_or_duplicate_claim(self):
        item=self.draft()
        self.approve(item)
        self.assertIsNotNone(y.claim("a",item))
        self.assertIsNone(y.claim("a",item))
        self.clock.return_value+=910
        await y.tick(self.ok)
        self.assertEqual(y.dashboard("a")["items"][0]["status"],"unconfirmed")

    async def test_media_rejection(self):
        with self.assertRaises(ValueError):
            y.draft("a",self.ref,FORM,b"wrong")
        with self.assertRaises(ValueError):
            self.draft(visibility="invalid")
        with self.assertRaises(ValueError):
            self.draft(when="2000-01-01T00:00")
