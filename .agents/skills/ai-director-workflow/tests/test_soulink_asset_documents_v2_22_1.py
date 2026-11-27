import importlib.util
import sys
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
