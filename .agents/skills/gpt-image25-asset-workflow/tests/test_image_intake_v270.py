import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_review_sheets import build_cast_faces, build_sheets
from check_base_image_prompts import check_batch
from validate_records import RecordError, verify_file


class ContractTests(unittest.TestCase):
    def test_project_fidelity_does_not_weaken_technical_checks(self):
        row = {"reference": "马春梅默认状态CH", "prompt": "马尾、粗布衣，职业晒黑。五视图，头部与下巴不入画，自锁骨裁切。"}
        self.assertEqual("PASS", check_batch([row])["status"])
        self.assertEqual("FAIL", check_batch([row], aesthetic_profile="period_idol")["status"])
        self.assertEqual("PASS", check_batch([row], aesthetic_profile="project")["status"])
        row["prompt"] = "马尾，粗布衣，五视图，全身。"
        self.assertIn("FIVE_VIEW_HEADLESS_CROP_MISSING", [i["code"] for i in check_batch([row], aesthetic_profile="project")["issues"]])
        row.update(reference="旧收据PR", prompt="禁止国徽但保留警徽，少量大字。")
        self.assertIn("PROHIBITED_RED_OR_EMBLEM_STAMP", [i["code"] for i in check_batch([row], aesthetic_profile="project")["issues"]])
        row["prompt"] = "收据，禁止国旗、国徽、警徽，仅保留少量大字。"
        self.assertEqual("PASS", check_batch([row], aesthetic_profile="project")["status"])

    def test_white_or_invisible_candidates_cannot_become_image_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "角色-群众合板.png"
            for mode, color in (("RGB", "white"), ("RGBA", (0, 100, 150, 0))):
                with self.subTest(mode=mode):
                    Image.new(mode, (160, 90), color).save(path)
                    evidence = {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                    with self.assertRaisesRegex(RecordError, "Empty image"):
                        verify_file(evidence, folder, image=True)
                    result = build_sheets(folder, folder / "sheets")
                    self.assertEqual("FAIL", result["status"])
                    self.assertIn("Empty image", result["corrupt"][0]["reason"])

    def test_review_from_scattered_files_and_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            images = []
            manifest = work / "asset_manifest.json"
            out = work / "review"
            for i, name in enumerate(("角色-马春梅默认状态", "场景-包间夜间状态")):
                file = work / str(i) / (name + ".png")
                file.parent.mkdir()
                Image.new("RGB", (160, 90), (80 * i, 60, 90)).save(file)
                images.append({"status": "approved", "export_name": file.name,
                               "asset_kind": ("character", "scene")[i], "stage": ("five_view", "scene")[i],
                               "final_image": {"path": str(file.relative_to(work)), "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}})
            def write_manifest():
                manifest.write_text(json.dumps({"assets": images}), encoding="utf-8")
            write_manifest()
            self.assertEqual(2, build_sheets(manifest, out, 1, 1)["sheets_created"])
            self.assertEqual(1, build_cast_faces(manifest, out)["single_characters_found"])
            self.assertEqual(0, build_sheets(manifest, out, 1, 1)["sheets_created"])
            foreign = out / "sheet_99.jpg"
            foreign.write_bytes(b"personal")
            changed = work / images[1]["final_image"]["path"]
            Image.new("RGB", (160, 90), "gray").save(changed)
            with self.assertRaisesRegex(ValueError, "changed after adoption"):
                build_sheets(manifest, out, 1, 1)
            images[1]["final_image"]["sha256"] = hashlib.sha256(changed.read_bytes()).hexdigest()
            write_manifest()
            result = build_sheets(manifest, out, 1, 1)
            self.assertEqual((1, 1), (result["sheets_created"], result["sheets_reused"]))
            self.assertEqual(b"personal", foreign.read_bytes())
            self.assertEqual(1, build_cast_faces(manifest, out)["sheets_reused"])


if __name__ == "__main__":
    unittest.main()
