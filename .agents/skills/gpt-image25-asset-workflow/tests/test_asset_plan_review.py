"""Triage is editorial and reversible; only specific unresolved observations need receipts."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_base_image_prompts import review_asset_plan, validate_asset_plan_review


def row(ref, direct, required=None, **fields):
    return {"reference": ref, "episodes": direct, "required_for_episodes": direct if required is None else required,
            "depends_on": [], "prompt": "素背景单物。", **fields}


def decision(item, excerpt, reason):
    return {"ids": [item["id"]], "witness": item["id"], "excerpt": excerpt, "reason": reason}


class AssetPlanTests(unittest.TestCase):
    def test_numerators_and_retention_are_distinct(self):
        queue = [row("旧屋SC", [], [2, 3]), row("旧屋夜SC", [2], depends_on=["旧屋SC"]),
                 row("旧屋晨SC", [3], depends_on=["旧屋SC"]), row("旧屋开关PR", [2]),
                 row("旧茶杯PR", [2]), row("新茶杯PR", [2]), row("青布鞋PR", [2])]
        storyboard = ("2-1\n场景：场景-旧屋夜\n镜头1：@[旧屋夜SC]。她摸墙上的开关@[旧屋开关PR]。"
                      "鞋@[青布鞋PR]已拎在手，桌上有旧茶杯@[旧茶杯PR]。\n"
                      "2-2\n场景：场景-旧屋夜\n镜头1：新茶杯@[新茶杯PR]放在桌沿。\n"
                      "2-3\n场景：场景-旧屋夜\n镜头1：他把新茶杯@[新茶杯PR]放到柜台。\n"
                      "3-1\n场景：场景-旧屋晨\n镜头1：@[旧屋晨SC]。")
        cast = {"action_bindings": [{"ref": "青布鞋PR", "kind": "visible", "shots": [{"beat": "另一只鞋拎在手上"}]}]}
        plan = review_asset_plan(queue, {"episodes": [2, 3]}, storyboard, cast=cast)
        stats = plan["frequency"]
        self.assertEqual((7, 7, 6, 1), (stats["planned"], stats["direct_le1"], stats["required_le1"], stats["direct_zero"]))
        self.assertIsNone(stats["actual_credits"])
        candidates = {r["reference"]: r for r in plan["reuse_candidates"]}
        self.assertEqual({"旧屋开关PR", "旧茶杯PR"}, set(candidates))
        self.assertEqual(["旧屋夜SC"], candidates["旧屋开关PR"]["alternatives"])
        self.assertEqual({"旧屋SC", "青布鞋PR", "新茶杯PR"}, {r["reference"] for r in plan["protected"]})
        decisions = [decision(candidates["旧茶杯PR"], "旧茶杯", "本场两只杯同桌，归属随人物分别交接。"),
                     decision(candidates["旧屋开关PR"], "摸墙上的开关", "墙角按钮要在近景够得着，维持独立参考。")]
        self.assertEqual(decisions, validate_asset_plan_review(plan, decisions))

    def test_casting_is_per_verified_identity_age_and_inherited_look(self):
        shared = {"figure_profile": "general", "figure_profile_reason": "沿用全剧生活写实。",
                  "age_stage": "unknown", "asset_kind": "character", "prompt": "图中主体为周婶。母亲穿洗软的劳动袄。"}
        queue = [
            row("周婶劳动装CH", [1], story_character_id="周婶", identity_id="周婶成年母版", **shared),
            row("周婶外出装CH", [2], story_character_id="周婶", identity_id="周婶成年母版",
                depends_on=["周婶劳动装CH"], **shared),
            row("小秋夜班装CH", [4], role_tier="female_lead", story_character_id="小秋",
                **{**shared, "prompt": "图中主体为小秋。编发，穿灰毛衣。"}),
            row("猎犬常态CH", [1], sub_type="animal", **shared),
            row("工人合板CH", [1], asset_kind="group"),
            row("女主的邻居CH", [3], role_tier="女主的邻居", **shared),
            row("夜班护工CH", [3], **{**shared, "prompt": "图中主体为护工。她照顾女主，身穿旧开衫。"}),
            row("裁缝CH", [1], age_stage="adult", asset_kind="character", figure_profile="general",
                figure_profile_reason="裁缝常年伏案，窄肩搭配不同于邻居的半高领工衣。")]
        config = {"episodes": [1, 2, 3, 4], "image_aesthetic_profile": "project"}
        original = copy.deepcopy(queue)
        plan = review_asset_plan(queue, config, "")
        self.assertEqual(queue, original)
        self.assertEqual(config["image_aesthetic_profile"], "project")
        self.assertEqual(["周婶", "小秋"], [r["person"] for r in plan["casting_reviews"]])
        first, second = plan["casting_reviews"]
        self.assertEqual(2, first["state_count"])
        self.assertEqual(5, plan["frequency"]["story_identities"])
        valid = [decision(first, "洗软的劳动袄", "原稿只写是母亲，劳动袄袖口洗软，保持这层生活身份。"),
                 decision(second, "穿灰毛衣", "年龄未交代，依原场夜班身份保留编发和灰毛衣。")]
        self.assertEqual(valid, validate_asset_plan_review(plan, valid))
        with self.assertRaises(ValueError):
            validate_asset_plan_review(plan, [])
        for note, excerpt in (("已确认", "洗软的劳动袄"), ("同意", "袄"), ("写实", "劳动袄"),
                              ("按年龄设计", "劳动袄"), ("年龄未明确，衣着朴素。", "邻居的衣袄")):
            with self.subTest(note=note, excerpt=excerpt), self.assertRaises(ValueError):
                validate_asset_plan_review(plan, [decision(first, excerpt, note), valid[1]])

    def test_cannot_group_unrelated_sets_and_quote_another_item(self):
        template = {"code": "existing_prop", "evidence": ["他握住那只茶杯"], "alternatives": ["青瓷杯PR"]}
        a = dict(template, id="a", scenes=["1-1"])
        b = dict(template, id="b", scenes=["1-2"])
        for field, value in (("scenes", ["1-2"]), ("alternatives", ["另一只杯PR"])):
            second = {**b, "scenes": a["scenes"], field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_asset_plan_review({"casting_reviews": [], "reuse_candidates": [a, second]},
                    [{**decision(a, "那只茶杯", "杯子归属不同，两人分别伸手。"), "ids": ["a", "b"]}])
        for excerpt, reason in (("杯", "这个杯子需要握持。"), ("那只茶杯", "同意"), ("另一只杯", "需要握持。")):
            with self.subTest(reason=reason, excerpt=excerpt), self.assertRaises(ValueError):
                validate_asset_plan_review({"casting_reviews": [], "reuse_candidates": [a]}, [decision(a, excerpt, reason)])

    def test_quote_and_declaration_are_not_an_actual_shot_use(self):
        queue = [row("书桌开关PR", [1]), row("阅览室SC", [1])]
        text = ("1-1\n场景：场景-阅览室\n开关是@[书桌开关PR]。\n镜头1：她念：“@[书桌开关PR]出了故障。”")
        plan = review_asset_plan(queue, {"episodes": [1]}, text)
        self.assertFalse(plan["reuse_candidates"])
        self.assertEqual(2, plan["frequency"]["shot_bound_zero"])
        self.assertEqual([], validate_asset_plan_review(plan, []))


if __name__ == "__main__":
    unittest.main()
