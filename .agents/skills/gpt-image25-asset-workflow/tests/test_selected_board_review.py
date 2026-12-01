import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import validate_records as records


class SelectedBoardReviewTests(unittest.TestCase):
    DIRECT = "腿身修长。正面薄衫前片随丰满胸型形成完整弧面，门襟垂直。侧面胸峰向前隆起。"
    COAT = "厚棉服的棉层遮挡前胸轮廓，外层保留自然厚度；与已审母版比对肩位相符。"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.manifest = records.load(SKILL / "examples" / "example_asset_manifest.json")
        self.master = self.manifest["assets"][0]
        self.person = self.manifest["characters"][0]
        self.manifest["style"].update(confirmed=True, confirmation_basis="test")
        self.manifest["costumes"][0].update(status="approved", approval_basis="test")
        self.manifest["cast_review"]["status"] = "pass"
        self.person.update(identity_status="approved", approval_basis="test")
        self.master.update(canonical_name="林青薄衫", export_name="角色-林青薄衫.png", status="approved", approval_basis="test")
        self.regions = [[112, 4, 24, 20], [112, 52, 24, 20]]
        self.write_board(self.master, self.DIRECT)
        self.person["identity_master"] = dict(self.master["final_image"], board_layout="five_view",
                                              hair_version="HAIR01", face_regions=self.regions)
        self.row = dict(reference="林青薄衫CH", asset_id=self.master["asset_id"], age=22, age_stage="adult",
                        story_character_id=self.person["story_character_id"], identity_id=self.person["identity_id"],
                        figure_profile="adult_glamour_female", figure_profile_reason="导演选定此成年状态",
                        wardrobe_signature="薄针织衫", prompt="22岁女主。")
        self.queue = [self.row]

    def write_board(self, asset, note, copy_faces=False):
        path = self.folder / asset["export_name"]
        img = Image.new("RGB", (160, 90), "gray")
        if copy_faces:
            img.paste("blue", (2, 8, 10, 38))
        img.save(path)
        asset["final_image"] = {"path": path.name, "sha256": records.file_digest(path)}
        asset["pixel_copy_required"] = copy_faces
        quality = records.load(SKILL / "examples" / "example_character_review.json")
        quality.update(asset_id=asset["asset_id"], inspection_level="image", text_status="pass", passed=True,
                       pixel_copy_required=copy_faces, images=[dict(asset["final_image"], image_id="current")])
        if copy_faces:
            quality["images"].append(dict(self.master["final_image"], image_id="master"))
            quality["pixel_copy"] = dict(source_image_id="master", target_image_id="current", regions=self.regions)
        for name in records.applicable_checks(quality):
            quality["checks"][name] = dict(status="pass", note="测试记录", image_ids=["current"])
        quality["checks"]["costume_structure"] = dict(status="pass", note=note,
                                                       image_ids=["current", "master"] if copy_faces else ["current"])
        self.write_json(asset["quality_record"], quality)
        return quality

    def write_json(self, name, value):
        (self.folder / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def cli(self, *args):
        self.write_json("manifest.json", self.manifest)
        self.write_json("queue.json", self.queue)
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = records.main(["--manifest", str(self.folder / "manifest.json"), *args])
        return code, json.loads(output.getvalue())

    def batch(self):
        return self.cli("--prompt-batch", str(self.folder / "queue.json"))

    def test_selected_status_depends_on_observed_board_at_each_entry(self):
        self.assertEqual(0, self.batch()[0])
        person = self.row["story_character_id"]
        ref = self.row["reference"]
        cast = dict(identities=[dict(id=person, refs=[ref])], cards=[dict(cast=[dict(id=person, ref=ref)])])
        for note in ("腿长比例合格。", "正面呈丰满胸型，侧面布料有褶皱。",
                     self.DIRECT + "实际胸型仍偏小。", self.DIRECT + "双腿仍偏短。", self.DIRECT):
            with self.subTest(note=note):
                self.write_board(self.master, note)
                if note == self.DIRECT:
                    self.row["prompt"] += self.DIRECT
                self.assertEqual(1, self.batch()[0])
                with self.assertRaises(records.RecordError):
                    records.validate_cast_images(self.manifest, cast, self.queue, manifest_base=self.folder)
        self.assertEqual("REGISTERED", records.validate_cast_images(self.manifest, cast, self.queue,
                                                                  require_approved=False)["cast_image_status"])
        self.assertEqual(0, self.cli()[0])
        del self.row["figure_profile"]
        self.assertEqual(0, self.batch()[0])

    def test_thick_board_requires_its_image_and_direct_same_age_master(self):
        coat = dict(self.master, canonical_name="林青冬装", export_name="角色-林青冬装.png",
                    asset_id="coat", quality_record="coat_review.json")
        self.manifest["assets"].append(coat)
        self.queue.append(dict(self.row, reference="林青冬装CH", asset_id="coat", wardrobe_signature="厚棉服"))
        quality = self.write_board(coat, self.COAT, copy_faces=True)
        self.assertEqual(0, self.batch()[0])
        for evidence in (["master"], ["current"]):
            with self.subTest(evidence=evidence):
                changed = copy.deepcopy(quality)
                changed["checks"]["costume_structure"]["image_ids"] = evidence
                self.write_json(coat["quality_record"], changed)
                self.assertEqual(1, self.batch()[0])
        self.write_json(coat["quality_record"], quality)
        for note in ("前胸受到遮挡。", "厚棉服没有遮挡前胸轮廓。", self.COAT + "本板侧面仍偏平。"):
            with self.subTest(note=note):
                changed = copy.deepcopy(quality)
                changed["checks"]["costume_structure"]["note"] = note
                self.write_json(coat["quality_record"], changed)
                self.assertEqual(1, self.batch()[0])
        self.write_json(coat["quality_record"], quality)
        self.row["age"] = 32
        self.assertEqual(1, self.batch()[0])
        self.row["age"] = 22
        self.queue[-1]["wardrobe_signature"] = "薄针织衫"
        self.assertEqual(1, self.batch()[0])
        self.queue[-1]["wardrobe_signature"] = "厚棉服"
        del self.row["figure_profile"]
        self.write_board(self.master, "腿身修长。")
        self.assertEqual(1, self.batch()[0])

    def test_real_evidence_hash_and_state_identity_must_match(self):
        self.row["story_character_id"] = "someone_else"
        self.assertIn("身份不符", self.batch()[1]["error"])
        self.row["story_character_id"] = self.person["story_character_id"]
        with (self.folder / self.master["export_name"]).open("ab") as stream:
            stream.write(b"changed")
        self.assertIn("hash mismatch", self.batch()[1]["error"])


if __name__ == "__main__":
    unittest.main()
