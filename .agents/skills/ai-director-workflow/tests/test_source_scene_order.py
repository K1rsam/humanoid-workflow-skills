from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import source_scene_order as gate
from text_batch_evidence import source_index


class SourceSceneOrderTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def source(self, text, scope=(51,), ext=".txt"):
        path = self.root / ("source" + ext)
        if ext == ".docx":
            w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            root = ET.Element(w + "document")
            body = ET.SubElement(root, w + "body")
            for row in text.splitlines():
                ET.SubElement(ET.SubElement(ET.SubElement(body, w + "p"), w + "r"), w + "t").text = row
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", ET.tostring(root, encoding="utf-8"))
        else:
            path.write_text(text, encoding="utf-8-sig")
        digest = sha256(path.read_bytes()).hexdigest()
        return gate.build_source_scene_order(path, digest, scope)

    @staticmethod
    def check(witness, storyboard, scope=(51,)):
        return gate.check_source_scene_order(witness, storyboard, witness["source_sha256"], scope)

    def test_real_ep51_headings_and_ghost_inserted_inside_first_scene(self):
        w = self.source("第051集　窗外那个人\n51-1 夜 外 木屋后窗\n"
                        "△切入里间。\n51-2 夜 内 作坊\n51-3 夜 内 客舍", ext=".docx")
        md = ("第51集\n51-1\n片段1\n0-4 秒：\n镜头1：窗外听声。\n片段2\n"
              "场景：里间、窗外\n镜头2：切里间。\n51-2\n51-3")
        self.assertEqual(self.check(w, md), [])
        self.assertIn("新增 51-4", self.check(w, md.replace("片段2", "51-4\n片段2"))[0])

    def test_compare_occurrences_in_source_order_even_if_not_numerical(self):
        w = self.source("第51集\n51-7日外\n51-2夜内\n51-7（回切）")
        good = "第51集\n51-7\n51-2\n51-7"
        self.assertEqual(self.check(w, good), [])
        for ids, detail in [("51-7\n51-2", "缺少 51-7"), ("51-7\n51-7\n51-2", "错序"),
                            ("51-7\n51-2\n51-2\n51-7", "重复 51-2"),
                            ("51-7\n51-8\n51-7", "缺少 51-2")]:
            with self.subTest(ids=ids):
                self.assertIn(detail, self.check(w, "第51集\n" + ids)[0])

    def test_local_scenes_spacing_format_and_author_suffix(self):
        w = self.source("# 第五十一集\n### 第三场　小院\n场景十二：卧房\n"
                        "**51 － 18B**\n51-21木屋后窗", ext=".md")
        expected = ["51-3", "51-12", "51-18B", "51-21"]
        self.assertEqual([s["id"] for s in w["episodes"][0]["scenes"]], expected)
        self.assertEqual(self.check(w, "第51集\n" + "\n".join(expected)), [])
        self.assertTrue(self.check(w, "第51集\n" + "\n".join(expected).replace("18B", "18")))

    def test_names_in_dialogue_images_cutbacks_or_shot_times_are_not_headers(self):
        sample = ('第51集\n51-1\n甲：“看第51-4页。”\n乙：“读一下\n51-9\n这个字。”\n'
                  '回切51-3。\n场景：木屋后窗、作坊里屋\n0.5 - 7.0 秒\n'
                  '镜头1：回到里屋，墙上印着51-5。\n51-2\n')
        w = self.source(sample)
        self.assertEqual(gate.storyboard_scene_order(sample), [(51, ["51-1", "51-2"])])
        self.assertEqual(self.check(w, sample), [])

    def test_check_only_selected_episodes_and_index_can_contain_more(self):
        sample = "第50集\n50-1\n第51集\n51-6\n51-2\n第52集\n52-1"
        w = self.source(sample, scope=(50, 51, 52))
        self.assertEqual(self.check(w, sample.replace("52-1", "52-7")), [])
        self.assertIn("集顺序", self.check(w, "第52集\n52-1", scope=(51, 52))[0])
        self.assertTrue(self.check(w, "第52集\n52-1\n第51集\n51-6\n51-2", scope=(51, 52)))
        with self.assertRaisesRegex(ValueError, "缺少"):
            self.source(sample, scope=(53,))

    def test_unmarked_source_is_distinguishable_and_not_assigned_fictional_source_scenes(self):
        w = self.source("甲：开门。\n时间：夜")
        self.assertEqual(w["episodes"][0]["scenes"], [])
        self.assertEqual(self.check(w, "第51集\n51-1\n51-2"), [])
        for board in ["第51集", "第51集\n51-2\n51-1", "第51集\n51-2\n51-2"]:
            self.assertTrue(self.check(w, board))
        with self.assertRaisesRegex(ValueError, "唯一"):
            self.source("甲：开门。", scope=(50, 51))

    def test_legacy_cards_and_explicit_cutbacks(self):
        w = self.source("51-1\n51-2\n51-1")
        headers = ["# 第51集｜场51-1｜片段51-1A", "# 第51集｜场51-1｜片段51-1B",
                   "# 第51集｜场51-2｜片段51-2A", "# 第51集｜场51-1｜片段51-1A"]
        blocks = "\n【剧本核对区｜不参与抽卡】\n甲：说的是51-9。\n【Seedance直接执行区】\n"
        self.assertEqual(self.check(w, blocks.join(headers)), [])

    def test_bad_fingerprint_and_damaged_witness_cannot_pass(self):
        w = self.source("51-1\n51-2")
        wrong = "a" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            gate.build_source_scene_order(self.root / "source.txt", wrong, [51])
        self.assertTrue(gate.check_source_scene_order(w, "51-1\n51-2", wrong, [51]))
        w["episodes"][0]["scenes"][1]["line"] = 1
        self.assertIn("源行", self.check(w, "51-1\n51-2")[0])

    def test_iso_date_and_source_anomalies_outside_selected_episode(self):
        text = ("1995-10-12\n第50集\n50-1\n甲：“未收住原文引号\n50-1-2\n"
                "第51集\n51-1木屋后窗\n甲：开门。\n51-2夜内\n第52集\n52-1-2")
        w = self.source(text)
        self.assertEqual(self.check(w, "第51集\n51-1\n51-2"), [])
        with self.assertRaisesRegex(ValueError, "多级场号|未闭合"):
            self.source(text, scope=None)
        with self.assertRaisesRegex(ValueError, "未闭合"):
            self.source("第51集\n51-1\n甲：“少了右引号\n51-2")
        self.assertEqual(self.source("第51集\n51-1\n甲：“少了右引号")["episodes"][0]["scenes"][0]["id"], "51-1")

    def test_standalone_verifier_requires_exact_scope_and_rejects_mixed_formats(self):
        text = "第51集\n51-1\n第52集\n52-1"
        w = self.source(text, scope=None)
        self.assertEqual([r["episode"] for r in w["episodes"]], [51, 52])
        path = self.root / "source.txt"
        self.assertEqual(gate.check_against_source(path, text), [])
        self.assertTrue(gate.check_against_source(path, text + "\n第53集\n53-1"))
        self.assertTrue(gate.check_against_source(path, text, scope=[51]))
        self.assertEqual(gate.check_against_source(path, "第51集\n51-1", scope=[51]), [])
        self.assertTrue(self.check(w, "第51集｜场51-1｜片段51-1A\n51-4"))
        self.assertTrue(self.check(w, "第51集｜场51-1｜片段51-1A\n第51集｜场51-1｜片段51-1A"))

    def test_author_index_and_final_gate_use_the_same_physical_source_headings(self):
        text = ("**第51集**\n甲：提前到门口。\n51-7木屋后窗\n甲：“号牌51-9。”\n"
                "第十二场　卧房\n△推门。\n51-7（回切）\n甲：回来。")
        w = self.source(text, ext=".md")
        indexed = source_index(self.root / "source.md", None)["episodes"][0]
        self.assertTrue(indexed["explicit"])
        self.assertEqual(indexed["scenes"][0]["first_content"], "甲：提前到门口。")
        original = [(s["id"], s["line"]) for s in w["episodes"][0]["scenes"]]
        self.assertEqual(original, [("51-7", 3), ("51-12", 5), ("51-7", 7)])
        self.assertEqual([(s["source_scene_id"], s["heading_line"]) for s in indexed["scenes"]], original)
        self.assertFalse(self.check(w, "\n".join(s["source_scene_id"] for s in indexed["scenes"])))


if __name__ == "__main__":
    unittest.main()
