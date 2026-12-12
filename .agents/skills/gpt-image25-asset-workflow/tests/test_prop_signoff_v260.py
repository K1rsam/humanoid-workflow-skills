"""One-shot objects remain reviewable until the director has made a choice."""
from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asset_plan_review import review_asset_plan, validate_asset_plan_review


def task(ref, **kwargs):
    return dict(reference=ref, episodes=[1], required_for_episodes=[1], prompt="单物居中。", **kwargs)


def retain(row, reason="同桌两只杯子需区分杯口纹路，按物主认领。"):
    return {"ids":[row["id"]], "witness":row["id"], "excerpt":row["evidence"][0], "reason":reason}


class PropSignoff(unittest.TestCase):
    def test_opens_ordinary_prop_without_an_existing_alternative(self):
        queue = [task("碧色茶杯PR"), task("收据原件PR"), task("老店SC")]
        storyboard = ("1-1\n场景：场景-老店\n片段1\n镜头1：老板用茶杯@[碧色茶杯PR]压住收据@[收据原件PR]。"
                      "下沿字迹清晰。\n")
        original = copy.deepcopy(queue)
        self.assertEqual([], review_asset_plan(queue, {}, storyboard)["reuse_candidates"])
        plan = review_asset_plan(queue, {}, storyboard, v260=True)
        self.assertEqual(queue, original)
        self.assertEqual(plan["prop_economy"]["summary"]["singleton"], 2)
        self.assertEqual([v["reference"] for v in plan["protected"]], ["收据原件PR"])
        [item] = plan["reuse_candidates"]
        self.assertEqual(item["reference"], "碧色茶杯PR")
        self.assertEqual(item["recommendation"], "inline")
        self.assertEqual(item["alternatives"], [])
        with self.assertRaisesRegex(ValueError, "尚有待复核"):
            validate_asset_plan_review(plan, [])
        choice = [retain(item)]
        self.assertEqual(validate_asset_plan_review(plan, choice), choice)
        for bad in ("动作中拿起", item["reason"]):
            with self.assertRaisesRegex(ValueError, "单镜独立道具"):
                validate_asset_plan_review(plan, [retain(item, bad)])
        for moved in (storyboard.replace("片段1", "片段2"), storyboard.replace("压住", "轻敲")):
            changed = review_asset_plan(queue, {}, moved, v260=True)
            with self.assertRaisesRegex(ValueError, "过期"):
                validate_asset_plan_review(changed, choice)
        queue[0]["prompt"] = "杯口青花纹。"
        with self.assertRaisesRegex(ValueError, "过期"):
            validate_asset_plan_review(review_asset_plan(queue, {}, storyboard, v260=True), choice)

    def test_retained_items_require_individual_decisions(self):
        queue = [task("铜制模具PR"), task("方形摆件PR"), task("旧照PR",depends_on=["合照原版PR"]), task("合照原版PR")]
        storyboard = ("1-1\n片段1\n镜头1：老板挪了模具@[铜制模具PR]，伙计取下摆件@[方形摆件PR]。"
                      "桌上旧照@[旧照PR]不动。\n")
        plan = review_asset_plan(queue, {}, storyboard, v260=True)
        self.assertEqual(plan["prop_economy"]["summary"]["singleton"], 2)
        first, second = plan["reuse_candidates"]
        with self.assertRaisesRegex(ValueError,"复用了同一句"):
            validate_asset_plan_review(plan, [retain(first), retain(second)])
        groups = retain(first)
        groups["ids"].append(second["id"])
        with self.assertRaisesRegex(ValueError,"逐件"):
            validate_asset_plan_review(plan, [groups])
        validate_asset_plan_review(plan, [retain(first, "模具左侧标记是伏笔。"), retain(second, "摆件尺寸关系到后面能否装入木盒。")])

    def test_multishot_sharing_comparison_survives(self):
        queue = [task("旧茶杯PR"), task("新茶杯PR")]
        text = ("1-1\n片段1\n镜头1：他取走旧茶杯@[旧茶杯PR]。\n镜头2：他放下旧茶杯@[旧茶杯PR]。\n"
                "1-2\n片段1\n镜头1：他取走新茶杯@[新茶杯PR]。\n镜头2：他放下新茶杯@[新茶杯PR]。\n")
        current = review_asset_plan(queue, {}, text, v260=True)
        self.assertEqual(current["reuse_candidates"], review_asset_plan(queue, {}, text)["reuse_candidates"])
        self.assertEqual(len(current["reuse_candidates"]), 2)
