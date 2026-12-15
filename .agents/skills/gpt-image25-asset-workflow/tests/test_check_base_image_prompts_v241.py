"""V2.5.0 prompt-batch checks: bundled props, red/emblem stamps, five-view layout."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_base_image_prompts import check_batch, classify_bundled_prop, classify_character_figure_tier  # noqa: E402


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

    def test_folk_red_lantern_blocks_white_or_red_ban_conflict_and_allows_real_red(self):
        bad1 = check_batch([{"reference": "竹编红纸灯笼PR", "prompt": "竹篾椭圆纸灯笼，参考图浅灰纸显纸纹，不含徽记与红色元素。"}])
        self.assertIn("COLOR_NAME_PROMPT_CONFLICT", [i["code"] for i in bad1["issues"]])
        bad2 = check_batch([{"reference": "庭院一对红灯笼PR", "prompt": "院门楼一对暖米杏素纸古铜灯笼，严禁鲜红正红元素。"}])
        self.assertIn("COLOR_NAME_PROMPT_CONFLICT", [i["code"] for i in bad2["issues"]])
        bad3 = check_batch([{"reference": "新婚大红棉被面PR", "prompt": "低饱和暗藕褐棉布被面，严禁鲜红正红元素。"}])
        self.assertIn("COLOR_NAME_PROMPT_CONFLICT", [i["code"] for i in bad3["issues"]])
        good = check_batch([{"reference": "竹编红纸灯笼PR", "prompt": "16:9纯浅暖灰底，家扎竹篾椭圆传统朱红纸灯笼，纸纹自然，粗棉挂绳，无文字水印。"}])
        self.assertEqual("PASS", good["status"])

    def test_subject_colour_in_both_word_orders(self):
        for ref, prompt in (
            ("红灯笼PR", "传统白色灯笼，竹篾骨架，棉挂绳。"),
            ("门楼红纸灯笼SC", "灯身改为浅灰色。"),
            ("新年红棉袄CH", "左一左二锁骨上裁切且头部不入画，身穿白色棉袄。"),
            ("大红婚被PR", "被面用暗藕褐色斜纹棉布。"),
            ("红头绳PR", "两根米白色的头绳。"),
            ("窗上红喜字SC", "玻璃上的喜字改成灰色。"),
            ("红纸包PR", "折纸包，参考图纸为暖灰，成片另换红纸。"),
            ("红纸请帖PR", "主体为乳白色，红绳装订。"),
        ):
            for style in ("project", "period_idol"):
                with self.subTest(ref=ref, style=style):
                    result = check_batch([dict(reference=ref, prompt=prompt)], aesthetic_profile=style)
                    self.assertIn("COLOR_NAME_PROMPT_CONFLICT", [i["code"] for i in result["issues"]])

    def test_explicit_ban_including_combined_exclusions(self):
        for phrase in ("严禁红色元素", "不含徽记与红色元素", "不得出现任何可识别的红色元素",
                       "去掉所有红色", "严禁任何大红鲜红正红元素或红色衣物", "不使用红色",
                       "无红色徽章，另禁止红色元素", "不画红灯笼"):
            with self.subTest(phrase=phrase):
                result = check_batch([dict(reference="红灯笼PR", prompt="传统朱红灯笼，" + phrase)])
                self.assertEqual(["COLOR_NAME_PROMPT_CONFLICT"], [i["code"] for i in result["issues"]])

    def test_red_subject_can_exclude_specific_details(self):
        for phrase in ("无红色徽章", "严禁红色公章红印泥", "不得出现红色五角星",
                       "禁止红色水印", "无无关红色装饰", "背景无红色元素", "不用白色灯笼",
                       "避免画成米白纸灯笼", "不把红灯笼画成白色", "参考图浅灰纸背景",
                       "暖米杏素纸作背景", "白色流苏和米白挂绳", "纸条文字“禁止红色元素”"):
            with self.subTest(phrase=phrase):
                result = check_batch([dict(reference="红灯笼PR", prompt="朱红灯笼，" + phrase)])
                self.assertEqual([], result["issues"])

    def test_colour_is_bound_to_the_named_item(self):
        for ref, prompt in (("红灯笼PR", "白底，朱红灯笼白色流苏。"),
                            ("红喜字PR", "红喜字，白色灯笼图案。"),
                            ("大红桥值班室SC", "暖灰墙面，无红色元素。"),
                            ("红棉袄CH", "左一左二锁骨上裁切且头部不入画，红棉袄配白色头绳。")):
            with self.subTest(ref=ref):
                self.assertEqual([], check_batch([dict(reference=ref, prompt=prompt)])["issues"])

    def test_actual_submission_is_strict_even_for_a_legacy_queue(self):
        from submission_checks import check_submissions
        row = dict(reference="红灯笼PR", prompt="竹篾朱红灯笼。", depends_on=[])
        submitted = [{"key": row["reference"], "imagegenArgs": {"prompt": "竹篾白色灯笼。"}}]
        result = check_submissions([row], None, None, "project", current_casting=False, submissions=submitted)
        self.assertEqual(["COLOR_NAME_PROMPT_CONFLICT"], [i["code"] for i in result["issues"]])

    def test_five_view_requires_headless_crop_wording(self):
        bad = check_batch([{"reference": "许新默认状态CH", "prompt": "16:9 五视图，左侧三栏全身，右侧两张头像。"}])
        self.assertIn("FIVE_VIEW_HEADLESS_CROP_MISSING", [i["code"] for i in bad["issues"]])
        good = check_batch([{"reference": "许新默认状态CH", "prompt": (
            "16:9 五视图：左侧三栏全身，左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；"
            "左三完整背面头顶留白；右侧上下两张头像。")}])
        self.assertEqual("PASS", good["status"])


class BeautyUpgradeTests(unittest.TestCase):
    GOOD_CH = ("16:9 五视图：左侧三栏全身，左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；左三完整背面头顶留白；"
               "右侧上下两张头像。20岁许珍，五官精致，皮肤白皙通透，齐肩内扣短发配珍珠发卡，雾蓝色羊毛针织开衫配米白府绸衬衫。")

    def test_rustic_words_block_character(self):
        # Default project profile (V2.1.6 baseline) allows realistic period textures; explicit period_idol blocks them.
        row = {"reference": "许新默认状态CH", "prompt": self.GOOD_CH + "皮肤黝黑，真实自然皮肤肌理不磨皮。"}
        self.assertEqual("PASS", check_batch([row])["status"])
        bad = check_batch([row], aesthetic_profile="period_idol")
        self.assertIn("AESTHETIC_DOWNGRADE_WORD", [i["code"] for i in bad["issues"]])

    def test_negated_or_reasoned_state_passes(self):
        ok = check_batch([{"reference": "许珍默认状态CH", "prompt": self.GOOD_CH + "衣服整洁，无补丁。"}], aesthetic_profile="period_idol")
        self.assertEqual("PASS", ok["status"])
        reasoned = check_batch([{"reference": "许新落水状态CH", "prompt": self.GOOD_CH + "衣服湿透沾满泥渍。",
                                 "state_reason": "第12集落水后爬上岸"}], aesthetic_profile="period_idol")
        self.assertEqual("PASS", reasoned["status"])
        self.assertEqual("AESTHETIC_STATE_ACCEPTED_WITH_REASON", reasoned["warnings"][0]["code"])

    def test_missing_aesthetic_anchors_warn(self):
        r = check_batch([{"reference": "许新默认状态CH", "prompt": (
            "16:9 五视图：左一正面与左二纯侧面自锁骨上方裁切，头部与下巴完全不入画；左三完整背面头顶留白。19岁许新。")}],
            aesthetic_profile="period_idol")
        self.assertIn("AESTHETIC_ANCHOR_MISSING", [w["code"] for w in r["warnings"]])

    def test_scene_and_prop_downgrades(self):
        sc = check_batch([{"reference": "后屋夜间状态SC", "prompt": "空景，墙角堆满垃圾和霉斑。"}], aesthetic_profile="period_idol")
        self.assertIn("AESTHETIC_DOWNGRADE_WORD", [i["code"] for i in sc["issues"]])
        pr = check_batch([{"reference": "木箱状态PR", "prompt": "纯净单体静物，斑驳木箱，保养良好。"}], aesthetic_profile="period_idol")
        self.assertEqual("PASS", pr["status"])
        self.assertIn("AESTHETIC_SOFT_DOWNGRADE_REVIEW", [w["code"] for w in pr["warnings"]])


class TieredFigureAndWardrobeV290Tests(unittest.TestCase):
    LAYOUT = (
        "16:9 五视图：左侧三栏全身，左一正面与左二标准90度纯侧面自锁骨上方裁切，头部、下巴、胡须与颈部完全不入画；"
        "左三完整背面头顶留白；右侧上下两格头像。"
    )
    BUST = "胸型自然丰满。正面胸前衣片形成饱满弧面；90度侧面胸峰向前隆起。"

    def selected(self, *, reference="林青礼服CH", clothing="象牙白山羊绒修身针织衫", occasion="家宴", age=22):
        return dict(reference=reference, age=age, figure_profile="adult_glamour_female",
                    figure_profile_reason="导演按本剧人物卡选定的明艳成年女主状态", story_character_id="LQ",
                    wardrobe_occasion=occasion, wardrobe_signature=clothing,
                    prompt=self.LAYOUT + "22岁明艳女主，皮肤白皙通透，短发。" + self.BUST +
                    "沿用同一人的修长腿身比例，领口端庄。" + clothing)

    def test_classifies_adult_glamour_female_vs_protected_roles(self):
        self.assertEqual(
            "adult_glamour_female",
            classify_character_figure_tier("林澄春秋家宴态CH", self.LAYOUT + "22岁明艳女主。", age=22, figure_profile="adult_glamour_female", figure_profile_reason="导演选定"),
        )
        self.assertEqual(
            "protected_non_glamour",
            classify_character_figure_tier("温梨上学态CH", self.LAYOUT + "12岁清秀灵气少女。"),
        )
        self.assertEqual(
            "protected_non_glamour",
            classify_character_figure_tier("张婶热心邻里态CH", self.LAYOUT + "45岁爽利林场邻里大婶。"),
        )
        self.assertEqual(
            "protected_non_glamour",
            classify_character_figure_tier("王婆村口丑角态CH", self.LAYOUT + "乡村大妈，农村丑角泼辣爽利。"),
        )
        self.assertEqual(
            "protected_non_glamour",
            classify_character_figure_tier("温梨秋装进京清秀态CH", self.LAYOUT + "继承母版清秀灵气少女。", age="13岁"),
        )
        self.assertEqual(
            "male",
            classify_character_figure_tier("孟峻冬装态CH", self.LAYOUT + "25岁俊朗男主，肩宽腰窄。"),
        )

    def test_adult_glamour_female_full_pass_when_curves_modest_and_upgraded(self):
        prompt = (
            self.LAYOUT
            + "22岁明艳女主，皮肤白皙通透，微卷大波浪长发配珍珠发卡；高挑大长腿模特身材，"
            + "左一正面与左二90度侧面立体展现前凸后翘的饱满胸型、纤细收腰与圆润翘臀，领口端庄封闭不露沟；"
            + "正面胸省为前片留出容量，纯侧面前胸自然前凸。"
            + "象牙白山羊绒修身针织衫配浅丁香紫高腰垂感真丝过膝半裙与精致低跟短靴。"
        )
        res = check_batch([{**self.selected(reference="林澄春秋家宴态CH"), "prompt": prompt}])
        self.assertEqual("PASS", res["status"])
        self.assertEqual([], res["warnings"])

    def test_fullness_and_view_specific_geometry_are_independent(self):
        row = self.selected()
        fullness = "ADULT_FEMALE_BUST_FULLNESS_MISSING"
        views = "ADULT_FEMALE_BUST_VIEWS_MISSING"
        cases = [
            ("胸省配合收腰使整体胸腰臀曲线饱满。", {fullness, views}),
            ("饱满而自然的胸腰臀曲线，沙漏身材。", {fullness, views}),
            ("胸型饱满。正面衣纹细密，侧面裙褶垂直。", {views}),
            ("正面胸省留出容量，侧面胸峰向前隆起。", {fullness}),
            ("胸型丰满度不足。正面胸省留出容量，侧面胸峰向前隆起。", {fullness}),
            ("胸型丰满。正面胸片有弧度，侧面胸峰没有向前隆起。", {views}),
            ("“胸型丰满。正面胸片有弧面，侧面胸峰自然前凸。”", {fullness, views}),
            ("胸型明显丰盈。正面无省针织贴合前胸呈立体弧面；侧面胸峰有自然前伸量。", set()),
            ("上围体量充足。正面胸省留足容量；侧面上衣向外撑成胸部弧顶。", set()),
        ]
        for style in ("period_idol", "project"):
            for description, expected in cases:
                with self.subTest(style=style, description=description):
                    current = dict(row, prompt=row["prompt"].replace(self.BUST, description))
                    self.assertEqual(expected, {i["code"] for i in check_batch([current], aesthetic_profile=style)["issues"]})

    def test_unselected_states_need_no_bust_description(self):
        for age, profile in ((13, "minor"), (27, "general"), (62, "elder")):
            row = dict(reference="林青日常CH", age=age, figure_profile=profile,
                       prompt=self.LAYOUT + f"{age}岁林青，短发，自然体态，肤色干净，棉麻衬衫。")
            self.assertEqual("PASS", check_batch([row])["status"])
            row["prompt"] += "胸部明显丰盈。"
            self.assertIn("INAPPROPRIATE_GLAMOUR_BODY_TARGET", [i["code"] for i in check_batch([row])["issues"]])

    def test_director_selected_design_requires_repair_before_freeze(self):
        prompt = (
            self.LAYOUT
            + "22岁清秀女主，皮肤白皙通透，齐耳短发配发卡，身材纤细挺拔，"
            + "穿藏青粗灯芯绒宽大直筒裤、深炭灰夹克，脚穿老北京布鞋配白袜。"
        )
        res = check_batch([{**self.selected(reference="江蓉默认态CH", clothing="藏青粗灯芯绒宽大直筒裤"), "prompt": prompt}], aesthetic_profile="period_idol")
        self.assertEqual("FAIL", res["status"])
        codes = {w["code"] for w in res["issues"]}
        self.assertIn("ADULT_FEMALE_CURVE_PROPORTION_MISSING", codes)
        self.assertIn("WARDROBE_DESIGN_NEEDS_REPAIR", codes)

    def test_blocks_revealing_neckline_but_allows_negated_modesty(self):
        bad_prompt = (
            self.LAYOUT
            + "23岁明艳女主，皮肤白皙，大波浪长发，前凸后翘大长腿，身穿深V露乳沟真丝连衣裙。"
        )
        bad = check_batch([{"reference": "俞榆晚宴态CH", "prompt": bad_prompt}], aesthetic_profile="period_idol")
        self.assertEqual("FAIL", bad["status"])
        self.assertIn("REVEALING_NECKLINE_FORBIDDEN", [i["code"] for i in bad["issues"]])

    def test_blocks_glamour_body_on_minor_elder_or_rural_auntie(self):
        for ref, desc in (
            ("温梨上学态CH", "12岁清秀女孩，皮肤白皙，双麻花辫，前凸后翘超模大长腿，米白真丝衬衫。"),
            ("张婶邻里态CH", "46岁热心大娘，皮肤干净健康，低盘发，前凸后翘傲人上围，精纺细羊毛外套。"),
            ("王婆村口丑角态CH", "乡村大妈农村丑角，皮肤干净健康，盘发，模特身材大胸细腰，高支丝光棉褂。"),
        ):
            with self.subTest(ref=ref):
                res = check_batch([{"reference": ref, "prompt": self.LAYOUT + desc}])
                self.assertEqual("FAIL", res["status"])
                self.assertIn("INAPPROPRIATE_GLAMOUR_BODY_TARGET", [i["code"] for i in res["issues"]])

    def test_no_implicit_selection_and_unknown_or_conflicting_age_blocks(self):
        for age, prompt in [(30, "30岁普通女医生"), (None, "校花"), (24, "24岁明艳女主")]:
            self.assertEqual("general", classify_character_figure_tier("来客CH", prompt, age=age))
        for field in ({"age":None}, {"age":"17–18岁"}, {"age":16}, {"age":"无法判断"},
                      {"age_stage":"teen"}, {"age":43}, {"figure_profile_reason":""}, {"story_character_id":""}, {"story_character_id":"   "}):
            row = {**self.selected(), **field}
            for style in ("period_idol","project"):
                issues = check_batch([row], aesthetic_profile=style)["issues"]
                self.assertIn("FIGURE_SELECTION_CONFLICT", [v["code"] for v in issues])
        r=self.selected()
        r["prompt"]=r["prompt"].replace("22岁明艳女主", "16岁女学生")
        self.assertIn("FIGURE_SELECTION_CONFLICT", [v["code"] for v in check_batch([r])["issues"]])

    def test_unselected_minor_wrong_age_in_model_prompt_fails(self):
        row = dict(reference="温梨上学CH", age=13, age_stage="minor", prompt=self.LAYOUT + "本人23岁。")
        for style in ("project", "period_idol"):
            self.assertIn("CHARACTER_AGE_CONFLICT", [i["code"] for i in check_batch([row], aesthetic_profile=style)["issues"]])
        row["prompt"] = self.LAYOUT + "给23岁的姐姐看书。"
        self.assertEqual("PASS", check_batch([row])["status"])

    def test_model_must_receive_current_age_in_selected_state(self):
        row = self.selected()
        row["prompt"] = row["prompt"].replace("22岁明艳女主", "继承母版女主")
        row["prompt"] += "70岁奶奶在一旁等候。"
        self.assertIn("FIGURE_AGE_NOT_IN_PROMPT", [i["code"] for i in check_batch([row])["issues"]])
        row["prompt"] += "本人年龄：22 周岁。"
        self.assertEqual("PASS", check_batch([row])["status"])

    def test_relative_and_ordinary_clothing_do_not_select_or_protect_the_subject(self):
        row=self.selected()
        row["reference"] = "林青陪奶奶赴宴CH"
        row["prompt"] += "22岁女主替奶奶整理衣领，70岁奶奶在旁等候。"
        self.assertEqual("PASS",check_batch([row])["status"])
        ordinary=dict(reference="女医生CH",age=30,prompt="30岁女医生，穿高腰收省白大褂，利落修长。")
        self.assertEqual("PASS",check_batch([ordinary])["status"])
        ordinary["prompt"] += "前臂配袖绊，胸线立体丰盈。"
        self.assertEqual("FAIL",check_batch([ordinary],aesthetic_profile="project")["status"])

    def test_scope_and_coverage_of_wardrobe_continuity(self):
        daily=self.selected()
        other={**daily,"reference":"林青通勤CH","wardrobe_occasion":"通勤"}
        for batch in ([daily,other],[other,daily]):
            self.assertIn("CROSS_OCCASION_COSTUME_REPEAT",[x["code"] for x in check_batch(batch)["issues"]])
        other["wardrobe_continuity_reason"]="原稿该场赴宴后直接赶车，来不及换衣。"
        for batch in ([daily,other],[other,daily]):
            self.assertEqual("PASS",check_batch(batch)["status"])
        other=self.selected(reference="林青通勤CH", clothing="雾蓝精纺短夹克配高腰卡其裤",occasion="通勤")
        self.assertEqual("PASS",check_batch([daily,other])["status"])
        other["prompt"]=daily["prompt"]
        self.assertIn("WARDROBE_STATE_NOT_IN_PROMPT",[x["code"] for x in check_batch([daily,other])["issues"]])
        other.update(story_character_id="other",wardrobe_signature=daily["wardrobe_signature"])
        self.assertEqual("PASS",check_batch([daily,other])["status"])

    def test_unselected_character_two_used_states_need_outfits(self):
        first = dict(reference="许珍日常CH", story_character_id="CHAR1", age=31, prompt=self.LAYOUT)
        second = dict(first, reference="许珍家宴CH")
        self.assertIn("WARDROBE_STATE_NOT_IN_PROMPT", [i["code"] for i in check_batch([first, second])["issues"]])
        second.update(episodes=[])
        self.assertEqual("PASS", check_batch([first, second])["status"])

    def test_state_exception_only_relaxes_its_clothing_issue(self):
        r=self.selected(clothing="藏青林场防寒制服",occasion="雪天劳动")
        self.assertIn("WARDROBE_DESIGN_NEEDS_REPAIR",[x["code"] for x in check_batch([r], aesthetic_profile="period_idol")["issues"]])
        r["state_reason"]="导演觉得合适"
        self.assertEqual("FAIL",check_batch([r], aesthetic_profile="period_idol")["status"])
        r["state_reason"]="第2集风雪劳动必须穿这件岗位制服"
        self.assertEqual("PASS",check_batch([r], aesthetic_profile="period_idol")["status"])
        r["prompt"]=r["prompt"].replace("胸腰臀轮廓","体态").replace("修长腿身比例","比例")
        self.assertIn("ADULT_FEMALE_CURVE_PROPORTION_MISSING",[x["code"] for x in check_batch([r], aesthetic_profile="period_idol")["issues"]])

    def test_elder_and_rural_auntie_natural_body_with_upgraded_fabric_passes_cleanly(self):
        prompt = (
            self.LAYOUT
            + "46岁热心林场大娘，体态自然微丰腴敦实，皮肤干净健康，低盘发配素雅发夹，"
            + "身穿雾蓝精纺细羊毛混纺立领合身外套配米白高支丝光棉内搭，整洁体面。"
        )
        res = check_batch([{"reference": "张婶邻里态CH", "prompt": prompt}])
        self.assertEqual("PASS", res["status"])
        self.assertEqual([], res["warnings"])


if __name__ == "__main__":
    unittest.main()
