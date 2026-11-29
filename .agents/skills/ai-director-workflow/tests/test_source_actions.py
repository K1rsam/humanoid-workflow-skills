import hashlib
import unittest

from check_source_actions import audit


SRC = "第150集\n150-3 包间｜夜\n△ 老大摘下帽子，把帽子搁在腿上。\n黑三：我来摘帽。".encode()
BASE = ("第150集\n150-3\n片段1\n老大是@[冬衣老大CH]。\n黑三是@[黑三默认状态CH]。\n"
        "前缀：老大摘下帽子。\n站位锁定：老大摘下帽子，搁在腿上。\n")


def record(quote, terms):
    return {"scene": "150-3", "line": 3, "quote": quote, "actor": ["老大"],
            "terms": terms}


def check(shot, items=None):
    if items is None:
        items = [record("老大摘下帽子", [["摘下", "摘掉"], "帽"])]
    return audit(SRC, (BASE + shot).encode(),
                 {"source_sha256": hashlib.sha256(SRC).hexdigest(), "checks": items})


class SourceActionTests(unittest.TestCase):
    def test_screen_action_and_reference(self):
        r = check("镜头1：门侧中景，老大@[冬衣老大CH]右手摘掉旧帽。")
        self.assertEqual(r["status"], "LOCATED")
        self.assertEqual(r["checks"][0]["evidence"], "老大 右手摘掉旧帽")

    def test_no_visual_evidence(self):
        for shot in ["镜头1：桌上放着@[老大摘下帽子PR]。",
                     "镜头1：黑三说：“我看见‘老大摘下帽子’了。”",
                     "镜头1：黑三说：老大摘下帽子。",
                     "镜头1：黑三说：我听完了。老大摘下帽子。",
                     "镜头1：老大没有摘下帽子。", "镜头1：老大准备伸手摘下帽子。",
                     "镜头1：老大将摘下帽子。", "镜头1：老大明天摘下帽子。",
                     "镜头1：老大看向黑三，黑三摘下帽子。",
                     "镜头1：黑三摘下帽子。老大看着他。",
                     "150-4\n片段1\n镜头1：老大摘下帽子。"]:
            with self.subTest(shot=shot):
                self.assertEqual(check(shot)["status"], "REVIEW")

    def test_object_of_look_and_distributive_adverb(self):
        src = "第150集\n150-3 包间｜夜\n△ 老大把帽子分别推到柜边。".encode()
        spec = {"source_sha256": hashlib.sha256(src).hexdigest(),
                "checks": [record("把帽子分别推到柜边", ["帽子", "分别推到", "柜边"])]}
        shot = "镜头1：老大看了黑三一眼，把帽子分别推到柜边。"
        self.assertEqual(audit(src, (BASE + shot).encode(), spec)["review_count"], 0)

    def test_order_in_one_shot_and_repetition(self):
        first = record("老大摘下帽子", ["摘下", "帽"])
        second = record("搁在腿上", ["帽", ["搁", "放"], ["腿上", "膝头"]])
        r = check("镜头1：老大摘下冬帽，老大把帽子放在膝头。", [first, second])
        self.assertEqual(r["review_count"], 0)
        r = check("镜头1：老大把帽子放在膝头。\n镜头2：老大摘下帽子。", [first, second])
        self.assertEqual(r["review_count"], 1)
        self.assertEqual(check("镜头1：老大摘下帽子。", [first, first])["review_count"], 1)

    def test_bad_source_evidence_and_scene(self):
        for row in [record("原稿没有的动作", ["帽"]),
                    dict(record("老大摘下帽子", ["摘下"]), scene="150-1"),
                    dict(record("我来摘帽", ["帽"]), line=4),
                    dict(record("老大摘下帽子", ["摘下"]), storyboard_scene="9-3")]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                check("镜头1：老大摘下帽子。", [row])
        with self.assertRaises(ValueError):
            audit(SRC, b"", {"source_sha256": "0"*64, "checks": [{}]})


if __name__ == "__main__":
    unittest.main()
