"""Humanoid V2.4.0 / Image Asset V2.10.0 regression tests."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from asset_plan_review import review_asset_plan
import build_review_sheets as sheets
from check_base_image_prompts import check_batch
import submission_checks as sub
import validate_records as records


class ImageGuardsV240Tests(unittest.TestCase):
    LAYOUT = (
        "16:9横版五视图，左侧2/3三栏全身：左一正面与左二90度纯侧面自锁骨上方裁切，头部与下巴完全不入画；"
        "左三完整背面头顶留白；右侧1/3上下两张头肩特写。"
    )

    def test_normalize_submissions_and_require_refs_for_all_depends_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            master_png = folder / "角色-陈东默认.png"
            Image.new("RGB", (160, 90), "gray").save(master_png)
            queue = [
                {"reference": "陈东默认CH", "depends_on": [], "story_character_id": "陈东", "identity_id": "陈东",
                 "age": 26, "wardrobe_occasion": "日常", "wardrobe_signature": "白衬衫",
                 "prompt": self.LAYOUT + "26岁陈东，白衬衫。"},
                {"reference": "陈东西装CH", "depends_on": ["陈东默认CH"], "story_character_id": "陈东", "identity_id": "陈东",
                 "age": 26, "wardrobe_occasion": "晚宴", "wardrobe_signature": "深灰西装",
                 "prompt": self.LAYOUT + "26岁陈东，深灰西装。"},
            ]
            # Missing reference image on a general (non-glamour) character with depends_on MUST fail
            bad_sub = folder / "bad_sub.json"
            bad_sub.write_text(json.dumps([{"key": "陈东西装CH", "imagegenArgs": {"prompt": queue[1]["prompt"]}}]), encoding="utf-8")
            with self.assertRaisesRegex(records.RecordError, "参考图"):
                sub.check_submissions(queue, bad_sub, None, "project")

            # Passing 'image' only passes check_submissions and normalizes both 'referenced_image_paths' and 'image'
            good_sub = folder / "good_sub.json"
            raw_spec = [{"key": "陈东西装CH", "imagegenArgs": {"prompt": queue[1]["prompt"], "image": [master_png.name]}}]
            good_sub.write_text(json.dumps(raw_spec, ensure_ascii=False), encoding="utf-8")
            self.assertEqual("PASS", sub.check_submissions(queue, good_sub, None, "project")["status"])
            norm = sub.normalize_submissions(raw_spec, base_dir=folder)
            self.assertEqual(norm[0]["imagegenArgs"]["referenced_image_paths"], norm[0]["imagegenArgs"]["image"])
            self.assertEqual([str(master_png.resolve())], norm[0]["imagegenArgs"]["referenced_image_paths"])

    def test_verify_execution_receipts_catches_silent_t2i_fallback(self):
        queue = [
            {"reference": "陈东默认CH", "filename": "角色-陈东默认.png", "depends_on": []},
            {"reference": "陈东西装CH", "filename": "角色-陈东西装.png", "depends_on": ["陈东默认CH"]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            rfile = Path(tmp) / "run-result.json"
            # Reproduce aa1d7699 silent T2I fallback (/images/generations + references: [])
            rfile.write_text(json.dumps({"results": [
                {"key": "陈东西装CH", "endpoint": "/v1/images/generations", "references": []}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(records.RecordError, "DERIVED_ASSET_RAN_AS_T2I"):
                sub.verify_execution_receipts(queue, rfile)

            # Empty references on /images/edits also caught
            rfile.write_text(json.dumps({"results": [
                {"key": "陈东西装CH", "endpoint": "/v1/images/edits", "references": []}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(records.RecordError, "DERIVED_ASSET_MISSING_REFERENCE_RECEIPT"):
                sub.verify_execution_receipts(queue, rfile)

            # Valid I2I receipt passes
            rfile.write_text(json.dumps({"results": [
                {"key": "陈东西装CH", "endpoint": "/v1/images/edits", "references": ["角色-陈东默认.png"]}
            ]}), encoding="utf-8")
            res = sub.verify_execution_receipts(queue, rfile, require_all_derived=True)
            self.assertEqual(1, res["derived_receipts_verified"])

    def test_topology_warnings_and_group_headcount_reminder(self):
        batch = [
            {"reference": "楚香默认CH", "story_character_id": "楚香", "identity_id": "楚香", "age_stage": "adult",
             "depends_on": [], "wardrobe_occasion": "日常", "wardrobe_signature": "浅蓝衬衫",
             "prompt": self.LAYOUT + "浅蓝衬衫。"},
            {"reference": "楚香职业装CH", "story_character_id": "楚香", "identity_id": "楚香", "age_stage": "adult",
             "depends_on": [], "wardrobe_occasion": "售楼", "wardrobe_signature": "米白西装",
             "prompt": self.LAYOUT + "米白西装。"},
            {"reference": "陈东A装CH", "story_character_id": "陈东", "identity_id": "陈东", "age": 26,
             "depends_on": [], "wardrobe_occasion": "A", "wardrobe_signature": "白衣",
             "prompt": self.LAYOUT + "白衣。"},
            {"reference": "陈东B装CH", "story_character_id": "陈东", "identity_id": "陈东", "age": 26,
             "depends_on": ["陈东A装CH"], "wardrobe_occasion": "B", "wardrobe_signature": "灰衣",
             "prompt": self.LAYOUT + "灰衣。"},
            {"reference": "陈东C装CH", "story_character_id": "陈东", "identity_id": "陈东", "age": 26,
             "depends_on": ["陈东B装CH"], "wardrobe_occasion": "C", "wardrobe_signature": "黑衣",
             "prompt": self.LAYOUT + "黑衣。"},
            {"reference": "山道四名手下群像状态CH", "asset_kind": "group", "depends_on": [],
             "prompt": "16:9纯白背景群演合板，山道手下一字排开全身站姿。"},
        ]
        res = check_batch(batch, aesthetic_profile="project")
        wcodes = {w["code"] for w in res["warnings"]}
        self.assertIn("SAME_IDENTITY_MULTIPLE_ROOTS_WARNING", wcodes)
        self.assertIn("MULTI_HOP_WARDROBE_CHAIN_WARNING", wcodes)
        self.assertIn("GROUP_EXACT_HEADCOUNT_REMINDER", wcodes)

    def test_lidded_teacup_not_merged_with_open_cup_and_distinct_house_owners_protected(self):
        queue = [
            {"reference": "堂屋SC", "episodes": [1], "required_for_episodes": [1], "depends_on": [], "prompt": "堂屋。"},
            {"reference": "青花盖杯PR", "episodes": [1], "required_for_episodes": [1], "depends_on": [], "prompt": "盖杯。"},
            {"reference": "玻璃茶杯PR", "episodes": [1, 2], "required_for_episodes": [1, 2], "depends_on": [], "prompt": "茶杯。"},
            {"reference": "宋家茶杯PR", "episodes": [1], "required_for_episodes": [1], "depends_on": [], "prompt": "茶杯。"},
            {"reference": "刘宅茶杯PR", "episodes": [1, 2], "required_for_episodes": [1, 2], "depends_on": [], "prompt": "茶杯。"},
        ]
        md = (
            "1-1\n场景：场景-堂屋\n片段1\n堂屋是@[堂屋SC]。\n"
            "镜头1：桌上摆着盖杯@[青花盖杯PR]与茶杯@[玻璃茶杯PR]。\n"
            "1-2\n场景：场景-堂屋\n片段1\n堂屋是@[堂屋SC]。\n"
            "镜头1：桌上放着茶杯@[宋家茶杯PR]。\n"
            "2-1\n场景：场景-堂屋\n片段1\n堂屋是@[堂屋SC]。\n"
            "镜头1：桌上放着茶杯@[刘宅茶杯PR]与茶杯@[玻璃茶杯PR]。\n"
        )
        plan = review_asset_plan(queue, {"episodes": [1, 2]}, md)
        by_ref = {r["reference"]: r for r in plan["reuse_candidates"]}
        # 青花盖杯PR must NOT be proposed to merge into 玻璃茶杯PR
        self.assertNotIn("青花盖杯PR", by_ref)
        # 宋家茶杯PR must NOT include 刘宅茶杯PR in alternatives
        if "宋家茶杯PR" in by_ref:
            self.assertNotIn("刘宅茶杯PR", by_ref["宋家茶杯PR"]["alternatives"])

    def test_identity_rows_builds_horizontal_comparison_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_dir = root / "imgs"
            out_dir = root / "qa"
            img_dir.mkdir()
            for name, color in (("角色-陈东默认状态.png", "navy"), ("角色-陈东西装状态.png", "darkslategray")):
                Image.new("RGB", (320, 180), color).save(img_dir / name)
            batch_file = root / "batch.json"
            batch_file.write_text(json.dumps([
                {"reference": "陈东默认状态CH", "filename": "角色-陈东默认状态.png", "story_character_id": "陈东", "depends_on": []},
                {"reference": "陈东西装状态CH", "filename": "角色-陈东西装状态.png", "story_character_id": "陈东", "depends_on": ["陈东默认状态CH"]},
            ], ensure_ascii=False), encoding="utf-8")
            report = sheets.build_identity_rows(img_dir, out_dir, batch_file)
            self.assertEqual("PASS", report["status"])
            self.assertEqual(1, report["multi_state_characters"])
            self.assertTrue((out_dir / "identity_rows_01.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
