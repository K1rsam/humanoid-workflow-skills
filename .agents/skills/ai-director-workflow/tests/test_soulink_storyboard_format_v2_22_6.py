import copy
import importlib.util
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = ROOT / ".agents" / "skills" / "18-soulink-v28-export" / "scripts"


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BUILDER = load_module("soulink_v234_builder", "build_natural_timeline.py")
VALIDATOR = load_module("soulink_v234_validator", "validate.py")


PREFIX = (
    "Seedance 2.5，9:16竖屏。本场灯光锁定（断崖瀑布山林日间状态）："
    "5600K日光作主光，6500K天空散射光补面，人物主辅光比约3:1，"
    "背景低一档；反打保持同一光位与曝光基准。 "
    "本卡表演状态链：萧凌霜先停半拍再收住，小柔只作一次反应。"
)


class SoulinkStoryboardFormatV233Tests(unittest.TestCase):
    def fixture(self):
        return [{
            "scene": {
                "episode": 1,
                "id": "1-1",
                "location": "断崖瀑布山林日间状态",
                "period": "日",
                "interior": "外",
                "props": ["杀手钢刀出鞘状态", "白马驻立状态"],
                "cast": ["小柔", "杀手首领", "萧凌霜"],
                "cast_assets": ["小柔默认状态", "杀手首领默认状态", "萧凌霜素裙状态"],
            },
            "people": ["小柔默认状态", "杀手首领默认状态", "萧凌霜素裙状态"],
            "fragments": [
                {
                    "duration": 4,
                    "prefix": PREFIX,
                    "fixed_anchor": "断崖瀑布山林日间状态@[断崖瀑布山林日间状态SC]；固定断崖与山林来路。",
                    "station": "小柔默认状态@[小柔默认状态CH]位于断崖瀑布山林日间状态的山林来路；萧凌霜素裙状态@[萧凌霜素裙状态CH]位于断崖前，站立。",
                    "timeline": [{
                        "start": 0,
                        "end": 4,
                        "prompt": "动作中景；同轴侧固定机位。▲萧凌霜素裙状态@[萧凌霜素裙状态CH]勒马停在断崖前，小柔默认状态@[小柔默认状态CH]停在山林来路。",
                    }],
                },
                {
                    "duration": 3,
                    "prefix": PREFIX,
                    "fixed_anchor": "断崖瀑布山林日间状态@[断崖瀑布山林日间状态SC]；固定断崖与山林来路。",
                    "station": "萧凌霜素裙状态@[萧凌霜素裙状态CH]位于断崖前，站立，承接上一片段已完成动作且不重演。",
                    "timeline": [{
                        "start": 0,
                        "end": 3,
                        "prompt": "萧凌霜素裙状态@[萧凌霜素裙状态CH]纯净单人近景；同轴侧固定机位，落句收镜。",
                    }],
                },
            ],
        }]

    def test_renderer_matches_requested_template(self):
        fixture = self.fixture()
        before = copy.deepcopy(fixture)
        text, fragment_count, shot_count = BUILDER.render_storyboard_document(
            fixture, "女帝，县令是假的，县城也是假的"
        )
        self.assertEqual(before, fixture)
        self.assertEqual(2, fragment_count)
        self.assertEqual(2, shot_count)
        self.assertEqual([
            "**【标准化剧本】**",
            "第1集",
            "1-1",
            "场景：断崖瀑布山林日间状态",
            "人物：小柔默认状态、杀手首领默认状态、萧凌霜素裙状态",
            "道具：杀手钢刀出鞘状态、白马驻立状态",
            "片段1",
            "时长：4秒",
            "日 外",
            "片段正文：",
        ], text.splitlines()[:10])
        self.assertEqual([
            "小柔是@[小柔默认状态CH]。",
            "萧凌霜是@[萧凌霜素裙状态CH]。",
            "断崖瀑布山林日间是@[断崖瀑布山林日间状态SC]。",
        ], text.splitlines()[10:13])
        self.assertIn(
            "片段2\n时长：3秒\n日 外\n片段正文：\n"
            "萧凌霜是@[萧凌霜素裙状态CH]。\n"
            "断崖瀑布山林日间是@[断崖瀑布山林日间状态SC]。\n"
            "前缀：",
            text,
        )
        self.assertIn("本场灯光锁定（断崖瀑布山林日间）", text)
        self.assertIn("位于断崖瀑布山林日间的山林来路", text)
        self.assertIn("萧凌霜@[萧凌霜素裙状态CH]勒马", text)
        self.assertNotIn("萧凌霜素裙状态@[萧凌霜素裙状态CH]", text)
        self.assertNotIn("断崖瀑布山林日间状态的山林来路", text)
        self.assertIn("0-4秒：\n镜头1：动作中景", text)
        self.assertIn("片段2\n时长：3秒\n日 外\n片段正文：", text)
        self.assertEqual(6, text.count("@[萧凌霜素裙状态CH]"))
        self.assertEqual(3, text.count("@[小柔默认状态CH]"))
        for compact in ("# 女帝", "## 第1集", "### 1-1", "*****"):
            self.assertNotIn(compact, text)
        for catalog in ("**【角色基础设定库】**", "**【场景基础设定库】**", "**【道具基础设定库】**"):
            self.assertNotIn(catalog, text)
        for hidden in ("本卡表演状态链", "固定场景锚点：", "引用："):
            self.assertNotIn(hidden, text)
        self.assertEqual([], VALIDATOR.validate_text(text))

    def test_empty_character_fragment_keeps_only_scene_binding(self):
        fixture = self.fixture()
        fragment = fixture[0]["fragments"][0]
        fragment["station"] = "空场建立，无人物。"
        fragment["timeline"][0]["prompt"] = "空场中景；同轴侧固定机位，风吹树叶后落定。"
        fixture[0]["fragments"] = [fragment]
        text, _fragments, _shots = BUILDER.render_storyboard_document(fixture, "测试剧")
        body = text.split("片段正文：\n", 1)[1].split("前缀：", 1)[0]
        self.assertEqual(
            "断崖瀑布山林日间是@[断崖瀑布山林日间状态SC]。\n",
            body,
        )
        self.assertEqual([], VALIDATOR.validate_text(text))

    def test_validator_rejects_missing_or_mismatched_bindings(self):
        text, _fragments, _shots = BUILDER.render_storyboard_document(self.fixture(), "测试剧")
        missing = text.replace("小柔是@[小柔默认状态CH]。\n", "", 1)
        self.assertTrue(any(
            "实际使用人物" in error.message for error in VALIDATOR.validate_text(missing)
        ))
        mismatched = text.replace(
            "小柔是@[小柔默认状态CH]。",
            "小柔是@[萧凌霜素裙状态CH]。",
            1,
        )
        self.assertTrue(any(
            "重复" in error.message or "实际使用人物" in error.message
            for error in VALIDATOR.validate_text(mismatched)
        ))
        wrong_scene = text.replace(
            "断崖瀑布山林日间是@[断崖瀑布山林日间状态SC]。",
            "错误场景是@[错误场景状态SC]。",
            1,
        )
        self.assertTrue(any(
            "本场“场景：”" in error.message for error in VALIDATOR.validate_text(wrong_scene)
        ))

    def test_validator_rejects_binding_without_terminal_full_stop(self):
        text, _fragments, _shots = BUILDER.render_storyboard_document(self.fixture(), "测试剧")
        for replacement in (
            "小柔是@[小柔默认状态CH]",
            "小柔是@[小柔默认状态CH].",
        ):
            with self.subTest(replacement=replacement):
                broken = text.replace(
                    "小柔是@[小柔默认状态CH]。",
                    replacement,
                    1,
                )
                self.assertTrue(any(
                    "中文句号" in error.message for error in VALIDATOR.validate_text(broken)
                ))

    def test_validator_rejects_hidden_metadata_regressions(self):
        text, _fragments, _shots = BUILDER.render_storyboard_document(self.fixture(), "测试剧")
        chain = text.replace("前缀：", "前缀：本卡表演状态链：占位；", 1)
        self.assertTrue(any(
            "本卡表演状态链" in error.message for error in VALIDATOR.validate_text(chain)
        ))
        anchor = text.replace("站位锁定：", "固定场景锚点：不应显示\n站位锁定：", 1)
        self.assertTrue(any(
            "固定场景锚点" in error.message for error in VALIDATOR.validate_text(anchor)
        ))

    def test_validator_rejects_compact_title_delivery(self):
        errors = VALIDATOR.validate_text("# 测试剧｜分镜提示词\n## 第1集\n")
        self.assertTrue(any("首行须为" in error.message for error in errors))

    def test_validator_requires_fragment_numbers_to_restart_and_continue(self):
        text, _fragments, _shots = BUILDER.render_storyboard_document(self.fixture(), "测试剧")
        broken = text.replace("片段2\n", "片段3\n", 1)
        errors = VALIDATOR.validate_text(broken)
        self.assertTrue(any("此处应为片段2" in error.message for error in errors))

    def test_project_title_strips_technical_suffix(self):
        project = Path("女帝县令是假的_第1-94集_9比16_30秒_Seedance2.5_仿真人_V2.21.1")
        config = {"project": project.name}
        self.assertEqual("女帝县令是假的", BUILDER.project_display_title(project, config))

    def test_validator_rejects_full_state_or_truncated_visible_name(self):
        text, _fragments, _shots = BUILDER.render_storyboard_document(self.fixture(), "测试剧")
        mixed = text.replace(
            "萧凌霜@[萧凌霜素裙状态CH]勒马",
            "萧凌霜素裙状态@[萧凌霜素裙状态CH]勒马",
            1,
        )
        self.assertTrue(any(
            "禁止混用完整状态名或截断名" in error.message
            for error in VALIDATOR.validate_text(mixed)
        ))
        truncated = text.replace(
            "萧凌霜@[萧凌霜素裙状态CH]勒马",
            "萧凌霜素@[萧凌霜素裙状态CH]勒马",
            1,
        )
        self.assertTrue(any(
            "禁止混用完整状态名或截断名" in error.message
            for error in VALIDATOR.validate_text(truncated)
        ))

    def test_same_character_two_states_get_state_qualified_aliases(self):
        fixture = self.fixture()
        scene = fixture[0]["scene"]
        scene["cast"] = ["萧凌霜", "萧凌霜"]
        scene["cast_assets"] = ["萧凌霜素裙状态", "萧凌霜战甲状态"]
        fixture[0]["people"] = ["萧凌霜素裙状态", "萧凌霜战甲状态"]
        fragment = fixture[0]["fragments"][0]
        fragment["station"] = (
            "萧凌霜素裙状态@[萧凌霜素裙状态CH]位于断崖前；"
            "萧凌霜战甲状态@[萧凌霜战甲状态CH]位于山林来路"
        )
        fragment["timeline"][0]["prompt"] = (
            "萧凌霜素裙状态@[萧凌霜素裙状态CH]看向"
            "萧凌霜战甲状态@[萧凌霜战甲状态CH]。"
        )
        fixture[0]["fragments"] = [fragment]
        text, _fragments, _shots = BUILDER.render_storyboard_document(fixture, "测试剧")
        self.assertIn("萧凌霜（素裙）是@[萧凌霜素裙状态CH]。", text)
        self.assertIn("萧凌霜（战甲）是@[萧凌霜战甲状态CH]。", text)
        self.assertEqual([], VALIDATOR.validate_text(text))


if __name__ == "__main__":
    unittest.main()
