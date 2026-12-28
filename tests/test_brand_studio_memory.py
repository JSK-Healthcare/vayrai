import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image
from app import brand_studio, editorial


class BrandStudioMemoryTests(unittest.TestCase):
    def test_memory_guard_v2(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "memory.max").write_text("536870912")
            (path / "memory.current").write_text("300000000")
            brand_studio.check_memory_headroom(path)
            (path / "memory.current").write_text("460000000")
            with self.assertRaises(MemoryError):
                brand_studio.check_memory_headroom(path)
            (path / "memory.max").write_text("max")
            brand_studio.check_memory_headroom(path)

    def test_memory_guard_v1(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "memory"
            path.mkdir()
            (path / "memory.limit_in_bytes").write_text("536870912")
            (path / "memory.usage_in_bytes").write_text("500000000")
            with self.assertRaises(MemoryError):
                brand_studio.check_memory_headroom(root)

    def test_full_brand_pack_preserves_formats(self):
        with tempfile.TemporaryDirectory() as temp:
            data, manifest = brand_studio.pack(
                editorial.story("2026-12-27"), Path(temp), None, None, 8_000_000
            )
        self.assertEqual(manifest["duration_seconds"], 20)
        self.assertEqual(manifest["formats"], brand_studio.SIZES)
        self.assertFalse(manifest["external_publication"])
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name, size in brand_studio.SIZES.items():
                with Image.open(io.BytesIO(archive.read(name + ".png"))) as img:
                    self.assertEqual(img.size, size)
            movie = archive.read("vertical-motion.mp4")
            self.assertTrue(b"ftyp" in movie[:64] and b"avc1" in movie)
            self.assertIn(b"mp4a", movie)
            self.assertTrue(archive.read("motion-captions.vtt").startswith(b"WEBVTT"))


if __name__ == "__main__":
    unittest.main()
