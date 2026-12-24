import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import media_model_pilot as pilot


class MediaModelPilotTests(unittest.TestCase):
    def test_plan_has_zero_budget_and_no_executable_hosted_route(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(pilot.main(["plan"]), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["provider_budget_usd"], 0)
        self.assertEqual(plan["local_baseline"]["execution"], "local")
        self.assertEqual(set(plan["hosted_models"]), {
            "nano-banana-pro", "kling-4", "seedance-2.5-flash",
        })
        for model in plan["hosted_models"].values():
            self.assertEqual(model["status"], "unavailable_with_zero_provider_budget")

    def test_former_live_commands_are_rejected_even_with_credentials(self):
        with patch.dict("os.environ", {"FAL_KEY": "test", "VAYRAI_MEDIA_PILOT_ENABLED": "true"}):
            for command in ("submit", "status"):
                with self.subTest(command=command), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as exc:
                        pilot.main([command, "kling-4"])
                    self.assertEqual(exc.exception.code, 2)

    def test_render_uses_local_factory_and_preserves_existing_pack(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "pack.zip"
            manifest = {"duration_seconds": 6, "assets": {"vertical-motion.mp4": {}}}
            with patch("app.creative_factory.render", return_value=(b"archive", manifest)) as render:
                report = pilot.render_baseline(destination)
                with self.assertRaises(FileExistsError):
                    pilot.render_baseline(destination)
            self.assertEqual(destination.read_bytes(), b"archive")
            self.assertEqual(report["provider_budget_usd"], 0)
            self.assertEqual(report["video_seconds"], 6)
            render.assert_called_once()

    def test_failed_render_removes_partial_pack(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "pack.zip"
            with patch("app.creative_factory.render", side_effect=RuntimeError("failed")):
                with self.assertRaises(RuntimeError):
                    pilot.render_baseline(destination)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
