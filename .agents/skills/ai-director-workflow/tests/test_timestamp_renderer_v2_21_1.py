import json
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_timestamp_shot_prompts_v2_21_1 import compile_project, parse_card, validate_report


CARD = """第21集｜场21-1｜片段21-1A

【剧本核对区｜不参与抽卡】
本片段对应原文：
原文
分镜原文映射：
镜头1：原文一
镜头2：原文二
抽卡时长：5秒

━━━━━━━━━━━━━━━━

【Seedance直接执行区｜整段复制】
21-1A
前缀：测试
站位锁定：测试
时长：2秒
镜头1：甲抬眼。
时长：3秒
镜头2：乙转身离开。
"""


class TimestampRendererTests(unittest.TestCase):
    def make_project(self, text=CARD):
        temp = tempfile.TemporaryDirectory()
        project = Path(temp.name)
        card_dir = project / "episodes" / "EP21" / "cards"
        card_dir.mkdir(parents=True)
        card = card_dir / "21-1A.md"
        card.write_text(text, encoding="utf-8")
        return temp, project, card

    def test_exact_ranges_and_report_hashes(self):
        temp, project, _ = self.make_project()
        self.addCleanup(temp.cleanup)
        report = compile_project(project, project / "timestamp_views", project / "state" / "timestamp_view_report.json")
        output = next((project / "timestamp_views" / "cards").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("[00:00–00:02]", output)
        self.assertIn("[00:02–00:05]", output)
        self.assertTrue(report["formal_prompt_unchanged"])
        self.assertEqual(report["cards"][0]["ranges"][-1]["end"], 5)
        self.assertEqual(validate_report(project)["status"], "PASS")

    def test_duration_mismatch_rejected(self):
        temp, _, card = self.make_project(CARD.replace("抽卡时长：5秒", "抽卡时长：6秒"))
        self.addCleanup(temp.cleanup)
        with self.assertRaisesRegex(ValueError, "SHOT_DURATION_SUM_MISMATCH"):
            parse_card(card)

    def test_body_is_copied_not_rewritten(self):
        temp, project, _ = self.make_project()
        self.addCleanup(temp.cleanup)
        compile_project(project, project / "timestamp_views", project / "state" / "timestamp_view_report.json")
        output = next((project / "timestamp_views" / "cards").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("镜头2：乙转身离开。", output)

    def test_changed_formal_card_invalidates_view(self):
        temp, project, card = self.make_project()
        self.addCleanup(temp.cleanup)
        compile_project(project, project / "timestamp_views", project / "state" / "timestamp_view_report.json")
        card.write_text(CARD.replace("甲抬眼。", "甲缓慢抬眼。"), encoding="utf-8")
        result = validate_report(project)
        self.assertIn("TIMESTAMP_SOURCE_HASH_STALE", {x["code"] for x in result["issues"]})


if __name__ == "__main__":
    unittest.main()
