import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.sax.saxutils import escape
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cast_coverage import validate_cast_coverage


class CastCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "正本.txt"
        self.source.write_text("第1集\n1-1 门外\n人物：夏行、路简\n夏行：慢点。\n△路简推门，夏行进屋。\n第2集\n2-1\n小周：喂。\n", encoding="utf8")
        self.story = ("第1集\n1-1\n人物：角色-夏行冬衣、角色-路简常服\n片段1\n夏行是@[夏行冬衣CH]。\n"
                      "路简是@[路简常服CH]。\n前缀：全程无BGM，无字幕。\n镜头1：路简@[路简常服CH]推门。\n"
                      "镜头2：嫂子@[夏行冬衣CH]答应，低声说：“路简，慢点。”\n片段2\n"
                      "嫂子是@[夏行冬衣CH]。\n前缀：全程无BGM，无字幕。\n镜头1：嫂子@[夏行冬衣CH]把门关上。")
        self.queue = [{"reference": s} for s in ("夏行冬衣CH", "路简常服CH")]
        self.ledger = {"schema": "humanoid-cast/v1",
                       "identities": [{"id":"x", "aliases":["夏行","嫂子"], "refs":["夏行冬衣CH"]},
                                      {"id":"l", "aliases":["路简"], "refs":["路简常服CH"]}],
                       "sources": [{"id":"x","line":4,"quote":"夏行：慢点。","kind":"visible"},
                                   {"id":"l","line":5,"quote":"路简推门","kind":"visible"}],
                       "cards":[{"scene":"1-1","segment":1,"shot_count":2,
                                 "cast":[{"id":"l","ref":"路简常服CH","shots":[1],"lines":[5]},
                                         {"id":"x","ref":"夏行冬衣CH","shots":[2],"lines":[4]}]},
                                {"scene":"1-1","segment":2,"shot_count":1,
                                 "cast":[{"id":"x","ref":"夏行冬衣CH","shots":[1],"lines":[4]}]}]}

    def validate(self):
        sha = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.ledger["source_sha256"] = sha
        return validate_cast_coverage(self.ledger, self.story, self.queue, sha, source_path=self.source)

    def test_reentry_alias_and_episode_scope(self):
        self.assertEqual(self.validate()["shots"], 3)

    def test_current_queue_requires_exact_identity_and_resolvable_parent(self):
        self.validate()
        def check():
            return validate_cast_coverage(self.ledger, self.story, self.queue, self.ledger["source_sha256"],
                                          strict_parents=True)
        self.queue[0].update(story_character_id="l")
        with self.assertRaisesRegex(ValueError, "与出镜台账冲突"):
            check()
        self.queue[0].update(story_character_id="x", depends_on=["夏行母版CH"])
        with self.assertRaisesRegex(ValueError, "缺少父图任务"):
            check()
        self.queue[0].update(depends_on=[], parent_asset_id="other")
        self.queue[1].update(asset_id="other")
        with self.assertRaisesRegex(ValueError, "属于其他故事人物"):
            check()
        # Historical manifests use the original, less strict verification contract.
        validate_cast_coverage(self.ledger, self.story, self.queue, self.ledger["source_sha256"],
                               check_parent_identities=True)
        self.queue[0].update(parent_asset_id="master")
        self.queue.append(dict(reference="夏行母版CH", asset_id="master", story_character_id="x"))
        self.assertEqual(check()["shots"], 3)

    def test_docx_uses_locked_bytes_and_exact_extracted_lines(self):
        lines = self.source.read_text(encoding="utf8").splitlines()
        self.source = self.source.with_suffix(".docx")
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        xml += "".join(f"<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>" for line in lines) + "</w:body></w:document>"
        with ZipFile(self.source, "w") as z:
            z.writestr("word/document.xml", xml)
        self.assertEqual(self.validate()["source_appearances"], 2)
        self.ledger["sources"][0]["quote"] = "没有出现"
        with self.assertRaisesRegex(ValueError, "摘录"): self.validate()

    def test_edited_prefix_and_shot_do_not_define_expected_cast(self):
        self.story = self.story.replace("路简是@[路简常服CH]。\n","").replace("路简@[路简常服CH]推门","他推门")
        with self.assertRaisesRegex(ValueError, "段首"): self.validate()

    def test_prefix_shot_one_or_quoted_at_cannot_cover_shot_two(self):
        self.story = self.story.replace("嫂子@[夏行冬衣CH]答应", "嫂子答应").replace("慢点。”", "慢点。@[夏行冬衣CH]”")
        with self.assertRaisesRegex(ValueError, "镜2 镜内 CH"): self.validate()

    def test_self_consistent_ledger_and_md_still_flag_naked_actor(self):
        self.ledger["cards"][1]["cast"] = []
        self.story = self.story.replace("嫂子是@[夏行冬衣CH]。\n","").replace("嫂子@[夏行冬衣CH]把门关上","嫂子把门关上")
        with self.assertRaisesRegex(ValueError, "镜1「嫂子」"): self.validate()

    def test_picture_can_require_identity_mention_in_dialogue_does_not(self):
        self.story = self.story.replace("把门关上。", "举起照片，照片里的路简望着镜头。")
        with self.assertRaisesRegex(ValueError, "路简"): self.validate()

    def test_new_named_minor_and_repeated_trade_discovered_from_source(self):
        for line, expected in [("阿蒙：小河哥，你来了。","阿蒙"),
                               ("△莫青家的小儿子阿蒙推门递出书单。","阿蒙"),
                               ("△收发员递过登记簿。","收发员")]:
            with self.subTest(line=line):
                self.source.write_text(self.source.read_text(encoding="utf8").split("第2集")[0]+line,encoding="utf8")
                with self.assertRaisesRegex(ValueError, expected): self.validate()
                text=self.source.read_text(encoding="utf8");self.source.write_text(text[:-len(line)],encoding="utf8")

    def test_missing_scene_catalog_and_queue_each_fail(self):
        story = self.story
        self.story=self.story.replace("角色-夏行冬衣、","")
        with self.assertRaisesRegex(ValueError,"场头"): self.validate()
        self.story=story
        self.queue.pop()
        with self.assertRaisesRegex(ValueError,"生图任务"): self.validate()

    def test_offscreen_reaction_and_mentioned_relative_use_source_not_a_face(self):
        self.ledger["identities"].append({"id":"father","aliases":["莫青"],"refs":[]})
        with self.source.open("r+",encoding="utf8") as f:
            text=f.read().replace("第2集","莫青（电话画外）：快回来。\n第2集"); f.seek(0);f.write(text)
        self.ledger["sources"].append({"id":"father","line":6,"quote":"莫青（电话画外）","kind":"voice","reason":"只有电话声"})
        self.story=self.story.replace("把门关上。","把门关上，莫青的声音从手机传来。")
        self.ledger["cards"][1]["nonvisual"]=[{"id":"father","kind":"voice","reason":"镜头只见接电话的嫂子","shots":[1]}]
        self.assertEqual(self.validate()["identities"],3)

    def test_same_spoken_name_distinct_people_need_source_disambiguation(self):
        self.ledger["identities"][0]["aliases"].append("师傅")
        self.ledger["identities"][1]["aliases"].append("师傅")
        with self.assertRaisesRegex(ValueError, "distinguish"): self.validate()
        self.ledger["identities"][0]["distinguish"]="女裁缝夏行"
        self.ledger["identities"][1]["distinguish"]="司机路简"
        self.validate()

    def test_explicit_exceptions_keep_nonperson_colon_out_of_cast(self):
        self.source.write_text(self.source.read_text(encoding="utf8").replace("第2集", "制作附记：背景只留风声。\n第2集"),encoding="utf8")
        self.ledger["nonperson_labels"]=[{"line":6,"label":"制作附记","reason":"制片人员对环境声的批注"}]
        self.validate()

    def test_unrelated_quote_and_cross_scene_are_not_source_evidence(self):
        self.ledger["sources"][1]["quote"]="夏行进屋"
        with self.assertRaisesRegex(ValueError, "先行词"): self.validate()
        self.ledger["sources"][1]["quote"]="路简推门"
        self.story=self.story.replace("1-1\n人物", "1-2\n人物")
        for c in self.ledger["cards"]: c["scene"]="1-2"
        with self.assertRaisesRegex(ValueError, "跨源场"): self.validate()

    def test_group_member_may_have_one_identified_reverse_but_not_two_independent_segments(self):
        self.ledger["identities"][0].update(refs=["街坊合板CH"],member="左起第一人")
        self.queue[0]["reference"]="街坊合板CH"
        self.story=self.story.replace("角色-夏行冬衣","角色-街坊合板").replace("夏行是@[夏行冬衣CH]", "街坊是@[街坊合板CH]").replace("嫂子是@[夏行冬衣CH]","街坊是@[街坊合板CH]").replace("嫂子@[夏行冬衣CH]","街坊@[街坊合板CH]中左起第一人嫂子")
        for card in self.ledger["cards"]:
            for r in card["cast"]:
                if r["id"]=="x": r["ref"]="街坊合板CH"
        with self.assertRaisesRegex(ValueError, "跨片反复独立"): self.validate()
        self.story=self.story.split("片段2")[0]
        self.ledger["cards"].pop()
        self.validate()


if __name__ == "__main__":
    unittest.main()
