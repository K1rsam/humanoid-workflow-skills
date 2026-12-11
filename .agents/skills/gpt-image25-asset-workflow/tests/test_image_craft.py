"""Offline regressions for actual model instructions across media and asset types."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from image_craft import compile_prompt, is_panel, q_strip_prompt
from check_base_image_prompts import check_batch


class ImageCraftTests(unittest.TestCase):
    def test_outfit_from_approved_board_passes_existing_prompt_check(self):
        row = dict(reference="何师傅换装CH", prompt=(
            "五视图，左一正面与左二侧面从锁骨裁切，下巴完全不入画。"
            "左三完整背面。右侧上下两张头像。64岁，左肩斜挎背包。"
        ), board_layout="five_view", depends_on=["何师傅CH"], same_age_as="何师傅CH", age=64)
        for medium, style in [("live_action", "摄影"), ("2d", "二维"), ("3d", "三维")]:
            with self.subTest(medium=medium):
                prompt = compile_prompt(row, medium=medium)
                self.assertTrue(prompt.startswith(row["prompt"]))
                self.assertIn(style, prompt)
                self.assertIn("左三背身", prompt)
                self.assertIn("右侧两张头像", prompt)
                self.assertIn("同龄母版", prompt)
                self.assertIn("画面左右对调", prompt)
                self.assertIn("年龄感", prompt)
                self.assertIn("旧装残留", prompt)
                self.assertEqual("PASS", check_batch([dict(row, prompt=prompt)], aesthetic_profile="project",
                                                      check_dependencies=False)["status"])
                self.assertEqual(compile_prompt(dict(row, prompt=prompt), medium=medium), prompt)

    def test_younger_state_and_continuity_do_not_force_an_adult_body_or_new_wardrobe(self):
        row = dict(reference="小冬童年CH", prompt="儿童棉袄，袖口打湿。", age=8,
                   depends_on=["成年小冬CH"], wardrobe_continuity_reason="同一镜内淋雨")
        prompt = compile_prompt(row, medium="2d")
        self.assertIn("实际年龄", prompt)
        self.assertIn("本状态年龄", prompt)
        self.assertIn("连续衣装", prompt)
        self.assertNotIn("头身比例", prompt)
        self.assertNotIn("旧装残留", prompt)
        self.assertNotIn("三维", prompt)

    def test_preserve_evidence_of_those_present(self):
        for kind in ("opening_reference", "layout"):
            row = dict(reference="教室SC", prompt="开镜人物两人。", asset_kind=kind)
            self.assertNotIn("空景", compile_prompt(row, medium="3d"))
        row = dict(reference="四名旅客CH", prompt="四人合板。", asset_kind="extras")
        self.assertNotIn("右侧两张头像", compile_prompt(row, medium="live_action"))

    def test_daylight_guard_preserves_story_lamps_and_reverse_angle(self):
        row = dict(reference="茶室日景反打SC", prompt="窗外是河堤，左侧为正门。", depends_on=["茶室日景SC"])
        prompt = compile_prompt(row, medium="live_action")
        self.assertIn("固定地标", prompt)
        self.assertIn("熄灭", prompt)
        self.assertNotIn("机位不变", prompt)
        row["prompt"] += "案上点燃一支烛。"
        self.assertNotIn("熄灭", compile_prompt(row, medium="live_action"))

    def test_panel_requires_concrete_art_direction_and_defaults_to_solid(self):
        row = dict(reference="航海家系统面板PR", prompt="蓝色边框浮动一行字。")
        with self.assertRaisesRegex(ValueError, "PANEL_DESIGN_REQUIRED"):
            compile_prompt(row, medium="3d")
        row["prompt"] = "贝母边框，潮汐纹与船锚顶冠。上栏显示潮位，底栏显示剩余时间。\n画内原文｜12:08"
        solid = compile_prompt(row, medium="2d")
        self.assertIn("画内原文｜12:08", solid)
        self.assertIn("不透明纯色底", solid)
        self.assertNotIn("三维", solid)
        rgba = compile_prompt(row, medium="3d", transparent=True)
        self.assertIn("真透明通道", rgba)
        self.assertNotIn("不透明纯色底", rgba)
        with self.assertRaisesRegex(ValueError, "TRANSPARENCY_CONFLICT"):
            compile_prompt(dict(row, prompt=solid), medium="2d", transparent=True)
        with self.assertRaisesRegex(ValueError, "TRANSPARENCY_CONFLICT"):
            compile_prompt(dict(row, sub_type="panel_rgba"), medium="2d")

    def test_physical_panel_and_quoted_or_negated_instructions(self):
        row = dict(reference="电梯控制面板PR", prompt="不透明背景，透明玻璃按钮，禁止四宫格。仅显示“透明背景”。")
        self.assertFalse(is_panel(row))
        self.assertIn("不透明纯色底", compile_prompt(row, medium="live_action"))
        with self.assertRaisesRegex(ValueError, "系统面板"):
            compile_prompt(row, medium="live_action", transparent=True)
        with self.assertRaisesRegex(ValueError, "TRANSPARENCY_CONFLICT"):
            compile_prompt(dict(row, prompt="纯透明底。"), medium="2d")
        with self.assertRaisesRegex(ValueError, "PROP_STATE_LAYOUT_CONFLICT"):
            compile_prompt(dict(row, prompt="四宫格展示操作前后状态。"), medium="2d")
        grid = dict(reference="铜火锅PR", prompt="一口九宫格火锅，黄铜圆形锅身。")
        self.assertTrue(compile_prompt(grid, medium="3d").startswith(grid["prompt"]))

    def test_q_strip_is_a_separate_derivative_of_one_non_child(self):
        row = dict(reference="程程CH", prompt="五视图，左边三栏，右侧上下头像。", age_stage="adult")
        self.assertIn("1:3", q_strip_prompt(row))
        self.assertNotIn("五视图", q_strip_prompt(row))
        for overrides in ({"age": "10-13"}, {"age_stage": "child"}, {"age_stage": "unknown"},
                          {"asset_kind": "group"}, {"reference": "教室SC"}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                q_strip_prompt(dict(row, **overrides))


if __name__ == "__main__":
    unittest.main()
