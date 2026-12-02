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
    COAT = "从衣摆至鞋口双腿修长。厚棉服的棉层遮挡前胸轮廓，外层保留自然厚度；与已审母版比对肩位相符。"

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

    def test_lifestyle_master_requires_observing_legs_as_well_as_front_and_side(self):
        no_legs = self.DIRECT.replace("腿身修长。", "三栏人物缩放一致，鞋底对齐。")
        self.write_board(self.master, no_legs)
        self.assertEqual(1, self.batch()[0])
        # Legacy signed packages continue to accept their original on-image evidence.
        records.check_costumed_bust(self.row, self.master, self.person,
            {self.master["asset_id"]: self.master}, {self.person["character_id"]: self.person},
            {self.row["reference"]: self.row}, self.folder, current_casting=False)

    def test_actual_native_and_api_wardrobe_requests_require_reviewed_master(self):
        from submission_checks import check_submissions
        from check_base_image_prompts import check_batch
        clothing = "雨青府绸小翻领衬衫配高腰裤"
        base = self.row["reference"]
        prompt = ("16:9五视图，左一正面与左二纯侧面从锁骨上方裁切至鞋底，头部与下巴完全不入画；"
                  "左三完整背面头顶留白；右侧上下两张头像。22岁林青，长腿修长，胸型自然丰满，"
                  "正面前胸衣片留出弧形容量；90度侧面胸峰自然前凸，领口端庄。" + clothing)
        child = dict(self.row, reference="林青赴约装CH", asset_id="evening", depends_on=[base],
                     wardrobe_occasion="八十年代县城下班赴约", wardrobe_signature=clothing, prompt=prompt)
        queue = [self.row, child]
        self.write_json("manifest.json", self.manifest)
        args = {"prompt": prompt, "referenced_image_paths": [self.master["export_name"]]}
        inputs = [{"key": child["reference"], "imagegenArgs": args}]
        src, manifest = self.folder/"submit.json", self.folder/"manifest.json"
        def check():
            self.write_json("submit.json", inputs)
            return check_submissions(queue, src, manifest, "project")
        self.assertEqual("PASS", check()["status"])
        args["image"] = args.pop("referenced_image_paths")
        self.assertEqual("PASS", check()["status"])
        # Copying references from a different project or just the two face crops is insufficient.
        head = self.folder/"脸.png"
        Image.new("RGB", (12, 12), "blue").save(head)
        args["image"] = [head.name, head.name]
        with self.assertRaisesRegex(records.RecordError, "母版整图"):
            check()
        args["image"] = [self.master["export_name"]]
        args["prompt"] = prompt.replace("胸型自然丰满，", "").replace("布", "")
        self.assertIn("ADULT_FEMALE_BUST_FULLNESS_MISSING", {x["code"] for x in check()["issues"]})
        vague = dict(child, wardrobe_signature="时代新潮穿搭", prompt=prompt.replace(clothing, "时代新潮穿搭"))
        self.assertIn("WARDROBE_STYLE_DETAIL_MISSING", {i["code"] for i in check_batch([vague], aesthetic_profile="project")["issues"]})
        self.assertEqual("PASS", check_batch([vague], aesthetic_profile="project", current_casting=False)["status"])

    def test_observable_derived_board_needs_full_parent_in_review(self):
        child = dict(self.master, canonical_name="林青春装", export_name="角色-林青春装.png",
                     asset_id="spring", quality_record="spring_review.json")
        self.manifest["assets"].append(child)
        self.queue.append(dict(self.row, reference="林青春装CH", asset_id="spring",
                               depends_on=[self.row["reference"]]))
        review = self.write_board(child, self.DIRECT, copy_faces=True)
        self.assertEqual(0, self.batch()[0])
        review["checks"]["costume_structure"]["image_ids"] = ["current"]
        self.write_json(child["quality_record"], review)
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
