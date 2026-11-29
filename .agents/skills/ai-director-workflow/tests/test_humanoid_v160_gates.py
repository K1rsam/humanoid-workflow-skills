"""V2.31.0 / Humanoid V1.7.0 gates: speech rate, time-of-day vs scene state, hand contradictions."""
import unittest

from humanoid_prompt_quality import (
    audit_document_quality,
    audit_shot,
    audit_time_of_day_mismatch,
    collect_speech_rate_stats,
    count_spoken_chars,
    dusk_day_scene_reviews,
)

VERBS = ["轻搭木闩", "扶稳门槛", "按住账本", "推开窗棂", "摩挲茶盖", "端稳搪瓷缸", "掸去袖灰", "握紧秤杆",
         "压平单据", "拾起铅笔", "扯直棉袄", "拨响算珠", "拧紧壶盖", "扣上箱锁", "掀开布帘", "踏上石阶",
         "停在桌沿", "轻敲桌面", "拉过凳子", "展开信纸", "收起印盒", "合上木匣", "点亮油灯", "关牢木栓"]
LISTEN = ["眉头一皱", "放下茶碗", "抬眼盯住门外", "把算盘往里推", "手指敲着桌沿", "侧身挡住柜门", "把单子折成两半",
          "按住帽檐", "扶正眼镜", "搓了搓冻红的手", "攥紧衣角", "往前凑了半步", "回头看向窗外", "抿了口热茶",
          "把秤砣摆正", "拉开抽屉", "合上账本", "把笔帽拧紧", "看向桌上信封", "把棉帽搁在膝头", "掸掉肩头雪",
          "把凳子往后挪", "低头翻开票据", "把油灯挑亮"]


def build(cps_first: tuple[int, float], cps_second: tuple[int, float]):
    frags, shots = [], []
    for i in range(24):
        a_chars, a_dur = cps_first
        b_chars, b_dur = cps_second
        line_a = ("甲" * a_chars)
        line_b = ("乙" * b_chars)
        s1 = f"镜头1：中景第{i + 1}号院门，楚锋@[楚锋状态CH]左手{VERBS[i]}开口：“{line_a}”"
        s2 = f"镜头2：过肩第{i + 1}位管事{LISTEN[i]}接话：“{line_b}”"
        total = a_dur + b_dur
        frag = (f"时长：{int(total)}秒\n日 内\n片段正文：\n前缀：全程无BGM，无字幕。第{i + 1}场院内风声。\n"
                f"0-{a_dur}秒：\n{s1}\n{a_dur}-{total}秒：\n{s2}\n")
        frags.append(frag)
        shots.extend([s1, s2])
    return shots, frags


class SpeechRateGateTests(unittest.TestCase):
    def codes(self, shots, frags):
        return [issue["code"] for issue in audit_document_quality(shots, frags)]

    def test_six_cps_centre_passes(self):
        shots, frags = build((24, 4.0), (21, 3.5))  # 6.0 and 6.0 cps
        codes = self.codes(shots, frags)
        self.assertNotIn("HUMANOID_DIALOGUE_RATE_OVER_7_FORBIDDEN", codes)
        self.assertNotIn("HUMANOID_DIALOGUE_RATE_HIGH_TAIL", codes)
        self.assertNotIn("HUMANOID_DIALOGUE_RATE_TOO_SLOW", codes)

    def test_over_seven_cps_is_blocked(self):
        shots, frags = build((30, 4.0), (21, 3.5))  # 7.5 cps first shot
        self.assertIn("HUMANOID_DIALOGUE_RATE_OVER_7_FORBIDDEN", self.codes(shots, frags))

    def test_dragging_dialogue_is_blocked(self):
        shots, frags = build((20, 5.5), (18, 4.5))  # 3.6 and 4.0 cps
        self.assertIn("HUMANOID_DIALOGUE_RATE_TOO_SLOW", self.codes(shots, frags))
        stats = collect_speech_rate_stats(frags)
        self.assertGreater(stats["slow_review_count"], 0)

    def test_numbers_are_counted_by_approximate_reading(self):
        self.assertEqual(4, count_spoken_chars("“1995”"))
        self.assertLessEqual(count_spoken_chars("“350,000.00”"), 4)
        self.assertEqual(count_spoken_chars("“今天”【屏幕文字：十二个字的屏幕文本内容】"), 2)


class TimeOfDayAndPhysicalTests(unittest.TestCase):
    def test_night_fragment_with_day_scene_fails(self):
        issues = audit_time_of_day_mismatch("夜", "包间是@[聚仙楼二楼包间日间状态SC]。")
        self.assertEqual("HUMANOID_SCENE_TIME_OF_DAY_MISMATCH", issues[0]["code"])

    def test_day_fragment_with_night_scene_fails(self):
        self.assertTrue(audit_time_of_day_mismatch("午后", "后屋是@[录像厅后屋夜间状态SC]。"))

    def test_matching_and_neutral_states_pass(self):
        self.assertFalse(audit_time_of_day_mismatch("夜", "包间是@[聚仙楼二楼包间夜间状态SC]。"))
        self.assertFalse(audit_time_of_day_mismatch("同日", "后屋是@[录像厅后屋夜间状态SC]。"))
        self.assertFalse(audit_time_of_day_mismatch("日", "村口是@[二河屯村口状态SC]。"))

    def test_dusk_borrowing_day_scene_is_review_only(self):
        self.assertFalse(audit_time_of_day_mismatch("傍晚", "门前是@[自行车铺门前日间状态SC]。"))
        self.assertTrue(dusk_day_scene_reviews("傍晚", "门前是@[自行车铺门前日间状态SC]。"))
        self.assertFalse(dusk_day_scene_reviews("傍晚", "门前是@[自行车铺门前傍晚状态SC]。"))

    def test_empty_hand_holding_object_is_flagged(self):
        codes = [i["code"] for i in audit_shot("楚锋@[楚锋状态CH]空手紧攥成绩单@[成绩单PR]站在坡下。")]
        self.assertIn("HUMANOID_PHYSICAL_CONTRADICTION", codes)
        codes = [i["code"] for i in audit_shot("楚锋@[楚锋状态CH]空着的左手攥着成绩单@[成绩单PR]站在坡下。")]
        self.assertNotIn("HUMANOID_PHYSICAL_CONTRADICTION", codes)


if __name__ == "__main__":
    unittest.main()
