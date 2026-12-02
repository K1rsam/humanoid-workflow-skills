import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scene_context_review import inspect_scene_context


FIXED = "全程无BGM，无字幕。9:16竖屏，仿真人低饱和写实。"
GENERIC = FIXED + "沿现场门窗与灯具的光向取景。"


def card(scene, fragment, condition, shots, prefix=GENERIC, lock="以门为轴线参照。"):
    return "\n".join(["第1集", scene, f"片段{fragment}", condition, "老谢是@[老谢冬装CH]。",
                      "小林是@[小林常态CH]。", "柜室是@[柜室SC]。", "前缀：" + prefix,
                      "站位锁定：" + lock, *[f"镜头{i}：{v}" for i, v in enumerate(shots, 1)]])


class SceneContextReview(unittest.TestCase):
    def prepare(self, *, prefix=GENERIC, day_body="老谢把账本翻开。", night_body="小林低头。",
                common_setting=False):
        return "\n".join(card("1-1" if i % 2 == 0 or common_setting else "1-2", i+1,
                              "日 内" if i % 2 == 0 or common_setting else "夜 外",
                              [day_body if i % 2 == 0 else night_body], prefix=prefix) for i in range(22))

    def report(self, text, code):
        return [r for r in inspect_scene_context(text)["review_candidates"] if r["code"] == code]

    def test_repeated_variable_set_direction_nominates_contexts(self):
        text = self.prepare()
        evidences = self.report(text, "scene_prefix_context")
        self.assertEqual([r["count"] for r in evidences], [11, 11])
        self.assertEqual({r["scene"] for r in evidences}, {"1-1", "1-2"})
        for r in evidences:
            self.assertIn(r["cue"], text.splitlines()[r["line"]-1])

    def test_changed_member_invalidates_its_group_and_lists_all_affected_scenes(self):
        text = self.prepare()
        later = card("2-4", 1, "夜 外", ["小林找老谢对账。"]).replace("第1集", "第2集")
        full = text + "\n" + later
        old = {r["scene"]: r for r in self.report(full, "scene_prefix_context")}
        new = {r["scene"]: r for r in self.report(full.replace("对账", "追问"), "scene_prefix_context")}
        self.assertEqual(old["1-2"]["affected_episodes"], [1, 2])
        self.assertEqual(old["1-2"]["affected_scenes"], ["1-2", "2-4"])
        self.assertNotEqual(old["1-2"]["id"], new["1-2"]["id"])
        self.assertEqual(old["1-1"]["id"], new["1-1"]["id"])

    def test_shared_technical_header_and_bodies_with_concrete_lighting(self):
        for text in (self.prepare(prefix=FIXED), self.prepare(common_setting=True),
                     self.prepare(day_body="日光从高窗落到桌沿。", night_body="门前路灯灭了。")):
            self.assertFalse(self.report(text, "scene_prefix_context"))
        partial = self.prepare(day_body="窗光照在书页上。", night_body="小林望着门。")
        self.assertEqual([r["scene"] for r in self.report(partial, "scene_prefix_context")], ["1-2"])

    def test_continuations_inherit_same_scene_environment(self):
        def build(scene, condition, establishing):
            return [card(scene, i, condition,
                         [establishing if i == 1 else "小林问账目，老谢点头。"]) for i in range(1, 13)]
        day = build("1-1", "日 外", "老谢在斜阳下收好账本。")
        night = build("1-2", "夜 内", "小林说到一半，院门轻轻响了。")
        self.assertFalse(self.report("\n".join(day + night), "scene_prefix_context"))

    def test_short_work_does_not_trigger_a_season_audit(self):
        short = "\n".join(card("1-1" if i % 2 else "1-2", i, "日 内" if i % 2 else "夜 外",
                               ["小林望着老谢。"]) for i in range(1, 20))
        self.assertFalse(self.report(short, "scene_prefix_context"))

    def test_sound_and_light_in_dialogue_do_not_establish_the_visible_set(self):
        text = self.prepare(day_body="小林讲述：“那天阳光下有蝉鸣。”", night_body="老谢问：“路灯一直亮？”")
        self.assertEqual(len(self.report(text, "scene_prefix_context")), 2)

    def test_unplaced_two_person_moves_group_by_scene_with_exact_line(self):
        text = card("1-3", 1, "日 内", ["老谢与小林调换位置。", "老谢拦下小林，二人换位。"])
        one, = self.report(text, "interaction_space")
        self.assertEqual(one["count"], 2)
        self.assertEqual(len(one["shot_lines"]), 2)
        for cases in [
            ["老谢背对木门，小林靠在柜台旁。", "反打老谢，小林站起。"],
            ["老谢和小林交换位置。", "小林守在门外，老谢退后。"],
            ["反打老谢低头翻账。"],
            ["老谢和小林各自开口。"],
            ["小林对老谢说：“两人换位以后我才看清。”"],
        ]:
            self.assertFalse(self.report(card("1-3", 1, "日 内", cases), "interaction_space"), cases)

    def test_prior_exit_same_stage_supplies_relation(self):
        first = card("1-3", 1, "日 内", ["老谢等在柜台前，小林守在门外。"])
        next_card = card("1-3", 2, "日 内", ["反打老谢，小林按住书。"])
        self.assertFalse(self.report(first + "\n" + next_card, "interaction_space"))
        self.assertEqual(len(self.report(first + "\n" + next_card.replace("1-3", "1-4"), "interaction_space")), 1)

    def test_back_to_camera_visible_face_requires_same_person_and_angle(self):
        shot = lambda text: card("1-3", 1, "日 内", [text])
        positive = self.report(shot("老谢背对镜头，嘴角上扬。"), "backface_detail")
        self.assertEqual(positive[0]["cue"], "嘴角上扬")
        for line in ("老谢背对镜头，小林嘴角上扬。", "老谢背对镜头，转过脸嘴角上扬。",
                     "老谢背对镜头，镜中嘴角上扬。", "老谢背对镜头，看不见嘴角上扬。"):
            self.assertFalse(self.report(shot(line), "backface_detail"), line)


if __name__ == "__main__":
    unittest.main()
