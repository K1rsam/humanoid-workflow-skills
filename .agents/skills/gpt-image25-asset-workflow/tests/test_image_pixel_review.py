import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from build_review_sheets import build_sheets
from image_pixel_review import clean_png, compose_q_pair, inspect_png
from validate_records import RecordError, applicable_checks, asset_background_mode, validate_manifest


class PixelTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "道具-航程面板.png"
        self.output = self.root / "copy.png"

    def make_panel(self, exterior=(0, 0, 0, 0)):
        image = Image.new("RGBA", (160, 90), exterior)
        draw = ImageDraw.Draw(image)
        draw.rectangle((25, 18, 135, 72), fill=(33, 90, 180, 255))
        draw.rectangle((30, 30, 110, 57), fill=(31, 17, 64, 32))
        image.save(self.source)

    def test_decode_rejects_non_png_and_failed_crc(self):
        Image.new("RGB", (6, 6), "gray").save(self.source, "JPEG")
        with self.assertRaisesRegex(ValueError, "PNG"):
            inspect_png(self.source)
        self.make_panel()
        raw = bytearray(self.source.read_bytes())
        raw[raw.index(b"IDAT") + 6] ^= 1
        self.source.write_bytes(raw)
        with self.assertRaises((SyntaxError, OSError, ValueError)):
            inspect_png(self.source)

    def test_opaque_redundant_channel_can_be_removed_only_to_a_new_path(self):
        Image.new("RGBA", (160, 90), (11, 32, 50, 255)).save(self.source)
        before = self.source.read_bytes()
        self.assertIn("REDUNDANT_ALPHA", inspect_png(self.source)["warnings"])
        self.assertIn("TRANSPARENCY_REQUIRED", inspect_png(self.source, allow_rgba_panels=True)["errors"])
        clean_png(self.source, self.output)
        with Image.open(self.output) as result:
            self.assertEqual("RGB", result.mode)
            self.assertEqual((11, 32, 50), result.getpixel((0, 0)))
        with self.assertRaises(FileExistsError):
            clean_png(self.source, self.source)
        self.assertEqual(before, self.source.read_bytes())

    def test_uniform_barely_transparent_channel_is_not_a_clear_panel(self):
        self.make_panel((60, 50, 40, 254))
        self.assertIn("NO_CLEAR_BACKGROUND", inspect_png(self.source, allow_rgba_panels=True)["errors"])

    def test_exterior_cleanup_does_not_erase_interior_glass(self):
        self.make_panel((12, 16, 19, 23))
        before = self.source.read_bytes()
        report = inspect_png(self.source, allow_rgba_panels=True)
        self.assertIn("DIRTY_ALPHA_HAZE", report["errors"])
        self.assertEqual(100, report["borderFaintAlphaPct"])
        with self.assertRaises(ValueError):
            clean_png(self.source, self.output, clean_exterior_haze=True)
        self.assertFalse(self.output.exists())
        result = clean_png(self.source, self.output, allow_rgba_panels=True, clean_exterior_haze=True)
        self.assertGreater(result["exteriorHazeCleared"], 0)
        self.assertEqual("PASS", result["status"])
        self.assertEqual(before, self.source.read_bytes())
        with Image.open(self.output) as image:
            self.assertEqual((0, 0, 0, 0), image.getpixel((1, 0)))
            self.assertEqual((31, 17, 64, 32), image.getpixel((55, 48)))

    def test_hidden_rgb_cleaned_and_solid_never_silently_flattens(self):
        self.make_panel((110, 10, 20, 0))
        self.assertIn("UNEXPECTED_TRANSPARENCY", inspect_png(self.source)["errors"])
        self.assertIn("HIDDEN_RGB_AT_ZERO_ALPHA", inspect_png(self.source, allow_rgba_panels=True)["errors"])
        with self.assertRaises(ValueError):
            clean_png(self.source, self.output)
        result = clean_png(self.source, self.output, allow_rgba_panels=True)
        self.assertEqual(160 * 90 - 111 * 55, result["hiddenRgbCleared"])
        self.assertEqual(0, result["hiddenRgbAtZeroAlpha"])

    def test_sheets_cache_rechecks_changed_policy_for_same_bytes(self):
        self.make_panel()
        path = self.root / "manifest.json"
        dest = self.root / "sheets"
        row = dict(status="approved", export_name=self.source.name, asset_kind="prop",
                   final_image=dict(path=self.source.name, sha256=hashlib.sha256(self.source.read_bytes()).hexdigest()))
        path.write_text(json.dumps(dict(assets=[row])), encoding="utf-8")
        blocked = build_sheets(path, dest, 1, 1)
        self.assertEqual("FAIL", blocked["status"])
        self.assertIn("UNEXPECTED_TRANSPARENCY", blocked["pixel_issues"][self.source.name]["errors"])
        row.update(background_mode="rgba", transparency_purpose="用户指定用于后期叠加")
        path.write_text(json.dumps(dict(assets=[row])), encoding="utf-8")
        approved = build_sheets(path, dest, 1, 1)
        self.assertEqual("PASS", approved["status"])
        self.assertEqual(1, approved["sheets_created"])
        self.assertEqual(1, build_sheets(path, dest, 1, 1)["sheets_reused"])

    def test_manifest_defaults_to_solid_and_requires_transparency_purpose(self):
        self.assertEqual("solid", asset_background_mode({}))
        with self.assertRaises(RecordError):
            asset_background_mode(dict(background_mode="rgba"))
        manifest = json.loads((SKILL / "examples/example_asset_manifest.json").read_text(encoding="utf-8"))
        manifest["assets"][0]["background_mode"] = "rgba"
        with self.assertRaisesRegex(RecordError, "transparency_purpose"):
            validate_manifest(manifest, self.root)

    def test_release_rechecks_actual_panel_even_when_prior_review_passed(self):
        self.make_panel()
        manifest = json.loads((SKILL / "examples/example_asset_manifest.json").read_text(encoding="utf-8"))
        manifest["style"].update(confirmed=True, confirmation_basis="test")
        evidence = dict(image_id="panel", path=self.source.name,
                        sha256=hashlib.sha256(self.source.read_bytes()).hexdigest())
        asset = manifest["assets"][0]
        asset.update(asset_kind="prop", stage="prop", canonical_name="航程面板", export_name=self.source.name,
                     bindings=[], reference_ids=[], status="approved", approval_basis="test", final_image=evidence,
                     quality_record="panel.json")
        quality = json.loads((SKILL / "examples/example_character_review.json").read_text(encoding="utf-8"))
        quality.update(asset_kind="prop", stage="prop", has_people=False, bindings=[], inspection_level="image",
                       text_status="pass", passed=True, images=[evidence])
        for name, check in quality["checks"].items():
            applies = name in applicable_checks(quality)
            check.update(status="pass" if applies else "na", image_ids=["panel"] if applies else [])
        (self.root / "panel.json").write_text(json.dumps(quality), encoding="utf-8")
        with self.assertRaisesRegex(RecordError, "UNEXPECTED_TRANSPARENCY"):
            validate_manifest(manifest, self.root)
        asset.update(background_mode="rgba", transparency_purpose="指定用于后期透明叠加")
        self.assertEqual(1, validate_manifest(manifest, self.root)["released_assets_checked"])

    def test_pair_q_keeps_parent_pixels_and_requires_explicit_non_child(self):
        board = Image.new("RGB", (160, 90), (10, 20, 30))
        board.putpixel((159, 89), (90, 80, 70))
        board.save(self.source)
        strip = self.root / "strip.png"
        Image.new("RGB", (90, 270), (71, 36, 14)).save(strip)
        with self.assertRaises(ValueError):
            compose_q_pair(self.source, strip, self.output)
        result = compose_q_pair(self.source, strip, self.output, non_child=True)
        self.assertTrue(result["normalPixelsExact"])
        self.assertTrue(result["qResampled"])
        with Image.open(self.output) as image:
            self.assertEqual(image.width * 10, image.height * 21)
            self.assertEqual(board.tobytes(), image.crop((0, 0, 160, 90)).tobytes())


if __name__ == "__main__":
    unittest.main()
