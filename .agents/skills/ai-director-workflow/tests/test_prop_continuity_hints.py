from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prop_continuity_hints import prop_continuity_hints
from shot_evidence import cards_in


KEY = "后库铜钥匙PR"
KEY_CUE = "阿禾@[阿禾棉袄CH]拿起铜钥匙@[" + KEY + "]。"
PAPER = "结账文书PR"


def scene(n, catalog, *segments, lock=""):
    lines = [f"1-{n}", "场景：场景-店堂日", "人物：角色-阿禾棉袄、角色-阿青常服",
             "道具：" + ("、".join("道具-" + ref[:-2] for ref in catalog) or "无")]
    for i, shots in enumerate(segments, 1):
        lines.extend([f"片段{i}", "时长：12秒", "日 内", "片段正文：",
                      "阿禾是@[阿禾棉袄CH]。", "阿青是@[阿青草帽CH]。", "店堂是@[店堂日SC]。"])
        if lock:
            lines.append("站位锁定：" + lock)
        lines.extend(f"镜头{j}：{body}" for j, body in enumerate(shots, 1))
    return "\n".join(lines)


def hints(*scenes):
    doc = "\n".join(["第1集", *scenes])
    return prop_continuity_hints(cards_in(doc), doc)


class PropContinuityTests(unittest.TestCase):
    def test_one_characters_photo_does_not_cover_the_others_in_the_same_shot(self):
        catalog = ["阿禾旧照片PR", "阿青新照片PR"]
        known = "阿禾@[阿禾棉袄CH]拿起照片@[阿禾旧照片PR]。"
        other = "阿青@[阿青草帽CH]举起照片。"
        for take in (known + other, other + known):
            row, = hints(scene(1, catalog, [take]))
            self.assertEqual(row["reference"], "阿青新照片PR")
        self.assertEqual(hints(scene(1, catalog, [known + other.replace("照片。", "照片@[阿青新照片PR]。")])), [])
        self.assertEqual(hints(scene(1, catalog, [known + "阿禾@[阿禾棉袄CH]举起照片。"])), [])

    def test_scene_catalog_does_not_replace_shot_tag(self):
        row, = hints(scene(1, [KEY], ["阿禾@[阿禾棉袄CH]握住钥匙。"]))
        self.assertEqual((row["reference"], row["location"]), (KEY, "第1集/1-1/片段1/镜头1"))
        self.assertIsNone(row["previous_line"])
        self.assertEqual(hints(scene(1, [KEY], [KEY_CUE])), [])

    def test_short_surface_on_general_ref_follows_real_holder_over_scene_or_segment(self):
        bound = "阿禾@[阿禾棉袄CH]拿出借据@[" + PAPER + "]。"
        carry = "阿禾@[阿禾棉袄CH]转到灯下，把借据对折两回。"
        for sample in [
            (scene(1, [PAPER], [bound], [carry]),),
            (scene(1, [PAPER], [bound]), scene(2, [], [carry])),
        ]:
            with self.subTest(sample=sample):
                row, = hints(*sample)
                self.assertEqual(row["reference"], PAPER)
                self.assertLess(row["previous_line"], row["line"])
                self.assertIn("对折", row["evidence"])

    def test_bound_other_copy_or_other_person_does_not_take_key(self):
        first = scene(1, [KEY], [KEY_CUE])
        for body in ["阿青@[阿青草帽CH]拿起自己的钥匙。", "阿禾@[阿禾棉袄CH]握住另一把钥匙。",
                     "阿青@[阿青草帽CH]拿起钥匙@[楼梯间钥匙PR]。", "有人握住钥匙。"]:
            with self.subTest(body=body):
                self.assertEqual(hints(first, scene(2, [], [body])), [])
        self.assertEqual(hints(scene(1, ["阿青的铜钥匙PR"], ["阿禾@[阿禾棉袄CH]拿起自己的钥匙。"])), [])
        self.assertEqual(hints(scene(1, [KEY, "门房钥匙PR"], ["阿禾@[阿禾棉袄CH]拿起钥匙。"])), [])

    def test_dialogue_phone_number_hidden_and_negative_are_not_visible_props(self):
        first = scene(1, [KEY, "柜台手机PR"], [KEY_CUE])
        for body in ["阿禾问：“你拿起钥匙了吗？”", "阿禾只是提到拿起钥匙。",
                     "阿禾没有拿起钥匙。", "阿禾摸了摸藏钥匙的口袋。",
                     "阿禾本想掏出钥匙，却只朝门边看一眼。", "阿青看她拿稳手机后才开口。",
                     "阿禾拿起手机号抄录单。", "阿禾握住钥匙孔边的松木板。"]:
            with self.subTest(body=body):
                self.assertEqual(hints(first, scene(2, [KEY, "柜台手机PR"], [body])), [])

    def test_visible_storage_expires_the_carried_identity(self):
        first = scene(1, [KEY], [KEY_CUE + "阿禾把钥匙收进口袋。"])
        self.assertEqual(hints(first, scene(2, [], ["阿禾@[阿禾棉袄CH]握住钥匙。"])), [])
        stored_now = "阿禾@[阿禾棉袄CH]把钥匙塞进衣袋。"
        row, = hints(scene(1, [KEY], [KEY_CUE], [stored_now]), scene(2, [], [stored_now]))
        self.assertEqual((row["reference"], row["scene"], row["fragment"]), (KEY, "1-1", 2))

    def test_visible_recipient_must_actually_take_this_item(self):
        offer = "阿禾@[阿禾棉袄CH]把钥匙@[" + KEY + "]递给阿青@[阿青草帽CH]。"
        later = scene(2, [], ["阿青@[阿青草帽CH]握住钥匙。"])
        row, = hints(scene(1, [KEY], [offer + "阿青@[阿青草帽CH]伸手接稳。"]), later)
        self.assertEqual((row["scene"], row["reference"]), ("1-2", KEY))
        for answer in ["", "阿青没有接。", "阿青接稳了茶杯。"]:
            self.assertEqual(hints(scene(1, [KEY], [offer + answer]), later), [])

    def test_new_time_or_unrelated_scenes_end_the_candidate(self):
        first = scene(1, [KEY], [KEY_CUE])
        operation = "阿禾@[阿禾棉袄CH]握住钥匙。"
        self.assertEqual(hints(first, scene(2, [], [operation], lock="次日清晨来到车站。")), [])
        self.assertEqual(hints(first, scene(2, [], ["阿青看向雨棚。"]), scene(3, [], [operation])), [])
        self.assertEqual(hints(scene(1, [], ["阿禾拿起茶杯。"])), [])


if __name__ == "__main__":
    unittest.main()
