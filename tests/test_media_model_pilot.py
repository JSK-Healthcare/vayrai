import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

import httpx

from scripts import media_model_pilot as pilot


class MediaModelPilotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.ledger = Path(directory.name) / "pilot.sqlite"
        self.model = "seedance-2.5-flash"
        self.endpoint, self.payload = pilot.MODELS[self.model]

    def quote(self, amount="0.538", state="complete"):
        return {
            "currency": "USD",
            "status": state,
            "cost_total": amount,
            "items": [{"endpoint_id": self.endpoint, "status": state}],
        }

    def test_offline_plan_lists_all_three_models(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(pilot.main(["plan"]), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["mode"], "offline_plan")
        self.assertEqual(len(plan["models"]), 3)

    def test_live_estimate_rounds_up(self):
        self.assertEqual(pilot.estimated_cents(self.quote(), self.endpoint), 54)

    def test_rejects_unusable_estimates(self):
        for amount, state in [("NaN", "complete"), ("2.01", "complete"), ("0.1", "partial")]:
            with self.subTest(amount=amount, state=state), self.assertRaises(pilot.PilotError):
                pilot.estimated_cents(self.quote(amount, state), self.endpoint)
        with self.assertRaises(pilot.PilotError):
            pilot.estimated_cents(self.quote(), "another/model")

    def test_estimate_uses_exact_payload_and_duplicate_does_not_submit(self):
        submissions = []

        def provider(request):
            payload = json.loads(request.content)
            if str(request.url) == pilot.ESTIMATE_URL:
                self.assertEqual(payload, {
                    "items": [{"endpoint_id": self.endpoint, "input": self.payload}],
                })
                return httpx.Response(200, json=self.quote())
            self.assertEqual(str(request.url), f"{pilot.QUEUE_URL}/{self.endpoint}")
            submissions.append(payload)
            return httpx.Response(200, json={"request_id": "example-id"})

        with httpx.Client(transport=httpx.MockTransport(provider)) as client:
            receipt = pilot.submit(client, self.ledger, self.model)
            with self.assertRaisesRegex(pilot.PilotError, "already"):
                pilot.submit(client, self.ledger, self.model)
        self.assertEqual(receipt["request_id"], "example-id")
        self.assertEqual(submissions, [self.payload])

    def test_budget_is_cumulative(self):
        pilot.reserve(self.ledger, "kling-4", 175)
        with self.assertRaisesRegex(pilot.PilotError, "remaining"):
            pilot.reserve(self.ledger, self.model, 26)
        pilot.reserve(self.ledger, self.model, 25)

    def test_uncertain_submission_retains_reservation(self):
        def provider(request):
            if str(request.url) == pilot.ESTIMATE_URL:
                return httpx.Response(200, json=self.quote())
            raise httpx.ReadTimeout("timeout", request=request)

        with httpx.Client(transport=httpx.MockTransport(provider)) as client:
            with self.assertRaisesRegex(pilot.PilotError, "could not be confirmed"):
                pilot.submit(client, self.ledger, self.model)
        with self.assertRaisesRegex(pilot.PilotError, "already"):
            pilot.reserve(self.ledger, self.model, 54)

    def test_completed_job_uses_fixed_app_urls_and_returns_review_link(self):
        requests = []

        def provider(request):
            requests.append(str(request.url))
            if request.url.path.endswith("/status"):
                return httpx.Response(200, json={
                    "status": "COMPLETED", "request_id": "example-id",
                    "response_url": "https://example.invalid/ignored",
                })
            return httpx.Response(200, json={"video": {"url": "https://v3.fal.media/sample.mp4"}})

        with httpx.Client(transport=httpx.MockTransport(provider)) as client:
            result = pilot.status(client, self.model, "example-id")
        base = "https://queue.fal.run/bytedance/seedance-2.5/requests/example-id"
        self.assertEqual(requests, [base + "/status", base])
        self.assertEqual(result["review_url"], "https://v3.fal.media/sample.mp4")


if __name__ == "__main__":
    unittest.main()
