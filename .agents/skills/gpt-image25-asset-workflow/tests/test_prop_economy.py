"""Read-only V12 shot inventory, including non-cost-bearing cue mentions."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prop_economy import prop_economy


def row(ref, *parents):
    return {"reference": ref, "depends_on": list(parents)}


def inventory(tags, board, cast=None):
    queue = [row(t) if isinstance(t, str) else t for t in tags]
    before = copy.deepcopy((queue, cast))
    result = prop_economy(queue, board, cast)
    assert (queue, cast) == before
    json.dumps(result)
    return result["summary"], {i["reference"]: i for i in result["items"]}


class PropEconomyTests(unittest.TestCase):
    def test_count_per_physical_shot_and_scene_occurrence(self):
        board = """1-1
道具：道具-抹布、道具-竹筷
竹筷是@[竹筷PR]。
片段1
镜头1：拿起抹布@[抹布PR]，仔细叠好抹布@[抹布PR]。
镜头2：她说：“竹筷@[竹筷PR]呢？”墙上写着【@[茶杯PR]】。
1-1
片段1
镜头1：收好抹布@[抹布PR]。
镜头2：她用茶杯@[茶杯PR]压住纸角。
"""
        summary, props = inventory(["抹布PR", "竹筷PR", "茶杯PR"], board)
        self.assertEqual((3, 2, 1, 1), tuple(summary[k] for k in ("total", "direct", "one_shot", "singleton")))
        self.assertEqual(props["抹布PR"]["coordinates"][1],
                         {"scene": "1-1", "occurrence": 2, "segment": 1, "shot": 1})
        self.assertEqual(props["抹布PR"]["action"], "independent")
        self.assertEqual(props["竹筷PR"]["action"], "review")
        self.assertEqual(props["茶杯PR"]["action"], "inline")

    def test_parent_child_and_cross_kind_dependencies_protected(self):
        summary, props = inventory(["蓝手帕PR", row("旧手帕PR", "蓝手帕PR"),
                                    "水壶PR", row("厨房SC", "水壶PR")],
                                   "1-1\n镜头1：她拿起蓝手帕@[蓝手帕PR]、旧手帕@[旧手帕PR]和水壶@[水壶PR]。")
        self.assertEqual(summary["one_shot"], 3)
        self.assertEqual(summary["singleton"], 0)
        self.assertTrue(all(i["dependencies"] and i["action"] == "independent" for i in props.values()))

    def test_recognizable_motif_overrides_ordinary_use(self):
        _, props = inventory(["双喜暖水瓶PR", "刻名茶杯PR", "茶杯PR"],
                             "1-1\n镜头1：挪动暖水瓶@[双喜暖水瓶PR]。\n"
                             "镜头2：拿起茶杯@[刻名茶杯PR]。\n镜头3：她拿起茶杯@[茶杯PR]。")
        self.assertEqual(props["茶杯PR"]["action"], "inline")
        self.assertEqual(props["双喜暖水瓶PR"]["action"], "independent")
        self.assertEqual(props["刻名茶杯PR"]["action"], "independent")

    def test_critical_letters_readings_state_and_physical_results(self):
        texts = ["读清数字", "交给客人", "递到他面前", "摔碎在地", "滑落桌面", "绊倒行人", "打翻茶水"]
        for beat in texts:
            with self.subTest(beat=beat):
                _, props = inventory(["杯子PR"], "2-1\n镜头1：她把杯子@[杯子PR]" + beat + "。")
                self.assertEqual(props["杯子PR"]["action"], "independent")
        _, props = inventory(["旧报纸PR", "红茶杯PR", "上限刻痕PR", "竹筷PR", "信封PR"], """2-1
镜头1：她拿起旧报纸@[旧报纸PR]，纸面原字为【通知】，以红茶杯@[红茶杯PR]压住纸角。
镜头2：水位到上限刻痕@[上限刻痕PR]。特写竹筷，切至持竹筷@[竹筷PR]的手。
镜头3：她拿起信封@[信封PR]。
""", {"action_bindings": [{"kind": "visible", "ref": "信封PR", "shots": [{"beat": "交接"}]}]})
        self.assertEqual(props["红茶杯PR"]["action"], "inline")
        self.assertEqual(props["旧报纸PR"]["action"], "independent")
        for ref in ("上限刻痕PR", "竹筷PR", "信封PR"):
            self.assertEqual(props[ref]["action"], "independent")

    def test_only_unambiguous_setting_and_person_can_absorb_detail(self):
        board = """3-1
场景：场景-屋内、场景-屋外
片段1
镜头1：她看向木椅@[木椅PR]。
片段2
屋内是@[屋内SC]。
镜头1：他@[兄长CH]托稳眼镜@[黑眼镜PR]，她@[母亲CH]摘下老花镜@[老花镜PR]。
镜头2：门帘@[门帘PR]摆动。
镜头3：他@[兄长CH]和她@[母亲CH]都扶眼镜@[旧眼镜PR]。
"""
        _, props = inventory(["木椅PR", "黑眼镜PR", "老花镜PR", "门帘PR", "旧眼镜PR",
                              "屋内SC", "屋外SC", "兄长CH", "母亲CH"], board)
        self.assertEqual(props["门帘PR"]["alternatives"], ["屋内SC"])
        self.assertEqual(props["门帘PR"]["action"], "scene")
        self.assertEqual(props["黑眼镜PR"]["alternatives"], ["兄长CH"])
        self.assertEqual(props["黑眼镜PR"]["action"], "wardrobe")
        for ref in ("木椅PR", "老花镜PR", "旧眼镜PR"):
            self.assertEqual(props[ref]["action"], "review")
            self.assertFalse(props[ref]["alternatives"])

    def test_reuse_excludes_concurrent_items_and_distinct_owners(self):
        board = """2-1
场景：场景-饭厅
镜头1：她捧茶杯@[姐姐茶杯PR]。
镜头2：她拿起茶杯@[姐姐茶杯PR]，桌上有茶杯@[桌边茶杯PR]。
镜头3：弟弟拿茶杯@[弟弟茶杯PR]。
镜头4：她拿起茶杯@[姐姐旧茶杯PR]。
"""
        _, props = inventory(["饭厅SC", "姐姐茶杯PR", "桌边茶杯PR", "弟弟茶杯PR", "姐姐旧茶杯PR"],
                             board, {"identities": [{"id": "姐姐"}, {"id": "弟弟"}]})
        self.assertEqual(props["桌边茶杯PR"]["action"], "inline")
        self.assertEqual(props["弟弟茶杯PR"]["action"], "inline")
        self.assertEqual(props["姐姐旧茶杯PR"]["action"], "reuse")
        self.assertEqual(props["姐姐旧茶杯PR"]["alternatives"], ["姐姐茶杯PR"])


if __name__ == "__main__":
    unittest.main()
