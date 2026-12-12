"""Offline review sheets must preserve images, anonymity and every state across pages."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_review_sheets as sheets


class ReviewSheets(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / "images"
        self.out = self.src.parent / "review"
        self.src.mkdir()

    def board(self, name, color="navy"):
        path = self.src / f"角色-{name}.png"
        image = Image.new("RGB", (320, 180), color)
        image.paste("green", (214, 0, 320, 90))
        image.paste("orange", (214, 90, 320, 180))
        image.save(path)
        return path

    def test_blind_wall_only_discloses_key_in_report(self):
        person = self.board("张雅")
        self.board("陈平", "lavender")
        stdout = StringIO()
        argv = ["sheets", "cast-faces", str(self.src), str(self.out), "--only", person.stem,
                "--cols", "1", "--rows", "1", "--leads", "张雅", "--blind"]
        with patch.object(sys, "argv", argv), redirect_stdout(stdout):
            self.assertEqual(0, sheets.main())
        self.assertNotIn("张雅", stdout.getvalue())
        report = json.loads((self.out / "blind_faces_report.json").read_text("utf-8"))
        self.assertEqual([], report["leads_pinned"])
        self.assertEqual({"#001": {"file": person.name, "sha256": hashlib.sha256(person.read_bytes()).hexdigest()}},
                         report["key"])
        with Image.open(report["sheet_paths"][0]) as wall:
            self.assertGreater(wall.getpixel((120, 135))[1], 100)
            self.assertGreater(wall.getpixel((360, 135))[0], 200)
        labeled = sheets.build_cast_faces(self.src, self.out)
        self.assertEqual(2, labeled["single_characters_found"])
        self.assertNotEqual(report["sheet_paths"][0], labeled["sheet_paths"][0])

    def test_native_pixels_and_cache(self):
        person = self.board("张雅")
        self.board("陈平")
        report = sheets.build_details(self.src, self.out, [person.name])
        self.assertEqual("PASS", report["status"])
        self.assertEqual(1, report["sheets_created"])
        path = Path(report["sheet_paths"][0])
        meta = report["pages"][path.name]
        self.assertEqual(hashlib.sha256(person.read_bytes()).hexdigest(), meta["source_sha256"])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), meta["sha256"])
        area = 0
        self.assertEqual(5, len(meta["panels"]))
        with Image.open(person) as src, Image.open(path) as sheet:
            for panel in meta["panels"]:
                x, y = panel["origin"]
                crop = src.crop(panel["box"])
                area += crop.width * crop.height
                self.assertEqual(crop.tobytes(), sheet.crop((x, y, x + crop.width, y + crop.height)).tobytes())
            self.assertEqual(src.width * src.height, area)
        self.assertEqual(1, sheets.build_details(self.src, self.out, [person.stem])["sheets_reused"])
        self.board("张雅", "pink")
        self.assertEqual(1, sheets.build_details(self.src, self.out, [person.stem])["sheets_created"])

    def test_details_refuses_unknown_or_unsuitable_boards(self):
        person = self.board("张雅")
        with self.assertRaises(ValueError):
            sheets.build_details(self.src, self.src)
        with self.assertRaisesRegex(ValueError, "Missing"):
            sheets.build_details(self.src, self.out, ["missing.png"])
        Image.new("RGB", (200, 200), "navy").save(person)
        self.assertEqual("FAIL", sheets.build_details(self.src, self.out)["status"])

    def test_pinned_master_never_drops_state_and_keeps_episode_order(self):
        jobs = []
        for i in range(27):
            path = self.board(f"张雅日常{i}")
            jobs.append(dict(reference=f"张雅日常{i}CH", filename=path.name, story_character_id="p",
                             depends_on=["张雅日常0CH"] if i else [], episodes=[28 - i] if i else []))
        batch = self.src.parent / "batch.json"
        batch.write_text(json.dumps(jobs), encoding="utf-8")
        for cols in (1, 2, 5):
            with self.subTest(columns=cols):
                result = sheets.build_identity_rows(self.src, self.out, batch, max_cols=cols, rows_per_page=3)
                rows = result["rendered_rows"]
                self.assertEqual("PASS", result["status"])
                master = jobs[0]["filename"]
                if cols > 1:
                    self.assertTrue(all(row[0] == master for row in rows))
                self.assertEqual([j["filename"] for j in jobs[1:][::-1]],
                                 [name for row in rows for name in row if name != master])


if __name__ == "__main__":
    unittest.main()
