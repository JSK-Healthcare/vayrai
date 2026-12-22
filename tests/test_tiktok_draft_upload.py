"""Isolated TikTok sandbox draft tests; never contacts TikTok."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

def load_module():
    package=types.ModuleType("_tiktok_draft_test")
    package.__path__=[]
    sys.modules[package.__name__]=package
    for name in ("tenant_social","network_identity","pilot_access"):
        mod=types.ModuleType(package.__name__+"."+name)
        if name=="pilot_access": mod.ID="test-pilot"
        sys.modules[mod.__name__]=mod
    spec=importlib.util.spec_from_file_location(package.__name__+".tiktok_post",
        Path(__file__).resolve().parents[1]/"app"/"tiktok_post.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def box(name,payload):
    return (len(payload)+8).to_bytes(4,"big")+name+payload

def mp4(seconds):
    header=bytes(12)+(1000).to_bytes(4,"big")+(seconds*1000).to_bytes(4,"big")
    return box(b"ftyp",b"isom0000")+box(b"moov",box(b"mvhd",header))

class Client:
    def __init__(self,*args,**kwargs): self.put=AsyncMock(return_value=types.SimpleNamespace(status_code=201))
    async def __aenter__(self): return self
    async def __aexit__(self,*args): return False

class DraftTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tk=load_module()
        self.tk.net.setting=Mock(return_value="client")
        self.tk.net.callback=Mock(return_value="https://www.vayrai.com/callback")
        self.tk.net.PROVIDERS={"TikTok":("https://tiktok.example/auth","https://tiktok.example/token")}
        self.tk.session=Mock()
        self.tk.binding=Mock(return_value={"id":"test-id"})
        self.tk.gate=Mock(return_value="SANDBOX_")
        self.tk.checked_session=Mock(return_value=("SANDBOX_",{"token":"test-token","mode":"draft","binding":{"id":"test-id"}}))
        self.tk.api=AsyncMock()
        self.client=Client()
        self.client.post=AsyncMock()
        self.patch=patch.object(self.tk.httpx,"AsyncClient",return_value=self.client)
        self.patch.start()
        self.addCleanup(self.patch.stop)
    def test_draft_requests_only_upload_scope(self):
        url,_=self.tk.start("draft")
        self.assertIn("scope=video.upload",url)
        self.assertNotIn("video.publish",url)
        self.assertEqual(self.tk.session.call_args.args[3]["mode"],"draft")
    def test_direct_scope_unchanged(self):
        url,_=self.tk.start()
        self.assertIn("scope=video.publish",url)
        self.assertNotIn("video.upload",url)
    def test_production_draft_blocked(self):
        self.tk.gate.return_value=""
        with self.assertRaises(ValueError): self.tk.start("draft")
    async def test_draft_connect_uses_no_creator_query(self):
        self.tk.base.result=Mock(return_value={"scope":"video.upload","open_id":"test-id","access_token":"test-token"})
        self.tk.creator=AsyncMock()
        info,_=await self.tk.connect("browser","post_state","code")
        self.assertTrue(info["draft"])
        self.tk.creator.assert_not_called()
        self.assertEqual(self.tk.session.call_args.args[3]["mode"],"draft")
    async def test_wrong_scope_rejected(self):
        self.tk.base.result=Mock(return_value={"scope":"video.publish","open_id":"test-id","access_token":"test-token"})
        with self.assertRaises(ValueError): await self.tk.connect("browser","post_state","code")
    async def test_upload_never_calls_direct_post(self):
        self.tk.api.return_value={"upload_url":"https://open-upload.tiktokapis.com/upload","publish_id":"draft-id"}
        video=mp4(8)
        f={"nonce":"review","consent":"yes"}
        await self.tk.upload_draft("browser",f,video)
        args=self.tk.api.call_args.args
        self.assertEqual(args[2],"inbox/video/init")
        self.assertNotIn("post_info",args[3])
        self.assertEqual(args[3]["source_info"]["video_size"],len(video))
        self.client.put.assert_awaited_once()
        self.assertEqual(self.tk.session.call_args.args[3]["mode"],"draft")
    async def test_consent_and_duration_required(self):
        for f,video in [({"nonce":"review"},mp4(8)),({"consent":"yes","nonce":"review"},mp4(61))]:
            with self.assertRaises(ValueError): await self.tk.upload_draft("browser",f,video)
        self.tk.api.assert_not_called()
    async def test_prevent_cross_mode_transfer(self):
        self.tk.checked_session.return_value=("SANDBOX_",{"token":"test-token","mode":"publish","binding":{"id":"test-id"}})
        with self.assertRaises(ValueError): await self.tk.upload_draft("browser",{"nonce":"review","consent":"yes"},mp4(8))
        self.tk.checked_session.return_value=("SANDBOX_",{"token":"test-token","mode":"draft","binding":{"id":"test-id"}})
        with self.assertRaises(ValueError): await self.tk.publish("browser",{"nonce":"review","consent":"yes"},mp4(8))
        self.tk.api.assert_not_called()
    async def test_draft_completion_is_not_posting(self):
        self.tk.api.return_value={"status":"SEND_TO_USER_INBOX"}
        self.tk.checked_session.return_value=("SANDBOX_",{"token":"test-token","mode":"draft","publish_id":"draft-id","binding":{"id":"test-id"}})
        self.assertEqual(await self.tk.status("browser","status"),("SEND_TO_USER_INBOX",None))
        self.tk.api.return_value={"status":"PUBLISH_COMPLETE"}
        self.assertEqual(await self.tk.status("browser","status"),("DRAFT_PUBLISHED_BY_USER",None))
    async def test_direct_post_remains_private(self):
        self.tk.creator=AsyncMock(return_value={"privacy_level_options":["SELF_ONLY"],
                             "max_video_post_duration_sec":60})
        self.tk.checked_session.return_value=("SANDBOX_",{"token":"test-token","mode":"publish","binding":{"id":"test-id"}})
        self.tk.api.return_value={"upload_url":"https://open-upload.tiktokapis.com/upload","publish_id":"direct-id"}
        await self.tk.publish("browser",{"nonce":"review","consent":"yes","privacy":"SELF_ONLY"},mp4(8))
        args=self.tk.api.call_args.args
        self.assertEqual(args[2],"video/init")
        self.assertEqual(args[3]["post_info"]["privacy_level"],"SELF_ONLY")
        self.assertEqual(self.tk.session.call_args.args[3]["mode"],"publish")
        self.tk.checked_session.return_value=("SANDBOX_",{"token":"test-token","mode":"publish","publish_id":"direct-id","binding":{"id":"test-id"}})
        self.tk.api.return_value={"status":"PUBLISH_COMPLETE"}
        self.assertEqual(await self.tk.status("browser","status"),("PUBLISH_COMPLETE",None))
    async def test_international_upload_host_and_tls_port_accepted(self):
        for url in ("https://open-upload-i18n.tiktokapis.com/upload?upload_token=test",
                    "https://open-upload-sg.tiktokapis.com/video/?upload_token=test",
                    "https://open-upload.tiktokapis.com:443/video/?upload_token=test",
                    "https://upload.us-east.tiktokapis.com/video/?upload_token=test"):
            with self.subTest(url=url):
                self.client.put.reset_mock()
                await self.tk.transfer(self.client, {"upload_url":url}, mp4(6))
                self.client.put.assert_awaited_once()
                kwargs = self.client.put.call_args.kwargs
                self.assertFalse(kwargs["follow_redirects"])
                self.assertNotIn("Authorization", kwargs["headers"])
    async def test_upload_destination_rejects_unsafe_variants(self):
        for url in ("http://open-upload.tiktokapis.com/upload",
                    "https://open-upload.tiktokapis.com:444/upload",
                    "https://user@open-upload.tiktokapis.com/upload",
                    "https://open-upload.tiktokapis.com.attacker.example/upload",
                    "https://open-upload-sg.tiktokapis.com.attacker.example/upload",
                    "https://open-upload-sg.tiktokapis.com:444/upload",
                    "https://evil-tiktokapis.com/upload",
                    "https://upload.us-east.tiktokapis.com.attacker.example/upload",
                    "https://other.tiktokapis.com/upload",
                    "https://upload.too.many.tiktokapis.com/upload",
                    "https://open-upload-i18n.tiktokapis.com/upload#fragment",
                    "https://127.0.0.1/upload"):
            with self.subTest(url=url):
                with self.assertRaises(self.tk.FlowError):
                    await self.tk.transfer(self.client, {"upload_url":url}, mp4(6))
        self.client.put.assert_not_called()
    async def test_rejected_destination_logs_only_fixed_classification(self):
        with self.assertLogs("vayrai.tiktok", level="WARNING") as captured:
            with self.assertRaises(self.tk.FlowError):
                await self.tk.transfer(self.client, {"upload_url":"http://unknown.tiktokapis.com:444/upload?upload_token=private-secret"}, mp4(6))
        output = " ".join(captured.output)
        self.assertIn("host_class=other_tiktok_api", output)
        self.assertIn("https=False", output)
        self.assertIn("port_ok=False", output)
        self.assertNotIn("private-secret", output)
        self.assertNotIn("unknown.tiktokapis.com", output)
        self.assertIn("diagnostic_host=withheld", output)
        self.client.put.assert_not_called()
    async def test_safe_dns_diagnostic_without_widening_allowlist(self):
        for url, expected in (
            ("https://other-ingress.tiktokapis.com/private-path?upload_token=secret-token", "other-ingress.tiktokapis.com"),
            ("https://other-ingress.tiktokapis.com.attacker.example/private-path?upload_token=secret-token", "withheld"),
            ("https://secret-user@other-ingress.tiktokapis.com/private-path?upload_token=secret-token", "withheld"),
            ("https://bad_label.tiktokapis.com/private-path?upload_token=secret-token", "withheld"),
            ("https://other-ingress.tiktokapis.com/private-path#secret-fragment", "withheld"),
        ):
            with self.subTest(url=url), self.assertLogs("vayrai.tiktok", level="WARNING") as captured:
                with self.assertRaises(self.tk.FlowError):
                    await self.tk.transfer(self.client, {"upload_url":url}, mp4(6))
                output = " ".join(captured.output)
                self.assertIn("diagnostic_host=" + expected, output)
                for secret in ("private-path", "secret-token", "secret-user", "secret-fragment", "attacker.example", "bad_label"):
                    self.assertNotIn(secret, output)
        self.client.put.assert_not_called()
    async def test_bad_upload_host_rejected(self):
        self.tk.api.return_value={"upload_url":"https://untrusted.example/upload","publish_id":"draft-id"}
        with self.assertRaises(ValueError): await self.tk.upload_draft("browser",{"consent":"yes","nonce":"review"},mp4(8))
        self.client.put.assert_not_called()

if __name__=="__main__":
    unittest.main()
