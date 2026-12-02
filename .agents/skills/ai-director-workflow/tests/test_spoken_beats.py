"""Regression cases for spoken beat reviews and the original V5 inspection mode."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dialogue_direction import inspect_dialogue_direction


def shots(*pairs, header="第1集\n1-1\n片段1"):
    return header + "\n" + "\n".join(f"{span}秒：\n镜头{n}：{body}"
                                     for n, (span, body) in enumerate(pairs, 1))


def review(text, code):
    return [i for i in inspect_dialogue_direction(text)["review_candidates"] if i["code"] == code]


class SpokenBeatTests(unittest.TestCase):
    def test_changing_camera_and_words_still_reveals_one_family(self):
        repeats = [(f"{2*i}-{2*i+2}", f"过肩中景中林禾@[林禾CH]放慢第{i}份的末字：“请取第{i}份。”")
                   for i in range(40)]
        report = inspect_dialogue_direction(shots(*repeats))
        self.assertEqual((40, 40), (report["metrics"]["dialogue_shots"], report["metrics"]["slot_pattern_shots"]))
        group, = [i for i in report["review_candidates"] if i["code"] == "delivery_pattern"]
        self.assertEqual(len(group["shot_lines"]), 40)
        self.assertIn(group["cue"], repeats[0][1])
        self.assertEqual([], review(shots(*repeats[:5]), "delivery_pattern"))
        self.assertFalse(inspect_dialogue_direction(shots(*repeats), extended=False)["review_candidates"])

    def test_repetition_across_short_scenes_still_nominates_a_real_witness(self):
        shot = ("0-4", "过肩中景中林禾@[林禾CH]起音压低：“第二份给我。”")
        text = "\n".join(shots(shot, header=f"第1集\n1-{i+1}\n片段1") for i in range(42))
        group, = review(text, "delivery_pattern")
        self.assertEqual((group["scene"], group["count"]), ("1-1", 1))

    def test_same_scene_bare_and_slot_repetition_share_one_job(self):
        takes = [(f"{4*i}-{4*i+4}", f"纯净单人近景中林禾@[林禾CH]到第{i}份时压低尾音：“留第{i}份。”") for i in range(40)]
        result = inspect_dialogue_direction(shots(*takes))
        groups = [g["code"] for g in result["review_candidates"]]
        self.assertEqual(groups, ["delivery_pattern"])
        legacy = inspect_dialogue_direction(shots(*takes), extended=False)
        self.assertEqual([g["code"] for g in legacy["review_candidates"]], ["HUMANOID_DIALOGUE_SCAFFOLD_REVIEW"])

    def test_volume_requires_evidence_same_speaker_and_timing(self):
        actors = "阿姗@[阿姗CH]"
        yes = actors+"低声耳语的同时大喊：“都出来。”"
        hard = inspect_dialogue_direction(shots(("0-3", yes)))["hard_errors"]
        self.assertEqual([i["code"] for i in hard], ["HUMANOID_SIMULTANEOUS_VOICE_CONFLICT"])
        call = "喊声从阿姗那一侧传出去。"+actors+"起音压低：“大家快看！”"
        self.assertEqual(1, len(review(shots(("0-3", call)), "voice_intensity")))
        for body in [actors+"压低声音：“好了！”", actors+"低声耳语，只让孩子听见：“别动！”",
                     "小张@[小张CH]大喊：“快上车！”阿姗@[阿姗CH]压低尾音：“好！”",
                     actors+"先高喊提醒行人，再压低声音对身旁的小孩说：“别动！”",
                     actors+"避免低声耳语同时大喊，扶住椅背说：“好了。”"]:
            report = inspect_dialogue_direction(shots(("0-3", body)))
            self.assertFalse(report["hard_errors"], body)
            self.assertFalse(any(i["code"] == "voice_intensity" for i in report["review_candidates"]), body)

    def test_short_voice_continuation_silent_insert_and_one_second_boundary(self):
        positive = "沈越@[沈越CH]举杯招呼：“太好了！干！”"
        self.assertEqual(1, len(review(shots(("1.8-2.7", positive)), "sub_second_dialogue")))
        self.assertEqual(1, len(review(shots(("0-0.99999999999999999", positive)), "sub_second_dialogue")))
        for span, take in [("1.2-2.2", positive), ("0-0.9", '信纸写着：“等我回来。”'),
                           ("0-0.9", '切听者攥杯，沈越@[沈越CH]画外续说：“早些回来。”'),
                           ("0-0.9", '沈越@[沈越CH]无声地说：“回来。”'),
                           ("0-0.9", '沈越@[沈越CH]短答：“好。”')]:
            self.assertFalse(review(shots((span, take)), "sub_second_dialogue"))

    def test_late_start_review_and_coincident_motion(self):
        speech = "明早第一班车赶不上我们就得等到后天了"
        late = "小林@[小林CH]从帘内出来站稳了，这才面对阿周开口：“"+speech+"。”"
        self.assertEqual(1, len(review(shots(("0-4", late)), "speech_window")))
        same = "小林@[小林CH]一边走出帘子一边说：“"+speech+"。”"
        self.assertFalse(review(shots(("0-4", same)), "speech_window"))

    def test_adjacent_long_talk_can_be_retained_but_not_joined_across_a_fragment(self):
        line = "中近景阿姗@[阿姗CH]看着窗口：“那封信留在城里了。”"
        pair = shots(("0-8.5", line), ("8.5-18", line))
        issue, = review(pair, "long_dialogue_pair")
        self.assertEqual(issue["shot_lines"], [5, 7])
        separated = shots(("0-8.5", line))+ "\n" +shots(("0-9", line), header="片段2")
        self.assertFalse(review(separated, "long_dialogue_pair"))
        self.assertFalse(review(shots(("0-8.5", line+"说完端起托盘。"), ("8.5-18", line)), "long_dialogue_pair"))
        moving = line.replace("看着窗口", "端稳托盘走向窗口")
        self.assertFalse(review(shots(("0-8.5", line), ("8.5-18", moving)), "long_dialogue_pair"))

    def test_exclamation_and_quotes_on_screen_do_not_establish_raised_voice(self):
        doc = shots(("0-3", "晓燕@[晓燕CH]看见手机显示：“大喊！”，轻声短答：“知道了！”"))
        self.assertFalse(inspect_dialogue_direction(doc)["hard_errors"])
        self.assertFalse(review(doc, "voice_intensity"))
