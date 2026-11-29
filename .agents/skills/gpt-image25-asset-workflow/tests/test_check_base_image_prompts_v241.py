"""V2.5.0 prompt-batch checks: bundled props, red/emblem stamps, five-view layout."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_base_image_prompts import check_batch, classify_bundled_prop  # noqa: E402


class BundledPropTests(unittest.TestCase):
    def test_blocks_two_separately_handled_items(self):
        for name in ("粘知了破网树杈与锄头状态", "粉色碎花裙与橘子汽水状态", "大杆秤与算盘状态",
                     "离婚协议与两百万支票", "国营肉票与布票", "木头巡山铁哨与旧手电筒"):
            with self.subTest(name=name):
                self.assertEqual("BLOCK", classify_bundled_prop(name))

    def test_allows_single_objects_whose_names_contain_a_conjunction(self):
        for name in ("青瓷茶壶与茶杯", "徐凯丽与洪小红手写家书", "野猪蹄印与田鸡素描本",
                     "母猪接生和产后护理旧农书", "麻袋装嫩黄水蜜桃与绿叶", "筐装黄橘子与青橘",
                     "黑色金属双筒望远镜与帆布套", "长杆木秤与铁秤砣", "手推蜡纸油印机铁框与滚筒",
                     "旧式活字铅字盘与铅字", "收购站手写收货账本状态"):
            with self.subTest(name=name):
                self.assertEqual("ALLOW", classify_bundled_prop(name))

    def test_other_pairs_are_review_only(self):
        for name in ("糖水杨梅罐头与豆豉鲮鱼铁盒", "活口可拆装木沙发与青石矮桌"):
            with self.subTest(name=name):
                self.assertEqual("REVIEW", classify_bundled_prop(name))

    def test_reasoned_override_turns_block_into_warning(self):
        row = {"reference": "军绿色帆布挎包与铝饭盒PR", "prompt": "纯净单体静物。"}
        self.assertEqual("FAIL", check_batch([row])["status"])
        row.update(bundle_ok=True, bundle_reason="饭盒全剧挂在挎包外侧，从不单独交接")
        result = check_batch([row])
        self.assertEqual("PASS", result["status"])
        self.assertEqual("BUNDLED_PROP_ACCEPTED_WITH_REASON", result["warnings"][0]["code"])


class StampAndLayoutTests(unittest.TestCase):
    def test_positive_red_stamp_is_blocked_but_exclusion_is_fine(self):
        bad = check_batch([{"reference": "收货账本PR", "prompt": "旧账本，右上角盖鲜红公章。"}])
        self.assertIn("PROHIBITED_RED_OR_EMBLEM_STAMP", [i["code"] for i in bad["issues"]])
        good = check_batch([{"reference": "收货凭条PR", "prompt": "极简大字凭条，严禁鲜红公章，蓝灰暗墨字迹。"}])
        self.assertEqual("PASS", good["status"])

    def test_five_view_requires_headless_crop_wording(self):
        bad = check_batch([{"reference": "楚锋默认状态CH", "prompt": "16:9 五视图，左侧三栏全身，右侧两张头像。"}])
        self.assertIn("FIVE_VIEW_HEADLESS_CROP_MISSING", [i["code"] for i in bad["issues"]])
        good = check_batch([{"reference": "楚锋默认状态CH", "prompt": (
            "16:9 五视图：左侧三栏全身，左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；"
            "左三完整背面头顶留白；右侧上下两张头像。")}])
        self.assertEqual("PASS", good["status"])


class BeautyUpgradeTests(unittest.TestCase):
    GOOD_CH = ("16:9 五视图：左侧三栏全身，左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；左三完整背面头顶留白；"
               "右侧上下两张头像。20岁楚玉，五官精致，皮肤白皙通透，齐肩内扣短发配珍珠发卡，雾蓝色羊毛针织开衫配米白府绸衬衫。")

    def test_rustic_words_block_character(self):
        bad = check_batch([{"reference": "楚锋默认状态CH", "prompt": self.GOOD_CH + "皮肤黝黑，真实自然皮肤肌理不磨皮。"}])
        self.assertIn("AESTHETIC_DOWNGRADE_WORD", [i["code"] for i in bad["issues"]])

    def test_negated_or_reasoned_state_passes(self):
        ok = check_batch([{"reference": "楚玉默认状态CH", "prompt": self.GOOD_CH + "衣服整洁，无补丁。"}])
        self.assertEqual("PASS", ok["status"])
        reasoned = check_batch([{"reference": "楚锋落水状态CH", "prompt": self.GOOD_CH + "衣服湿透沾满泥渍。",
                                 "state_reason": "第12集落水后爬上岸"}])
        self.assertEqual("PASS", reasoned["status"])
        self.assertEqual("AESTHETIC_STATE_ACCEPTED_WITH_REASON", reasoned["warnings"][0]["code"])

    def test_missing_aesthetic_anchors_warn(self):
        r = check_batch([{"reference": "楚锋默认状态CH", "prompt": (
            "16:9 五视图：左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；左三完整背面头顶留白。19岁楚锋。")}])
        self.assertIn("AESTHETIC_ANCHOR_MISSING", [w["code"] for w in r["warnings"]])

    def test_scene_and_prop_downgrades(self):
        sc = check_batch([{"reference": "后屋夜间状态SC", "prompt": "空景，墙角堆满垃圾和霉斑。"}])
        self.assertIn("AESTHETIC_DOWNGRADE_WORD", [i["code"] for i in sc["issues"]])
        pr = check_batch([{"reference": "木箱状态PR", "prompt": "纯净单体静物，斑驳木箱，保养良好。"}])
        self.assertEqual("PASS", pr["status"])
        self.assertIn("AESTHETIC_SOFT_DOWNGRADE_REVIEW", [w["code"] for w in pr["warnings"]])


if __name__ == "__main__":
    unittest.main()
