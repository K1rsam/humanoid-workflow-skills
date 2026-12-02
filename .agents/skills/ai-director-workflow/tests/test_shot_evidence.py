import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from humanoid_prompt_quality import collect_v231_findings, inspect_shot_evidence, shot_seconds


def card(*shots, cast=("张平", "林禾"), scene="客栈长廊", tod="夜 内", lock="张平站在门内，林禾守在门外。",
         prefix="全程无BGM，无字幕。同期声保留现场远近。"):
    lines = ["第3集", "3-1", "片段2", tod, "片段正文："]
    lines.extend(f"{name}是@[{name}常态CH]。" for name in cast)
    lines.extend([f"{scene}是@[{scene}SC]。", "前缀：" + prefix, "站位锁定：" + lock])
    lines.extend(f"镜头{i}：{s}" for i, s in enumerate(shots, 1))
    return "\n".join(lines)


class ShotEvidenceTests(unittest.TestCase):
    def codes(self, doc):
        return [c["code"] for c in inspect_shot_evidence(doc)["review_candidates"]]

    def test_new_person_acting_in_other_set(self):
        prior = card("齐舟拿起算盘。", cast=("齐舟",), scene="当铺")
        segment = card("张平低眼。齐舟站在柜台后拨算盘。")
        doc = prior + "\n" + segment
        review, = inspect_shot_evidence(doc)["review_candidates"]
        self.assertEqual((review["code"], review["risk"]), ("visual_space", "high"))
        self.assertEqual(review["location"], "第3集/3-1/片段2/镜头1")
        self.assertEqual(review["shot_lines"], [review["line"]])
        self.assertIn(review["cue"], doc.splitlines()[review["line"] - 1])

    def test_compact_card_alone_can_compare_store_with_corridor(self):
        doc = card("张平望向鞋面。店里让人转不开身。齐舟站在柜台后，手心汗湿。")
        self.assertEqual(self.codes(doc), ["visual_space"])

    def test_spoken_report_or_photo_is_not_a_materialized_scene(self):
        prior = card("齐舟拿起算盘。", cast=("齐舟",), scene="当铺")
        for shot in ("张平低头说：“正午的阳光里，齐舟站在柜台旁。”", "张平握着照片。照片里齐舟站在柜台后。"):
            self.assertEqual(self.codes(prior + "\n" + card(shot)), [])

    def test_full_set_change_binds_insert_or_marks_foreign_scene_for_review(self):
        doc = card("闪回白天，镜头切到当铺@[当铺SC]，齐舟站在柜台后。")
        self.assertIn("visual_space", self.codes(doc))
        doc = doc.replace("前缀：", "齐舟是@[齐舟常态CH]。\n当铺是@[当铺SC]。\n前缀：")
        self.assertEqual(self.codes(doc), [])
        self.assertIn("visual_space", self.codes(card("正午的阳光从天井照下。")))

    def test_door_side_flip_real_crossing_and_simple_dialogue(self):
        self.assertEqual(self.codes(card("张平站在门外，由门缝往里看。")), ["blocking_continuity"])
        self.assertEqual(self.codes(card("张平跨出门槛，站在门外敲门。")), [])
        self.assertEqual(self.codes(card("张平扶住门框。林禾朝门内问：“早点回？”")), [])

    def test_physical_handoff_without_recipient_but_not_camera_direction(self):
        self.assertEqual(self.codes(card("张平把账本递过去。", lock="以木门为轴线参照。")), ["blocking_continuity"])
        self.assertEqual(self.codes(card("张平把账本递给林禾，林禾双手接过。")), [])
        self.assertEqual(self.codes(card("张平开口，镜头交给柜脚的裂纹。")), [])
        self.assertEqual(self.codes(card("林禾取出纸包@[药包PR]。", "张平接过纸包@[药包PR]。")), [])

    def test_declared_actor_changes_set_and_named_destination_is_missing(self):
        self.assertEqual(self.codes(card("张平起身收好账本，从客栈门框切到沈家门口，张平摸出家门钥匙。")), ["visual_space"])
        self.assertEqual(self.codes(card("林禾说：“等你回到沈家门口再来电话。”")), [])
        self.assertEqual(self.codes(card("张平看向林禾，切到林禾指尖压住的账本。")), [])
        self.assertEqual(self.codes(card("张平拎起夜视仪放进包里，镜头切到沈家门口。")), ["visual_space"])
        self.assertEqual(self.codes(card("再切夜视仪视角，纸窗外映出林禾轮廓；张平摘下仪器。")), [])

    def test_elapsed_time_within_shot_and_unobservable_group_summary(self):
        for shot in ("张平还盯着门缝。将近两个钟头过去，镇上最后一户才熄灯。",
                     "林禾追到巷口，一行人各自回家，个个生怕邻人认出。"):
            self.assertEqual(self.codes(card(shot)), ["visual_space"])
        for shot in ("两个钟头过去，张平在窗下露面。", "延时摄影里窗影移过柜台。两个小时过去，灯灭。",
                     "众人在巷口分散，林禾停在原地目送背影。"):
            self.assertEqual(self.codes(card(shot)), [])

    def test_last_shot_visibly_steps_onto_next_set(self):
        next_scene = card("张平扶着井沿。", scene="槐树废井边").replace("3-1", "3-2")
        for shot, expected in (("张平沿石路追来，一脚踩上槐树废井边的石沿。", ["visual_space"]),
                               ("张平从石路望向槐树废井边，停住。", [])):
            self.assertEqual(self.codes(card(shot) + "\n" + next_scene), expected)

    def test_bare_predicate_and_unique_local_short_name_are_locatable(self):
        from shot_evidence import has_spatial_anchor
        self.assertTrue(has_spatial_anchor("里间有人等，送信人站门外。", {"无名送信人"}))
        self.assertTrue(has_spatial_anchor("饭桌前晓禾摆筷。", {"沈晓禾", "陈芸"}))
        self.assertFalse(has_spatial_anchor("饭桌前晓禾摆筷。", {"沈晓禾", "陆晓禾"}))

    def test_adjacent_give_and_receive_can_span_one_reaction_without_prop_tags(self):
        self.assertEqual(self.codes(card("张平摸出纸包往前递过去。", "林禾双手托住纸包，待张平松手。")), [])
        self.assertEqual(self.codes(card("林禾把杯子递到老人身前。", "林禾轻声说：“慢点喝。”",
                                         "反打接过水杯的张平，他朝孩子点头。")), [])
        for next_shot in ("林禾接稳账本。", "张平自己捧住纸包。", "林禾没有接住纸包。"):
            self.assertIn("blocking_continuity", self.codes(card("张平把纸包递过去。", next_shot)))
        self.assertIn("blocking_continuity", self.codes(card("张平递过去纸包@[绿纸包PR]。",
                                                             "林禾接稳纸包@[红纸包PR]。")))
        self.assertIn("blocking_continuity", self.codes(card("张平把纸包递过去。",
                         "林禾把桌边的另一个纸包放回，轻声说：“小心。”", "林禾捧住纸包。")))

    def test_empty_axis_slogan_vs_usable_blocking(self):
        shot = "张平挡住林禾，林禾伸手拦车。"
        self.assertEqual(self.codes(card(shot, lock="以门槛为轴线参照。")), ["blocking_continuity"])
        self.assertEqual(self.codes(card(shot, lock="张平在门内，林禾站在门外。")), [])
        self.assertEqual(self.codes(card("张平要开口，林禾气口在断句处截住。")), [])

    def test_spatial_anchor_metric_requires_a_relationship_and_counts_missing_locks(self):
        def fragment(lock):
            return f"林禾是@[林禾常态CH]。\n站位锁定：{lock}"

        frags = [fragment("以门槛为轴线参照。"), fragment("轴线：画左、画右。"),
                 fragment("画左为，画右待定。"), fragment("门内母女望出来，跟班在外侧拦住来人。"),
                 fragment("林禾倚着树干。以土坡为轴线参照。"), fragment("画左木门、画右长桌。"), "镜头1：树叶摇动。"]
        stats = collect_v231_findings(frags)
        self.assertEqual(stats["axis_locks"], 6)
        self.assertEqual(stats["axis_covered"], 3)
        self.assertEqual(stats["axis_coverage_pct"], 42.9)

    def test_sound_can_be_implicit_in_action_and_play_across_cut(self):
        doc = card("林禾循声停步。")
        self.assertEqual(self.codes(doc), ["sync_sound"])
        self.assertEqual(inspect_shot_evidence(doc)["metrics"]["specific_sound_in_prefix"], 0)
        for sound in ("门后咔哒一声。", "草丛下一阵窸窣。", "钥匙落地。", "林禾说：“等等！”"):
            self.assertEqual(self.codes(card(sound, "张平循声转头。")), [])
        self.assertEqual(self.codes(card("张平循声回头。", prefix="门后传来敲门声。")), [])
        self.assertEqual(self.codes(card("林禾循声停步，声源不明。")), [])
        self.assertEqual(self.codes(card("两人望着杯口，张平问：“你也听见动静了？”")), [])

    def test_formal_direct_section_only_and_true_decimal_boundaries(self):
        doc = ("# 第13集｜场13-1｜片段13-1B\n【剧本核对区｜不参与抽卡】\n镜头1：张平闻声回头。\n"
               "【Seedance直接执行区｜整段复制】\n13-1B\n镜头1：张平循声回头。")
        review, = inspect_shot_evidence(doc)["review_candidates"]
        self.assertEqual((review["episode"], review["scene"], review["fragment"], review["line"]), (13, "13-1", 2, 6))
        self.assertEqual(shot_seconds("2.8", "9.8"), 7)
        self.assertGreater(shot_seconds("2.8", "9.801"), 7)
        self.assertLess(shot_seconds("2.8", "9.799"), 7)
