"""Offline contract tests for director design, both pilot proposals, and the delivered prompt."""
from pathlib import Path
import sys
import unittest
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name / "scripts") for name in ("humanoid-one-click", "gpt-image25-asset-workflow")]
from character_design import resolve_character_designs
from check_base_image_prompts import check_batch, state_overrides_figure, validate_design_row
from featured_casting import validate_casting_v12
from image_craft import compile_prompt, render_design
from v12_cast_fixture import BOARD, alternate, attach_design


class CastingContracts(unittest.TestCase):
    def setUp(self):
        self.root = attach_design(dict(reference="掌柜母版CH", depends_on=[], age_stage="adult"))
        self.child = attach_design(dict(reference="掌柜冬装CH", depends_on=["掌柜母版CH"], age_stage="adult"))
        self.rows = [self.root, self.child]
        self.config = dict(asset_medium="live_action")

    def check(self):
        validate_casting_v12(self.config, self.rows)

    def test_both_proposals_compile_from_frozen_design(self):
        for proposal in (self.rows, [{**r, **alternate(r)} for r in self.rows]):
            validate_casting_v12(self.config, proposal)
            for row in proposal:
                before = deepcopy(row)
                submitted = compile_prompt(row, medium="live_action")
                self.assertEqual(row, before)
                self.assertIn(render_design(row), submitted)
                self.assertNotIn("伙计", submitted)
                self.assertNotIn("服装样卡", submitted)
                self.assertEqual(submitted, compile_prompt({**row, "prompt": submitted}, medium="live_action"))
                self.assertEqual("PASS", check_batch([{**row, "prompt": submitted}], check_dependencies=False)["status"])

    def test_media_separation(self):
        for medium, token in (("live_action", "自然肤质"), ("3d", "三维角色"), ("2d", "二维角色")):
            text = compile_prompt(self.root, medium=medium)
            self.assertIn(token, text)
            self.assertEqual("自然肤质" in text, medium == "live_action")
        self.root["prompt"] += "皮肤毛孔清楚。"
        with self.assertRaisesRegex(ValueError, "MEDIUM_CONFLICT"):
            compile_prompt(self.root, medium="3d")

    def test_standalone_partial_prompt_cannot_silently_drop_decisions(self):
        for field in ("casting", "skin", "hair", "wardrobe", "fabric", "light", "keep", "change"):
            trimmed = self.root["prompt"].replace(self.root["casting_design"][field], "")
            row = {**self.root, "prompt": trimmed}
            with self.assertRaisesRegex(ValueError, "PROMPT_DRIFT"):
                compile_prompt(row, medium="live_action")
            self.assertIn("CASTING_PROMPT_DRIFT", [i["code"] for i in check_batch([row])["issues"]])

    def test_distinct_details_required(self):
        self.root["casting_design"]["fabric"] = self.root["casting_design"]["light"]
        with self.assertRaisesRegex(ValueError, "DUPLICATE_DETAIL"):
            self.check()

    def test_registry_cannot_be_overridden(self):
        entry = dict(reference_tag=self.root["reference"], casting_design=alternate(self.root)["casting_design"])
        with self.assertRaisesRegex(ValueError, "casting_design"):
            resolve_character_designs(self.rows, dict(assets=[entry]))

    def test_hair_changes_have_independent_reason(self):
        self.child["hair_version"] = "serial-2"
        with self.assertRaisesRegex(ValueError, "HAIR_VERSION_DUPLICATE"):
            self.check()
        self.child["casting_design"]["hair"] = "新剪短发露出耳际"
        self.child["prompt"] = BOARD + render_design(self.child)
        with self.assertRaisesRegex(ValueError, "HAIR_CHANGE_REASON"):
            self.check()
        self.child["hair_change_reason"] = "节前在街口理发，剪短耳侧"
        self.check()
        self.child["hair_version"] = self.root["hair_version"]
        with self.assertRaisesRegex(ValueError, "HAIR_VERSION_DRIFT"):
            self.check()

    def test_same_age_one_hop_and_face_consistency(self):
        third = {**self.child, "reference": "掌柜工作装CH", "depends_on": [self.child["reference"]]}
        self.rows.append(third)
        with self.assertRaisesRegex(ValueError, "CASTING_MASTER"):
            self.check()
        self.rows.pop()
        self.child.update(alternate(self.child))
        with self.assertRaisesRegex(ValueError, "FACE_DRIFT"):
            self.check()
        self.child["identity_id"] = "day-2"
        with self.assertRaisesRegex(ValueError, "IDENTITY_SPLIT"):
            self.check()

    def test_ensemble_does_not_share_a_design_or_collapse_to_support(self):
        other = {**self.root, "reference": "伙计CH", "story_character_id": "other", "identity_id": "other",
                 "role_tier": "support"}
        with self.assertRaisesRegex(ValueError, "DUPLICATE_FACE"):
            validate_casting_v12(self.config, [self.root, other])
        with self.assertRaisesRegex(ValueError, "NO_LEAD"):
            validate_casting_v12(self.config, [other])
        cast = {"identities": [dict(id="other", role_tier="主角")]}
        with self.assertRaisesRegex(ValueError, "TIER_CONFLICT"):
            validate_casting_v12(self.config, [other], cast)

    def test_wardrobe_and_reference_scope(self):
        self.root["reference_assets"] = ["服装样卡"]
        with self.assertRaisesRegex(ValueError, "REFERENCE_CONFLICT"):
            self.check()
        self.root["casting_design"]["reference_studies"][0]["usage"] = "input"
        self.config["reference_assets"] = [dict(id="服装样卡")]
        self.check()
        self.root["wardrobe_signature"] = "深蓝卡其布褂"
        with self.assertRaisesRegex(ValueError, "PROMPT_DRIFT"):
            self.check()

    def test_plot_state_and_visual_changes(self):
        row = {**self.root, "state_reason": "清晨八个月孕肚起幅，尚未梳齐"}
        row["casting_design"] = dict(self.root["casting_design"], change="孕期轮廓温和")
        row["prompt"] = BOARD + render_design(row)
        with self.assertRaisesRegex(ValueError, "STATE_LOST"):
            validate_design_row(row)
        row["casting_design"]["change"] = "八个月孕肚侧面明显隆起，前摆抬高"
        row["prompt"] = BOARD + render_design(row)
        with self.assertRaisesRegex(ValueError, "HAIR_CONFLICT"):
            validate_design_row(row)
        row["casting_design"]["change"] += "，发丝略散"
        row["prompt"] = BOARD + render_design(row)
        self.assertTrue(state_overrides_figure(row))
        validate_design_row(row)
        with self.assertRaisesRegex(ValueError, "SHAPE_CONFLICT"):
            validate_design_row({**row, "prompt": row["prompt"] + "向腰前流畅回收。"})
        with self.assertRaisesRegex(ValueError, "HAIR_CONFLICT"):
            validate_design_row({**row, "prompt": row["prompt"] + "头发光泽顺滑。"})

    def test_action_and_contradictory_board_directions(self):
        for instruction, code in (("手握烟袋，双手空置。", "ACTION_CONFLICT"),
                                  ("左侧三张，三张脚底与头顶都完整。", "LAYOUT_CONFLICT"),
                                  ("右下锁骨/颈根裁切的正面上半身。", "LAYOUT_CONFLICT")):
            with self.assertRaisesRegex(ValueError, code):
                validate_design_row({**self.root, "prompt": self.root["prompt"] + instruction})

    def test_legacy_and_nonhumans(self):
        old = dict(reference="掌柜CH", prompt="眉眼舒展。")
        self.assertIn("眉眼舒展", compile_prompt(old, medium="live_action"))
        with self.assertRaisesRegex(ValueError, "DESIGN_REQUIRED"):
            validate_casting_v12(self.config, [old])
        animal = dict(reference="猫CH", board_layout="animal", asset_kind="animal", prompt="黑背白足。")
        validate_casting_v12(self.config, [animal])
        self.assertNotIn("定妆照", compile_prompt(animal, medium="live_action"))
