"""V2.31.0 / Humanoid V1.7.0 gates: axis, OS mouth cue, non-visual wording, density, composite speakers, visual facts."""
import unittest

from humanoid_prompt_quality import audit_document_quality, audit_visual_facts, collect_v231_findings

VERBS = ["扶稳门槛", "按住账本", "推开窗棂", "摩挲茶盖", "端稳搪瓷缸", "掸去袖灰", "握紧秤杆", "压平单据",
         "拾起铅笔", "扯直衣角", "拨响算珠", "拧紧壶盖", "扣上箱锁", "掀开布帘", "踏上石阶", "停在桌沿",
         "轻敲桌面", "拉过凳子", "展开信纸", "收起印盒", "合上木匣", "点亮油灯", "关牢木栓", "放下茶碗"]


def build(axis=True, extra_shot="", alias_speaks=False):
    frags = []
    for i in range(24):
        lock = (f"站位锁定：轴线：机位在第{i + 1}号院门东侧，画左木门、画右长桌，楚锋站桌前。" if axis
                else f"站位锁定：第{i + 1}号院门内，楚锋站在桌前。")
        alias = "参农是@[乡亲群演合板CH]。\n" if alias_speaks else ""
        speak = "参农@[乡亲群演合板CH]抬头问：“今天收不收？”" if alias_speaks else f"楚锋@[楚锋状态CH]{VERBS[i]}。"
        frags.append(
            f"时长：8秒\n日 内\n片段正文：\n楚锋是@[楚锋状态CH]。\n{alias}前缀：全程无BGM，无字幕。院内风声。\n{lock}\n"
            f"0-4.0秒：\n镜头1：中景，{speak}\n4.0-8.0秒：\n镜头2：近景第{i + 1}格，{extra_shot or '楚锋@[楚锋状态CH]低头看秤星。'}\n"
        )
    return frags


def codes(frags):
    return [issue["code"] for issue in audit_document_quality([], frags)]


class V231GateTests(unittest.TestCase):
    def test_simple_staging_needs_no_axis_keyword(self):
        self.assertNotIn("HUMANOID_AXIS_LOCK_MISSING", codes(build(axis=True)))
        self.assertNotIn("HUMANOID_AXIS_LOCK_MISSING", codes(build(axis=False)))

    def test_os_needs_closed_mouth_and_no_paren_residue(self):
        self.assertIn("HUMANOID_OS_MOUTH_CUE_MISSING",
                      codes(build(extra_shot="楚锋@[楚锋状态CH]望着窗外，内心独白：“这回不能再输。”")))
        self.assertNotIn("HUMANOID_OS_MOUTH_CUE_MISSING",
                         codes(build(extra_shot="楚锋@[楚锋状态CH]闭口不张嘴望着窗外，内心独白：“这回不能再输。”")))
        self.assertIn("HUMANOID_OS_MOUTH_CUE_MISSING",
                      codes(build(extra_shot="楚锋@[楚锋状态CH]闭口望着窗外，楚锋（OS）：“这回不能再输。”")))

    def test_non_visual_and_abstract_words(self):
        self.assertIn("HUMANOID_NON_VISUAL_WORDING", codes(build(extra_shot="屋里飘着淡淡药香，楚锋@[楚锋状态CH]抬头。")))
        self.assertIn("HUMANOID_ABSTRACT_DEMEANOR_DENSE", codes(build(extra_shot="楚锋@[楚锋状态CH]沉稳笃定地点头。")))
        self.assertNotIn("HUMANOID_NON_VISUAL_WORDING", codes(build(extra_shot="楚锋@[楚锋状态CH]说：“这药香得很。”")))

    def test_overcrowded_short_shot(self):
        crowd = "甲@[甲状态CH]乙@[乙状态CH]丙@[丙状态CH]丁@[丁状态CH]同时围到桌前。"
        self.assertIn("HUMANOID_SHORT_SHOT_OVERCROWDED", codes(build(extra_shot=crowd)))

    def test_recurring_speaker_on_composite(self):
        self.assertIn("HUMANOID_RECURRING_SPEAKER_ON_COMPOSITE", codes(build(alias_speaks=True)))
        findings = collect_v231_findings(build(alias_speaks=True))
        self.assertTrue(findings["composite_speaker_no_pointer"])

    def test_punchline_offscreen_is_review_only(self):
        frags = build(extra_shot="楚锋@[楚锋状态CH]闭口听着，周老@[周老状态CH]画外亮出高价：“我能最高给到你八十万！”")
        self.assertTrue(collect_v231_findings(frags)["punchline_offscreen_review"])

    def test_visual_facts_contradiction(self):
        frags = build(extra_shot="庄家兄弟@[庄家兄弟合板CH]进门摘帽抖雪。")
        facts = {"庄家兄弟合板CH": {"absent": ["帽"], "summary": "左老大无帽，右老二无沿针织帽"}}
        self.assertTrue(audit_visual_facts(frags, facts))
        self.assertFalse(audit_visual_facts(build(), facts))


if __name__ == "__main__":
    unittest.main()
