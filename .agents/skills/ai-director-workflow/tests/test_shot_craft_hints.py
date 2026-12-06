import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from humanoid_prompt_quality import inspect_review_sources
from shot_craft_hints import inspect_craft_hints


def scene(*shots, episode=1, scene_number=1, place="柜台"):
    lines = [f"第{episode}集", f"{episode}-{scene_number}", f"场景：场景-{place}",
             "片段1", "时长：8秒", "日 内", "片段正文：", f"{place}是@[{place}SC]。",
             "前缀：全程无BGM，无字幕。", "站位锁定：来客站柜台外。"]
    for number, shot in enumerate(shots, 1):
        lines.extend((f"{2*(number-1)}-{2*number}秒：", f"镜头{number}：{shot}"))
    return "\n".join(lines)


ONSET = "钥匙一响，来客的目光落到桌面。"
LANDING = "店员从腰间解下钥匙。钥匙落到柜台上，来客听见一声脆响。"
WIDE_SHOT = "高处俯瞰整个厂区，画面让人读清门口工人掌中工牌的末位编号。"


class CraftHintTests(unittest.TestCase):
    def test_camera_question_needs_both_incompatible_scales_in_one_shot(self):
        row, = inspect_craft_hints(scene(WIDE_SHOT))
        self.assertEqual(row["code"], "camera_scale_detail")
        self.assertIn(row["cue"], WIDE_SHOT)
        shots = [
            "收据在镜头前的前景，手中收据的末位编号清晰可辨，后景是整个广场的鸟瞰全景。",
            "俯瞰整个厂区。地面工人低头读手中工牌上的小字。",
            "镜头越过前景的工牌，远处俯瞰整个厂区。把焦点拉回掌中工牌，编号清晰可辨。",
            "从升降机上俯拍整个厂区，机位随升降机降到持证人手边，拍清工牌的编号。",
            "俯拍整个厂区，画面看不清工牌的签名。",
            "在屏幕上俯瞰整个厂区，屏幕旁的借据落款清晰可辨。",
            "摄影机留在来客脸上，来客说：“要俯瞰整个厂区，还要读清他的工牌编号。”",
            "工人站着看窗外。", "院门内外同框，焦点从工牌移到工人身后，车正开进大门。",
        ]
        for shot in shots:
            with self.subTest(shot=shot):
                self.assertEqual(inspect_craft_hints(scene(shot)), [])
        self.assertEqual(inspect_craft_hints(scene("航拍厂区全貌。", "贴近门口，工牌的编号清晰可辨。")), [])

    def test_same_falling_object_and_visible_reaction_are_locatable(self):
        for doc, count in [(scene(ONSET + LANDING), 1), (scene(ONSET, LANDING), 2)]:
            row, = inspect_craft_hints(doc)
            self.assertEqual(row["code"], "sound_before_impact")
            self.assertEqual(len(row["shot_lines"]), count)
            self.assertIn(row["cue"], doc.splitlines()[row["line"] - 1])
            self.assertIn("钥匙落到柜台上", row["evidence"])
        self.assertEqual(inspect_craft_hints(scene(ONSET) + "\n" + scene(LANDING, scene_number=2, place="另一间屋")), [])

    def test_distinct_turns_sounds_and_carried_sound_are_valid(self):
        cases = [
            LANDING + "来客转头。", '来客说：“钥匙一响，你就回头。”' + LANDING,
            "来客以为钥匙一响就该抬头。" + LANDING,
            ONSET + "余响从上一镜接来。" + LANDING,
            ONSET + "另一把钥匙落到桌上，发出一声脆响。",
            ONSET + "第二声紧跟着传来，钥匙落到柜台上，听见一声脆响。",
            ONSET + "钥匙落到桌上，门铃发出一声脆响。",
            ONSET + "钥匙落到桌上，没有发出一声脆响。",
            ONSET + "茶盖落到柜台上，发出一声脆响。",
            "钥匙在腰间轻轻磕在一起叮一声，来客转头。" + LANDING,
        ]
        for shot in cases:
            with self.subTest(shot=shot):
                self.assertEqual(inspect_craft_hints(scene(shot)), [])

    def test_cli_drilldown_scopes_hints_without_new_legacy_signoffs(self):
        doc = scene(WIDE_SHOT) + "\n" + scene(ONSET, LANDING, episode=2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "分镜.md"
            path.write_text(doc, encoding="utf-8")
            cli = [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "humanoid_prompt_quality.py"), str(path)]
            basic = json.loads(subprocess.run(cli, capture_output=True).stdout)
            scoped = json.loads(subprocess.check_output(cli + ["--review-details", "--episodes", "2"]))
        self.assertEqual(basic["review_only"]["craft_hint_counts"], {"camera_scale_detail": 1, "sound_before_impact": 1})
        self.assertEqual([row["code"] for row in scoped["craft_hints"]], ["sound_before_impact"])
        self.assertEqual(scoped["craft_hints"][0]["episode"], 2)
        self.assertTrue({"camera_scale_detail", "sound_before_impact"}.isdisjoint(basic["independent_review"]["by_code"]))
        self.assertEqual(set(inspect_review_sources(doc)), {"dialogue", "shots", "scene_context"})
