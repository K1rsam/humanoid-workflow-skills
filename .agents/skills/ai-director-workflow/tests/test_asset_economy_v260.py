"""The subject and beat must survive a V12 decision to omit a prop image."""
from pathlib import Path
import copy
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from source_asset_bindings import candidates, validate_action_bindings


SOURCE = """第1集
1-1 内 日 店里
△老板拿起茶杯压住报纸。
△老板扶眼镜。
△老板拉开窗帘。
"""
BOARD = """第1集
1-1
场景：场景-店里
人物：角色-老板常服
道具：道具-报纸原件
片段1
店里是@[店里SC]。
镜头1：老板@[老板常服CH]拿起茶杯压住报纸@[报纸原件PR]，报纸上的名字清晰。
镜头2：老板@[老板常服CH]扶眼镜。
镜头3：老板@[老板常服CH]拉开窗帘。
"""


def fact(line, term, beat, source_kind, ref=None):
    target = dict(scene="1-1", segment=1, shot=line-2, surface=term, beat=beat)
    action = dict(line=line, episode=1, source_scene="1-1", term=term, quote=SOURCE.splitlines()[line-1],
                  shots=[target], source_kind=source_kind)
    if ref:
        return dict(action, kind="visible", ref=ref)
    return dict(action, kind="inline", reason="普通杯子只用来压住报纸，无独立辨读要求。")


class AssetEconomyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "story.txt"
        self.source.write_text(SOURCE, encoding="utf8")
        self.actions = [fact(3, "茶杯", "拿起", "PR"), fact(3, "报纸", "压住", "PR", "报纸原件PR"),
                        fact(4, "眼镜", "扶", "detail", "老板常服CH"), fact(5, "窗帘", "拉开", "detail", "店里SC")]
        self.rows = [dict(reference=r, episodes=[1], prompt=p) for r, p in (
            ("店里SC", "店里窗上挂着窗帘。"), ("老板常服CH", "老板戴圆框眼镜。"), ("报纸原件PR", "报纸头版。"))]

    def check(self, board=BOARD, *, offline=False, v260=True):
        ledger = dict(action_bindings=self.actions, identities=[dict(id="老板", refs=["老板常服CH"])],
                      sources=[dict(id="老板", kind="visible", line=4)])
        return validate_action_bindings(ledger, board, self.rows, source_path=None if offline else self.source, v260=v260)

    def test_offline_and_source_replay(self):
        self.assertEqual(self.check(), self.check(offline=True))
        self.assertEqual((1, 2), (self.check()["inline"], self.check()["attached"]))
        self.assertEqual(candidates(SOURCE.splitlines(), {3: (1,1)}, v260=True)[3], {"茶杯": "PR", "报纸": "PR"})
        with self.assertRaises(ValueError):
            self.check(v260=False)
        self.actions.pop(0)
        with self.assertRaisesRegex(ValueError, "尚未判定"):
            self.check()

    def test_evidence_cannot_be_a_prop_tag_or_unacted(self):
        for bad in ("", "茶杯", "没能拿起茶杯", "未拿起茶杯", "说“拿起茶杯”", "拿起碗，茶杯", "听说要拿起茶杯"):
            with self.subTest(text=bad), self.assertRaisesRegex(ValueError, "可见物件"):
                self.check(BOARD.replace("拿起茶杯", bad))
        self.actions[0]["ref"] = "报纸原件PR"
        with self.assertRaisesRegex(ValueError, "不设 ref"):
            self.check()

    def test_no_fake_details_and_no_orphaned_props(self):
        with self.assertRaisesRegex(ValueError, "场头道具"):
            self.check(BOARD.replace("道具-报纸原件", "道具-报纸原件、道具-旧茶杯"))
        with self.assertRaisesRegex(ValueError, "所属人物"):
            self.check(BOARD.replace("老板@[老板常服CH]扶", "老板扶"))
        self.actions[1]["source_kind"] = "detail"
        with self.assertRaisesRegex(ValueError, "只并入"):
            self.check()
        self.actions[1]["source_kind"] = "PR"
        self.rows[0]["prompt"] = "店内有窗。"
        with self.assertRaisesRegex(ValueError, "设计遗漏"):
            self.check()

    def test_later_shot_triggers_promotion_but_another_object_does_not(self):
        for change in ("递给来客茶杯", "茶杯的缺口朝上", "特写茶杯", "茶杯被摔碎"):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "升级 PR"):
                self.check(BOARD + "片段2\n镜头1：" + change + "。\n", offline=True)
        self.check(BOARD + "片段2\n镜头1：特写另一只茶杯。\n")
        self.check(BOARD + "片段2\n镜头1：老板说“递给来客茶杯”。\n")
        self.check(BOARD.replace("镜头2：", "镜头2：面部特写中"))
        with self.assertRaisesRegex(ValueError, "升级 PR"):
            self.check(BOARD + "片段2\n镜头1：另一只茶杯没动，特写这只茶杯。\n")
        with self.assertRaisesRegex(ValueError, "升级 PR"):
            self.check(BOARD.replace("拿起茶杯", "拿起双喜茶杯"))

    def test_source_promotion_cannot_be_evaded_by_short_quote(self):
        self.actions[0]["quote"] = "拿起茶杯"
        self.actions[1]["quote"] = "压住报纸"
        self.source.write_text(SOURCE.replace("拿起茶杯", "拿起茶杯，茶杯的编号清晰"), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "原文有辨读"):
            self.check()

    def test_location_anchor_can_use_a_prop_without_asserting_an_action(self):
        self.rows.append(dict(reference="旧货车PR", episodes=[1]))
        board = BOARD.replace("道具-报纸原件", "道具-报纸原件、道具-旧货车").replace(
            "镜头1：", "站位锁定：货车@[旧货车PR]停在窗外。\n镜头1：")
        self.check(board)
        with self.assertRaisesRegex(ValueError, "同一画面分句"):
            self.check(board.replace("拿起茶杯", "").replace("窗外。", "窗外。老板拿起茶杯。"))

    def test_repeated_scene_has_distinct_inventory_and_shot_coordinates(self):
        board = BOARD.replace("1-1\n", "1-1\n道具：无\n片段1\n镜头1：店里无人。\n1-1\n")
        with self.assertRaisesRegex(ValueError, "同一画面分句"):
            self.check(board)
        for row in self.actions:
            row["shots"][0]["occurrence"] = 2
        self.check(board)

    def test_cross_scene_continuity_key(self):
        second = copy.deepcopy(self.actions[0])
        second.update(kind="visible", ref="茶杯裂痕PR", object_id="cup")
        second["shots"][0].update(scene="1-2", relocation_reason="拆出柜台细节")
        self.actions[0].update(object_id="cup")
        self.actions.append(second)
        self.rows.append(dict(reference="茶杯裂痕PR", episodes=[1]))
        with self.assertRaisesRegex(ValueError, "跨场"):
            self.check(BOARD + "1-2\n道具：道具-茶杯裂痕\n片段1\n镜头1：拿起茶杯@[茶杯裂痕PR]。\n")
