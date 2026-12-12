import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pilot_preview import build_preview


class PilotPreviewTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.samples = {}
        for sid, key, color in [("A", "主角CH", "navy"), ("C", "配角CH", "olive"), ("B", "主角CH", "tan")]:
            path = self.root / f"{sid}.png"
            im = Image.new("RGB", (160, 90), color)
            im.paste("blue", (107, 0, 160, 45))
            im.paste("green", (107, 45, 160, 90))
            im.save(path)
            self.samples[sid] = dict(key=key, output=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def test_pair_on_one_page_and_local_details(self):
        pages = build_preview(self.samples, self.root)
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages, build_preview(self.samples, self.root))
        for path in pages:
            self.assertEqual(Path(path).parent, self.root / "pilot" / "preview")
        with Image.open(pages[0]) as page:
            self.assertEqual(page.getpixel((1180, 300)), (0, 0, 255))
            self.assertEqual(page.getpixel((1700, 300)), (0, 128, 0))
            self.assertEqual(page.getpixel((2040, 300)), (0, 0, 128))
            self.assertEqual(page.getpixel((2040, 876)), (210, 180, 140))
        for record in self.samples.values():
            self.assertEqual(hashlib.sha256(Path(record["output"]).read_bytes()).hexdigest(), record["sha256"])

    def test_tampered_sample_stops_before_writing_any_pages(self):
        self.samples["C"]["sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "已变化"):
            build_preview(self.samples, self.root)
        self.assertFalse((self.root / "pilot").exists())
