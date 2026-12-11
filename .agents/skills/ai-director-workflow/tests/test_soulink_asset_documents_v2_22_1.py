import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILDER = (
    ROOT
    / ".agents"
    / "skills"
    / "18-soulink-v28-export"
    / "scripts"
    / "build_natural_timeline.py"
)
SPEC = importlib.util.spec_from_file_location("soulink_v28_builder", BUILDER)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

VALIDATOR_PATH = (
    ROOT
    / ".agents"
    / "skills"
    / "18-soulink-v28-export"
    / "scripts"
    / "validate.py"
)
VALIDATOR_SPEC = importlib.util.spec_from_file_location("soulink_v28_validator", VALIDATOR_PATH)
VALIDATOR = importlib.util.module_from_spec(VALIDATOR_SPEC)
assert VALIDATOR_SPEC and VALIDATOR_SPEC.loader
sys.modules[VALIDATOR_SPEC.name] = VALIDATOR
VALIDATOR_SPEC.loader.exec_module(VALIDATOR)


class SoulinkAssetDocumentTests(unittest.TestCase):
    def test_stage18_detects_missing_master_from_cast_aliases_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            cast = {"identities": [{"id": "clerk", "refs": ["小贺值班CH", "售票员下班CH"]}]}
            batch = [
                dict(reference="小贺值班CH", asset_kind="character", age=36, wardrobe_occasion="售票值班",
                     wardrobe_signature="藏蓝制服配白衬衫", prompt="正面，眉尾浅痣，藏蓝制服配白衬衫。"),
                dict(reference="售票员下班CH", asset_kind="character", age=36, wardrobe_occasion="下班回家",
                     wardrobe_signature="深褐短大衣配灰围巾", prompt="正面，眉尾浅痣，深褐短大衣配灰围巾。"),
            ]
            path = state / "base_image_prompt_batch.json"
            path.write_text(json.dumps(batch), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SAME_PERSON_MISSING_PARENT_REFERENCE"):
                MODULE.director_asset_rows(state, cast, {})
            batch[1]["depends_on"] = ["小贺值班CH"]
            path.write_text(json.dumps(batch), encoding="utf-8")
            rows = MODULE.director_asset_rows(state, cast, {})
            self.assertEqual([row["story_character_id"] for row in rows], ["clerk", "clerk"])

    def test_scene_variation_resolves_registered_parent_and_rejects_removed_references(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            base = {"asset_id": "S1", "reference_tag": "院落日间SC", "prompt": "单机位满幅，无人院落，西墙开门。"}
            night = {"asset_id": "S2", "reference_tag": "院落夜间SC", "prompt": "单机位满幅，无人院落，同一西门挂灯。",
                     "parent_asset_id": "S1"}
            registry = state / "asset_context.json"
            registry.write_text(json.dumps({"assets": [night, base]}), encoding="utf-8")
            rows = MODULE.director_asset_rows(state, {"identities": []}, {})
            self.assertEqual(rows[0]["depends_on"], ["院落日间SC"])
            night["depends_on"] = ["院落日间SC"]
            registry.write_text(json.dumps({"assets": [night, base]}), encoding="utf-8")
            rows[0]["depends_on"] = []
            (state / "base_image_prompt_batch.json").write_text(json.dumps(rows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "漏掉了 03 登记的父依赖"):
                MODULE.director_asset_rows(state, {"identities": []}, {})

    def test_locked_medium_and_approved_style_take_priority_over_generic_animation(self):
        bible = {"mode": "animation", "style": "3D CG"}
        self.assertIn("二维", MODULE.asset_style_prefix(bible, {"asset_medium": "2d"}, "道具"))
        self.assertIn("真人", MODULE.asset_style_prefix(bible, {"asset_medium": "live_action"}, "场景"))
        self.assertIn("3D", MODULE.asset_style_prefix({}, {"asset_medium": "3d"}, "场景"))
        self.assertIn("二维", MODULE.asset_style_prefix({"mode": "2D animation"}, {}, "场景"))
        self.assertNotIn("3D", MODULE.asset_style_prefix({"mode": "animation"}, {}, "场景"))
        bible["asset_style_prefixes"] = {"场景": "淡彩水墨"}
        self.assertEqual(MODULE.asset_style_prefix(bible, {"asset_medium": "2d"}, "场景"), "淡彩水墨")

    def test_reviewed_scene_and_legible_prop_survive_an_empty_cast(self):
        scene_prompt = "二维手绘，空站台雨棚与检票口同侧，满幅无人物。"
        prop_prompt = "米白车票置于深蓝纯色底，中央大字“七号门”，边缘辅线只用刻度。"
        batch = [dict(reference="站台日间SC", prompt=scene_prompt, depends_on=[]),
                 dict(reference="车票PR", prompt=prop_prompt, depends_on=[])]
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            (state / "base_image_prompt_batch.json").write_text(json.dumps(batch), encoding="utf-8")
            rows = MODULE.director_asset_rows(state, {"identities": []}, {})
            approved = {row["reference"]: row["prompt"] for row in rows}
            scene = {"scene": {"location": "站台日间", "props": ["车票"]}}
            rendered = MODULE.build_asset_generation_prompts([scene], {}, {}, {}, {}, director_context=approved)
            self.assertEqual(rendered, {"人物": {}, "场景": {"站台日间": scene_prompt}, "道具": {"车票": prop_prompt}})
            with self.assertRaisesRegex(ValueError, "车票PR 缺少导演已审道具设计"):
                MODULE.build_asset_generation_prompts([scene], {}, {}, {}, {}, director_context={"站台日间SC": scene_prompt})
            registry = [{"reference_tag": row["reference"], "prompt": row["prompt"]} for row in batch]
            registry[1]["prompt"] = prop_prompt.replace("七号门", "六号门")
            (state / "asset_context.json").write_text(json.dumps({"assets": registry}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "车票PR 的 03 登记"):
                MODULE.director_asset_rows(state, {"identities": []}, {})

    def test_humanoid_uses_directors_current_age_and_outfit_verbatim(self):
        ref = "值班员童年运动会CH"
        text = ("单人人物标准五视图，左一正面、左二90度纯侧面均从锁骨处裁切，头部、下巴与颈部不入画；"
                "左三完整背面头顶留白；右侧上下两格头像。13岁，短发，蓝白校服短外套搭配运动鞋。")
        cast = {"identities": [{"id": "clerk", "refs": [ref]}]}
        registered = {"asset_id": "A1", "reference_tag": ref, "asset_kind": "character", "story_character_id": "clerk",
                      "identity_id": "child", "age": 13, "age_stage": "teen", "figure_profile": "general",
                      "wardrobe_occasion": "校园运动会", "wardrobe_signature": "蓝白校服短外套搭配运动鞋",
                      "prompt": text}
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            (state / "asset_context.json").write_text(json.dumps({"assets": [registered]}), encoding="utf-8")
            rows = MODULE.director_character_rows(state, cast, {})
            self.assertEqual((13, "clerk", text), (rows[0]["age"],rows[0]["story_character_id"],rows[0]["prompt"]))
            scene = {"scene": {"location":"操场", "cast":["值班员"], "cast_assets":[ref[:-2]]}}
            approved = {row["reference"]: row["prompt"] for row in rows}
            rendered = MODULE.build_asset_generation_prompts([scene], {}, {}, {}, approved)
            self.assertEqual(rendered["人物"][ref[:-2]], text)
            with self.assertRaisesRegex(ValueError, "已审人物设计"):
                MODULE.build_asset_generation_prompts([scene], {}, {}, {}, {})
            (state / "base_image_prompt_batch.json").write_text(
                json.dumps([{"reference":ref, "prompt":text.replace("13岁","28岁")}]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "03 登记"):
                MODULE.director_character_rows(state, cast, {})

    def fixture(self):
        return [
            {
                "scene": {"episode": 1, "id": "1-1"},
                "fragments": [
                    {
                        "number": 1,
                        "assets": {
                            "scenes": ["断崖瀑布山林日间状态"],
                            "characters": ["萧凌霜素裙状态", "小柔默认状态"],
                            "props": ["白马驻立状态"],
                        },
                    },
                    {
                        "number": 2,
                        "assets": {
                            "scenes": ["断崖瀑布山林日间状态"],
                            "characters": ["萧凌霜素裙状态", "小柔默认状态"],
                            "props": ["白马驻立状态"],
                        },
                    },
                ],
            },
            {
                "scene": {"episode": 2, "id": "2-1"},
                "fragments": [
                    {
                        "number": 1,
                        "assets": {
                            "scenes": ["县衙正堂日间状态"],
                            "characters": ["萧凌霜素裙状态", "县令默认状态"],
                            "props": [],
                        },
                    }
                ],
            },
        ]

    def test_asset_prompt_document_groups_unique_assets_with_generation_prompts(self):
        rows = self.fixture()
        rows[0]["scene"].update({
            "period": "日", "interior": "外", "location": "断崖瀑布山林日间状态",
            "cast": ["萧凌霜", "小柔"],
            "cast_assets": ["萧凌霜素裙状态", "小柔默认状态"],
            "props": ["白马驻立状态"], "atom_uids": ["L1"],
            "topology": "山林小路连接断崖", "foreground": "碎石", "background": "瀑布",
            "_lighting_profile": {"prompt": "5600K日光从左后方作侧逆主光。"},
        })
        rows[0]["people"] = ["萧凌霜素裙状态", "小柔默认状态"]
        rows[1]["scene"].update({
            "period": "日", "interior": "内", "location": "县衙正堂日间状态",
            "cast": ["萧凌霜", "县令"],
            "cast_assets": ["萧凌霜素裙状态", "县令默认状态"],
            "props": [], "atom_uids": ["L2"],
            "_lighting_profile": {"prompt": "5200K窗光从侧面作主光。"},
        })
        rows[1]["people"] = ["萧凌霜素裙状态", "县令默认状态"]
        atoms = {
            "L1": {"kind": "action", "text": "▲萧凌霜身着素白长裙，骑白马停在瀑布断崖前。"},
            "L2": {"kind": "action", "text": "▲萧凌霜走入县衙正堂。"},
        }
        prompts = MODULE.build_asset_generation_prompts(
            rows, atoms, {"mode": "grounded_live_action"}, {"visual_style": "GROUNDED_CINEMATIC_LIVE_ACTION"}
        )
        text = MODULE.render_asset_prompt_document(prompts)
        self.assertEqual(text.count("### 萧凌霜素裙状态"), 1)
        self.assertIn("## 人物", text)
        self.assertIn("## 场景", text)
        self.assertIn("## 道具", text)
        self.assertIn("提示词：真人实拍电影质感", text)
        self.assertNotIn("真实东亚演员骨相", text)
        self.assertIn("5600K日光", text)
        self.assertNotIn("片段1", text)

    def test_episode_index_deduplicates_repeated_fragments(self):
        index = MODULE.build_asset_episode_index(self.fixture())
        self.assertEqual(index["人物"]["萧凌霜素裙状态"], [1, 2])
        self.assertEqual(index["场景"]["断崖瀑布山林日间状态"], [1])
        self.assertEqual(index["道具"]["白马驻立状态"], [1])
        text = MODULE.render_asset_episode_index_document(index)
        self.assertIn("出现集数：第1集、第2集", text)
        self.assertIn("共出现：2集", text)

    def test_final_timeline_accepts_contiguous_ranges_without_duration_labels(self):
        raw = [
            "测试场景是@[测试场景SC]。",
            "前缀：本场灯光锁定（测试）；4000K主光，主辅光比3:1，背景低一档，反打光位连续。",
            "站位锁定：空场建立，无人物。",
            "0-7秒：",
            "镜头1：空场环境建立，摄影机缓慢推进后落定。",
            "7-8秒：",
            "镜头2：门扇轻动，固定机位记录结果。",
            "8-12秒：",
            "镜头3：人物从门口进入并站定。",
        ]
        body = [VALIDATOR.Line(index, text) for index, text in enumerate(raw, 1)]
        errors = []
        VALIDATOR._validate_compact_body(body, "12秒", [], errors, scene_name="测试场景")
        self.assertEqual(errors, [])

    def test_final_timeline_rejects_old_duration_label(self):
        raw = [
            "测试场景是@[测试场景SC]。",
            "前缀：本场灯光锁定（测试）；4000K主光，主辅光比3:1，背景低一档，反打光位连续。",
            "站位锁定：空场建立，无人物。",
            "时长：7秒",
            "镜头1：空场环境建立。",
        ]
        body = [VALIDATOR.Line(index, text) for index, text in enumerate(raw, 1)]
        errors = []
        VALIDATOR._validate_compact_body(body, "7秒", [], errors, scene_name="测试场景")
        self.assertTrue(any("逐镜正文禁止“时长：N秒”" in error.message for error in errors))

    def test_final_timeline_rejects_gap_between_ranges(self):
        raw = [
            "测试场景是@[测试场景SC]。",
            "前缀：本场灯光锁定（测试）；4000K主光，主辅光比3:1，背景低一档，反打光位连续。",
            "站位锁定：空场建立，无人物。",
            "0-3秒：",
            "镜头1：空场环境建立。",
            "4-7秒：",
            "镜头2：人物从门口进入。",
        ]
        body = [VALIDATOR.Line(index, text) for index, text in enumerate(raw, 1)]
        errors = []
        VALIDATOR._validate_compact_body(body, "7秒", [], errors, scene_name="测试场景")
        self.assertTrue(any("无断档承接" in error.message for error in errors))

    def test_fragment_total_must_equal_last_range_endpoint(self):
        raw = [
            "测试场景是@[测试场景SC]。",
            "前缀：本场灯光锁定（测试）；4000K主光，主辅光比3:1，背景低一档，反打光位连续。",
            "站位锁定：空场建立，无人物。",
            "0-7秒：",
            "镜头1：空场环境建立。",
        ]
        body = [VALIDATOR.Line(index, text) for index, text in enumerate(raw, 1)]
        errors = []
        VALIDATOR._validate_compact_body(body, "8秒", [], errors, scene_name="测试场景")
        self.assertTrue(any("等于片段总时长" in error.message for error in errors))


if __name__ == "__main__":
    unittest.main()
