import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from enforce_compact_shot_format_v2_21_0 import compile_card
from qa_direct_execution_semantics_v2_21_1 import validate_text
from shot_authoring import GENERIC_HANDOFF_CAMERA, OLD_FALLBACKS, find_placeholder


def card(body):
    return ("# 第7集｜场7-1｜片段7-1A\n【剧本核对区｜不参与抽卡】\n"
            "本片段对应原文：声音待定。\n抽卡时长：4秒\n【Seedance直接执行区｜整段复制】\n7-1A\n"
            "时长：4秒\n镜头1：" + body + "\n")


class ShotAuthoringTests(unittest.TestCase):
    def test_card_points_to_action_and_will_not_guess_handoff_or_sound(self):
        for phrase in (*OLD_FALLBACKS, "声音：待补。", "收镜点 TBD。", "机位按剧情需要。",
                       "\n备注：声音待补。", "场记说：‘走。’声音待补。"):
            with self.subTest(phrase=phrase):
                prompt = card("小鲁把信收回，两人的手始终隔着桌沿。" + phrase)
                with self.assertRaisesRegex(ValueError, "AUTHOR_SHOT_REQUIRED: 7-1A 镜头1"):
                    compile_card(prompt)
                issues = validate_text(prompt, "7-1A")
                self.assertIn(("AUTHOR_SHOT_REQUIRED", 1), [(i["code"], i.get("shot")) for i in issues])

    def test_director_prose_quiet_shots_and_literal_text_survive_unchanged(self):
        for body in ("固定侧面双人镜。两只手仍隔着桌沿，信留在小鲁手中。直切。",
                     "固定近景。门缝暗下来。", "场记说：“收镜点待定。”门内没人接话。",
                     "场记：机位待定。", "卡片上印着「" + GENERIC_HANDOFF_CAMERA + "」。",
                     "木牌【屏幕文字：声音待补】靠在折椅旁。"):
            with self.subTest(body=body):
                self.assertIsNone(find_placeholder(body))
                self.assertEqual(compile_card(card(body))[0], card(body))
        self.assertEqual(find_placeholder("场记说：机位待定。声音：待补。"), "声音：待补")
