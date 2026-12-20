"""Diagnostic tests: mock provider responses; never post to TikTok."""
import unittest
from unittest.mock import AsyncMock
import httpx
from test_tiktok_draft_upload import load_module

class DiagnosticTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tk=load_module()
        self.tk.base.headers=lambda token: {"Authorization":"Bearer "+token}
        self.client=AsyncMock()

    async def test_provider_denial_is_safely_classified(self):
        self.client.post.return_value=httpx.Response(401,json={
            "error":{"code":"scope_not_authorized","message":"private-secret-token"}})
        with self.assertLogs("vayrai.tiktok",level="WARNING") as captured:
            with self.assertRaises(self.tk.FlowError) as err:
                await self.tk.api(self.client,"secret-grant","inbox/video/init",{})
        msg=" ".join(captured.output)
        self.assertIn("scope_not_authorized",msg)
        self.assertIn("401",msg)
        self.assertNotIn("secret",msg)
        self.assertEqual(err.exception.stage,"inbox/video/init")

    async def test_unknown_provider_code_does_not_leak(self):
        self.client.post.return_value=httpx.Response(400,json={
            "error":{"code":"secret-provider-data"}})
        with self.assertLogs("vayrai.tiktok",level="WARNING") as captured:
            with self.assertRaises(self.tk.FlowError):
                await self.tk.api(self.client,"secret-grant","video/init",{})
        self.assertIn("code=unknown"," ".join(captured.output))
        self.assertNotIn("secret"," ".join(captured.output))

    async def test_signed_url_never_logged(self):
        self.client.put.side_effect=httpx.ConnectError("https://secret-upload-token")
        with self.assertLogs("vayrai.tiktok",level="WARNING") as captured:
            with self.assertRaises(self.tk.FlowError) as err:
                await self.tk.transfer(self.client,{"upload_url":"https://open-upload.tiktokapis.com/video/?upload_token=secret"},b"video")
            self.tk.report_failure(err.exception)
        self.assertIn("upload_put"," ".join(captured.output))
        self.assertNotIn("secret"," ".join(captured.output))

    async def test_success_response_unchanged(self):
        self.client.post.return_value=httpx.Response(200,json={"error":{"code":"ok"},"data":{"status":"SEND_TO_USER_INBOX"}})
        self.assertEqual(await self.tk.api(self.client,"secret-grant","status/fetch",{}),{"status":"SEND_TO_USER_INBOX"})
