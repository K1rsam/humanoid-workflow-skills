"""V2.32.0 / Humanoid V1.8.0 craft checks: delivery cues, back-to-camera faces, appearance leak, wardrobe, structure."""
import unittest

from humanoid_prompt_quality import audit_document_quality, collect_structure_reviews, collect_v232_craft

ACTS = ["扶稳门槛", "按住账本", "推开窗棂", "摩挲茶盖", "端稳搪瓷缸", "掸去袖灰", "握紧秤杆", "压平单据",
        "拾起铅笔", "扯直衣角", "拨响算珠", "拧紧壶盖", "扣上箱锁", "掀开布帘", "踏上石阶", "停在桌沿",
        "轻敲桌面", "拉过凳子", "展开信纸", "收起印盒", "合上木匣", "点亮油灯", "关牢木栓", "放下茶碗"]


def build(delivery=True, extra="", header="日 内", scene="院子日间状态SC"):
    frags = []
    for i in range(24):
        cue = "压低声音、重音落在“收”字，" if delivery else ""
        frags.append(
            f"时长：8秒\n{header}\n片段正文：\n楚锋是@[楚锋状态CH]。\n院子是@[{scene}]。\n前缀：全程无BGM，无字幕。风声。\n"
            f"站位锁定：轴线：机位在第{i + 1}号门东侧，画左木门、画右长桌。\n"
            f"0-4.0秒：\n镜头1：中景，楚锋@[楚锋状态CH]{ACTS[i]}，{cue}说：“今天这批货我们全收下了。”\n"
            f"4.0-8.0秒：\n镜头2：近景第{i + 1}格，{extra or '楚锋@[楚锋状态CH]低头看秤星。'}\n"
        )
    return frags


class CraftTests(unittest.TestCase):
    def test_delivery_coverage_gate(self):
        codes = lambda f: [i["code"] for i in audit_document_quality([], f)]
        self.assertNotIn("HUMANOID_DIALOGUE_DELIVERY_SPARSE", codes(build(delivery=True) + build(delivery=True)))
        self.assertIn("HUMANOID_DIALOGUE_DELIVERY_SPARSE", codes(build(delivery=False) + build(delivery=False)))

    def test_backface_and_appearance_leak_are_reported(self):
        craft = collect_v232_craft(build(extra="楚锋@[楚锋状态CH]背对镜头，眼神里满是不舍。"))
        self.assertTrue(craft["backface_face_conflicts"])
        leak = collect_v232_craft(build(extra="楚锋@[楚锋状态CH]身穿藏青棉袄站在门口。"))
        self.assertTrue(leak["appearance_leaks"])
        ok = collect_v232_craft(build(extra="楚锋@[楚锋状态CH]脱下藏青棉袄搭在椅背。"))
        self.assertFalse(ok["appearance_leaks"])

    def test_wardrobe_review_for_bedroom_night(self):
        craft = collect_v232_craft(build(header="夜 内", scene="楚家卧室夜间状态SC"))
        self.assertTrue(craft["wardrobe_scene_reviews"])

    def test_structure_reviews(self):
        text = ("第1集\n1-1\n片段1\n时长：12秒\n片段正文：\n0-4秒：\n镜头1：远景群山晨雾缭绕。\n"
                "片段2\n时长：14秒\n片段正文：\n0-4秒：\n镜头1：楚锋@[楚锋状态CH]慢动作回头，推拉变焦。\n")
        s = collect_structure_reviews(text)
        self.assertTrue(s["cold_open_without_character"])
        self.assertTrue(s["merge_candidates"])
        self.assertTrue(s["slowmo_dolly_overuse"])


if __name__ == "__main__":
    unittest.main()
