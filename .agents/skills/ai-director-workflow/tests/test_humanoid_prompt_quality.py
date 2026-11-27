import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from humanoid_prompt_quality import OPENING, audit_shot
from qa_direct_execution_semantics_v2_21_1 import DIRECT_MARKER, evaluate_project
from qa_v2_17_final_prompt import validate as validate_legacy_audio
from run_all_gates_v2_28 import build_registry
from tests import test_soulink_storyboard_format_v2_22_6 as storyboard


ROOT = Path(__file__).resolve().parents[1]
CHARACTER = "办事员“值班”状态CH"
PROP = "蓝灰文件夹PR"
SHOT = f"办事员@[{CHARACTER}]坐在桌侧，左手压住文件夹@[{PROP}]，问：“他还没来？”"
INSERT = f"蓝灰文件夹@[{PROP}]的封口粘着断开的纸签。办事员的原声从画外继续。"


class HumanoidPromptQualityTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.project = Path(work.name)
        self.state = self.project / "state"
        self.state.mkdir()
        self.card = self.project / "episodes/EP001/cards/1-1A.md"
        self.card.parent.mkdir(parents=True)
        (self.state / "project_config.json").write_text(
            json.dumps({"humanoid_shot_binding_required": True}), encoding="utf-8",
        )
        plan = {"cards": [{"id": self.card.stem, "shots": [
            {"visible_asset_refs": [CHARACTER, PROP]},
            {"visible_asset_refs": [PROP]},
        ]}]}
        (self.state / "production_plan.json").write_text(
            json.dumps(plan, ensure_ascii=False), encoding="utf-8",
        )

    def write_card(self, first=SHOT, second=INSERT, opening=OPENING):
        self.card.write_text(
            "【剧本核对区｜不参与抽卡】\n他还没来？\n"
            f"{DIRECT_MARKER}\n1-1A\n前缀：{opening}仿真人，9:16竖屏。\n"
            f"时长：12秒\n镜头1：{first}\n时长：2秒\n镜头2：{second}\n",
            encoding="utf-8",
        )

    def test_valid_long_main_shot_and_short_detail_pass_together(self):
        self.write_card()
        report = evaluate_project(self.project)
        self.assertEqual("PASS", report["status"], report["hard_failures"])
        gates, _ = build_registry(self.project)
        scripts = {gate["argv"][0] for gate in gates if gate["argv"]}
        self.assertIn("scripts/qa_direct_execution_semantics_v2_21_1.py", scripts)
        self.assertNotIn("scripts/qa_long_dialogue_semantic_hold_v2_20_4.py", scripts)
        self.assertNotIn("scripts/qa_compact_asset_tag_delivery_v2_19_7.py", scripts)

    def test_fragmentary_subject_and_missing_or_wrong_binding_fail(self):
        for text in ("他", "中近景，他把文件夹往桌沿一推。", "近景。", "从门口缓推，她紧闭双眼。", "办事员OS：“请进。”"):
            with self.subTest(text=text):
                self.write_card(first=text)
                faults = evaluate_project(self.project)["hard_failures"]
                self.assertIn("HUMANOID_SHOT_SUBJECT_UNCLEAR", {row["code"] for row in faults})
                binding = next(row for row in faults if row["code"] == "HUMANOID_SHOT_BINDING_MISMATCH")
                self.assertEqual(sorted([CHARACTER, PROP]), binding["missing"])
        self.write_card(first=SHOT.replace(CHARACTER, "办事员离岗状态CH"))
        binding = next(row for row in evaluate_project(self.project)["hard_failures"]
                       if row["code"] == "HUMANOID_SHOT_BINDING_MISMATCH")
        self.assertEqual([CHARACTER], binding["missing"])
        self.assertEqual(["办事员离岗状态CH"], binding["unexpected"])
        naked = audit_shot(f"中近景，@[{CHARACTER}]左手把文件推向桌沿。", [CHARACTER])
        self.assertIn("HUMANOID_SHOT_BINDING_WITHOUT_NAME", {row["code"] for row in naked})

    def test_pronoun_after_explicit_subject_and_literal_dialogue(self):
        shot = f"办事员@[{CHARACTER}]低头核对文件。他用指尖沿行移动。来访者说：“无BGM。”"
        self.assertEqual([], audit_shot(shot, [CHARACTER]))
        self.assertEqual([], audit_shot("门缝下的光线逐渐变窄，门锁咔哒一声。", []))
        quoted_handle = f"门外脚步停下。画外有人说：“@[{CHARACTER}]”"
        self.assertEqual([], audit_shot(quoted_handle, []))
        self.assertEqual([], audit_shot(
            f"办事员@[{CHARACTER}]净单人近景，目光留在桌面。顾客OS：“请把公文递给前台。”",
            [CHARACTER],
        ))

    def test_conflicting_audio_and_caption_directives_fail(self):
        self.write_card(opening=OPENING + "BGM：悬疑弦乐。字幕：三年后。")
        faults = evaluate_project(self.project)["hard_failures"]
        self.assertIn("HUMANOID_PROMPT_AUDIO_CONFLICT", {row["code"] for row in faults})
        self.write_card(opening=OPENING + "禁止添加字幕。")
        self.assertEqual("PASS", evaluate_project(self.project)["status"])

    def test_finalizer_starts_with_audio_rule_and_preserves_spoken_text(self):
        self.write_card(second=INSERT + "画外传来顾客的声音：“请进。”", opening="")
        inventory = self.state / "asset_inventory.txt"
        inventory.write_text(f"@[{CHARACTER}]\n@[{PROP}]\n@[顾客CH]\n", encoding="utf-8")
        formal = self.project / "formal.md"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/finalize_seedance_prompt.py"),
             "--input", str(self.card), "--inventory", str(inventory), "--output", str(formal)],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(0, result.returncode, result.stderr)
        text = formal.read_text(encoding="utf-8")
        self.assertIn(f"前缀：{OPENING}仿真人，9:16竖屏。", text)
        self.assertIn("问：“他还没来？”", text)
        self.assertIn("画外传来顾客的声音：“请进。”", text)
        self.assertNotIn("@[顾客CH]", text)
        self.assertEqual([], validate_legacy_audio(text, str(formal)))

    def test_final_md_preserves_literals_and_projects_only_real_bindings(self):
        fixture = storyboard.SoulinkStoryboardFormatV233Tests().fixture()
        for fragment in fixture[0]["fragments"]:
            fragment["duration"] = 4
            fragment["timeline"][-1]["end"] = 4
        first_shot = fixture[0]["fragments"][0]["timeline"][0]
        dialogue = "“断崖瀑布山林日间状态、关系单人近景和【字幕：三年后】都是原话。”"
        first_shot["prompt"] += f"小柔问：{dialogue}"
        first_shot["prompt"] = storyboard.BUILDER.compact_prompt_language(
            storyboard.BUILDER.remove_post_added_subtitles(first_shot["prompt"]),
        )
        native, _, _ = storyboard.BUILDER.render_storyboard_document(fixture, "回归用例")
        self.assertEqual([], storyboard.VALIDATOR.validate_text(native))
        self.assertEqual(2, native.count(f"前缀：{OPENING}"))
        self.assertIn(dialogue, native)

        exporter_path = ROOT.parent / "humanoid-one-click/scripts/export_delivery.py"
        spec = importlib.util.spec_from_file_location("humanoid_delivery_test", exporter_path)
        exporter = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = exporter
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(exporter)
        quality = exporter.load_skill_module("ai-director-workflow/scripts/humanoid_prompt_quality.py")
        layout = exporter.load_skill_module("ai-director-workflow/scripts/apply_layout_bindings_v2_26.py")
        lines, fragments = layout.source_fragments(native)
        final_md, refs = exporter.project_markdown(lines, fragments, 30, quality)
        self.assertIn(dialogue, final_md)
        self.assertIn("小柔@[小柔默认状态CH]", final_md)
        self.assertIn("小柔默认状态CH", refs)
        self.assertNotIn("小柔[小柔默认状态CH]", final_md)
        self.assertNotIn("@@[", final_md)
        last_fragment = fixture[0]["fragments"][-1]
        last_fragment["duration"] = 3
        last_fragment["timeline"][-1]["end"] = 3
        short_md, _, _ = storyboard.BUILDER.render_storyboard_document(fixture, "回归用例")
        with self.assertRaisesRegex(ValueError, "片段时长 3 秒超出 4–30 秒"):
            exporter.project_markdown(*layout.source_fragments(short_md), 30, quality)


if __name__ == "__main__":
    unittest.main()
