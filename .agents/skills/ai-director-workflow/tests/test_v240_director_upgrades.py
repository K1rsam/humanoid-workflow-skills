"""Humanoid V2.4.0 / Director V2.37.0 regression tests."""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import apply_layout_bindings_v2_26 as layout
import cast_coverage
from dialogue_direction import inspect_dialogue_direction
import humanoid_prompt_quality as quality
from shot_evidence import inspect_shot_evidence


def _load_soulink_validator():
    path = ROOT / ".agents/skills/18-soulink-v28-export/scripts/validate.py"
    spec = importlib.util.spec_from_file_location("soulink_validator_v240_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class DirectorV240UpgradeTests(unittest.TestCase):
    def test_repeated_source_scene_callback_deadlock_resolved(self):
        validator = _load_soulink_validator()
        md = (
            "**【标准化剧本】**\n\n"
            "第51集\n"
            "51-7\n场景：木屋后窗日间状态\n人物：阿宁常装\n道具：无\n"
            "片段1\n时长：5秒\n日 外\n片段正文：\n阿宁是@[阿宁常装CH]。\n后窗是@[木屋后窗日间状态SC]。\n"
            "前缀：全程无BGM，无字幕。9:16竖屏，风吹树叶声。\n站位锁定：第51集｜阿宁站后窗外画左。\n"
            "0-5秒：\n镜头1：中景，后窗@[木屋后窗日间状态SC]外，阿宁@[阿宁常装CH]贴墙停步。\n\n"
            "51-2\n场景：作坊内景夜间状态\n人物：周叙风衣\n道具：无\n"
            "片段1\n时长：5秒\n夜 内\n片段正文：\n周叙是@[周叙风衣CH]。\n作坊是@[作坊内景夜间状态SC]。\n"
            "前缀：全程无BGM，无字幕。9:16竖屏，木门轻响。\n站位锁定：第51集｜周叙站在作坊桌边。\n"
            "0-5秒：\n镜头1：近景，作坊@[作坊内景夜间状态SC]内，周叙@[周叙风衣CH]吹灭油灯。\n\n"
            "51-7\n场景：木屋后窗日间状态\n人物：阿宁常装\n道具：无\n"
            "片段1\n时长：4秒\n日 外\n片段正文：\n阿宁是@[阿宁常装CH]。\n后窗是@[木屋后窗日间状态SC]。\n"
            "前缀：全程无BGM，无字幕。9:16竖屏，脚步声。\n站位锁定：第51集｜阿宁退到后窗树侧。\n"
            "0-4秒：\n镜头1：近景，后窗@[木屋后窗日间状态SC]旁，阿宁@[阿宁常装CH]转身离开。\n"
        )
        # Standalone format check without --source still flags duplicate scene headings
        standalone_errors = validator.validate_text(md)
        self.assertTrue(any("场号重复" in str(e) for e in standalone_errors))
        # With --source authorizing 51-7 -> 51-2 -> 51-7, both validate.py and layout.validate_source pass
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            md_file = tdir / "分镜.md"
            src_file = tdir / "source.txt"
            md_file.write_text(md, encoding="utf-8")
            src_txt = "第51集\n51-7 日 外\n阿宁贴墙。\n51-2 夜 内\n周叙吹灯。\n51-7（回切）\n阿宁离开。\n"
            src_file.write_text(src_txt, encoding="utf-8")
            self.assertEqual(0, validator.main([str(md_file), "--source", str(src_file)]))
            layout.validate_source(md, allow_repeated_scenes=True)
            _, frags = layout.source_fragments(md)
            self.assertEqual([1, 1, 2], [f["occurrence"] for f in frags])

            # cast_coverage also supports occurrence=2 cleanly
            src_sha = hashlib.sha256(src_file.read_bytes()).hexdigest()
            queue = [{"reference": "阿宁常装CH"}, {"reference": "周叙风衣CH"}]
            ledger = {
                "schema": "humanoid-cast/v1",
                "source_sha256": src_sha,
                "identities": [
                    {"id": "阿宁", "aliases": ["阿宁"], "refs": ["阿宁常装CH"]},
                    {"id": "周叙", "aliases": ["周叙"], "refs": ["周叙风衣CH"]},
                ],
                "sources": [
                    {"id": "阿宁", "line": 3, "kind": "visible", "quote": "阿宁贴墙。"},
                    {"id": "周叙", "line": 5, "kind": "visible", "quote": "周叙吹灯。"},
                    {"id": "阿宁", "line": 7, "kind": "visible", "quote": "阿宁离开。"},
                ],
                "cards": [
                    {"scene": "51-7", "segment": 1, "occurrence": 1, "shot_count": 1,
                     "cast": [{"id": "阿宁", "ref": "阿宁常装CH", "lines": [3], "shots": [1]}]},
                    {"scene": "51-2", "segment": 1, "occurrence": 1, "shot_count": 1,
                     "cast": [{"id": "周叙", "ref": "周叙风衣CH", "lines": [5], "shots": [1]}]},
                    {"scene": "51-7", "segment": 1, "occurrence": 2, "shot_count": 1,
                     "cast": [{"id": "阿宁", "ref": "阿宁常装CH", "lines": [7], "shots": [1]}]},
                ],
            }
            stats = cast_coverage.validate_cast_coverage(
                ledger, md, queue, src_sha, source_path=src_file, check_parent_identities=True
            )
            self.assertEqual(3, stats["fragments"])

    def test_parent_only_master_unregistered_identity_caught_at_cast_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src.txt"
            src.write_text("第1集\n1-1 日 内\n弟弟走进礼堂。\n", encoding="utf-8")
            sha = hashlib.sha256(src.read_bytes()).hexdigest()
            md = (
                "**【标准化剧本】**\n\n第1集\n1-1\n场景：礼堂日间状态\n人物：弟弟礼服装\n道具：无\n"
                "片段1\n时长：5秒\n日 内\n片段正文：\n弟弟是@[弟弟礼服装CH]。\n礼堂是@[礼堂日间状态SC]。\n"
                "前缀：全程无BGM，无字幕。脚步声。\n站位锁定：第1集｜弟弟站礼堂门内。\n"
                "0-5秒：\n镜头1：中景，弟弟@[弟弟礼服装CH]走进礼堂@[礼堂日间状态SC]。\n"
            )
            queue = [
                {"reference": "弟弟默认母版CH", "story_character_id": "未登记母版身份", "depends_on": []},
                {"reference": "弟弟礼服装CH", "story_character_id": "弟弟", "depends_on": ["弟弟默认母版CH"]},
            ]
            ledger = {
                "schema": "humanoid-cast/v1",
                "source_sha256": sha,
                "identities": [{"id": "弟弟", "aliases": ["弟弟"], "refs": ["弟弟礼服装CH"]}],
                "sources": [{"id": "弟弟", "line": 3, "kind": "visible", "quote": "弟弟走进礼堂。"}],
                "cards": [{"scene": "1-1", "segment": 1, "shot_count": 1,
                           "cast": [{"id": "弟弟", "ref": "弟弟礼服装CH", "lines": [3], "shots": [1]}]}],
            }
            with self.assertRaisesRegex(ValueError, "母版的故事身份未在 cast_coverage.identities 登记"):
                cast_coverage.validate_cast_coverage(
                    ledger, md, queue, sha, source_path=src, check_parent_identities=True
                )
            queue[0]["story_character_id"] = "弟弟"
            self.assertEqual(1, cast_coverage.validate_cast_coverage(
                ledger, md, queue, sha, source_path=src, check_parent_identities=True
            )["identities"])

    def test_effective_speech_window_catches_multi_turn_and_serial_crowding(self):
        crowded_3_turns = (
            "第1集\n1-1\n片段1\n0-4.8秒：\n"
            "镜头1：中近景，甲@[甲CH]问：“月底那三箱纱布是谁签收的？”"
            "乙@[乙CH]答：“仓管不在是我表兄代签的。”"
            "甲@[甲CH]追问：“缺口他也认吗？”"
        )
        hits = [r for r in inspect_dialogue_direction(crowded_3_turns)["review_candidates"] if r["code"] == "speech_window"]
        self.assertEqual(1, len(hits))
        self.assertEqual(3, hits[0]["turn_count"])

        # Completed listener state should NOT be penalized as a serial prerequisite
        completed = (
            "第1集\n1-1\n片段1\n0-4.0秒：\n"
            "镜头1：近景，小林@[小林CH]看清师姐已经坐稳才开口：“明早头班车七点钟准时发车。”"
        )
        self.assertEqual([], [r for r in inspect_dialogue_direction(completed)["review_candidates"] if r["code"] == "speech_window"])

    def test_offscreen_unseen_ch_and_morning_dusk_light_conflict(self):
        unseen = (
            "第1集\n1-1\n片段1\n日 内\n阿宁是@[阿宁CH]。\n宋悦悦是@[宋悦悦CH]。\n堂屋是@[堂屋日间SC]。\n"
            "0-4秒：\n镜头1：堂屋@[堂屋日间SC]内阿宁@[阿宁CH]端碗，只听见门外宋悦悦@[宋悦悦CH]大声呼喊：“快开门！”\n"
        )
        cands = inspect_shot_evidence(unseen)["review_candidates"]
        self.assertTrue(any("纯画外" in c["evidence"] for c in cands))

        visible_door = (
            "第1集\n1-1\n片段1\n日 外\n阿强是@[阿强CH]。\n店门外是@[店门外日间SC]。\n"
            "0-4秒：\n镜头1：店门外@[店门外日间SC]，门外阿强@[阿强CH]推着自行车停在台阶前。\n"
        )
        self.assertFalse(any("纯画外" in c["evidence"] for c in inspect_shot_evidence(visible_door)["review_candidates"]))

        morning_dusk = (
            "第1集\n1-1\n片段1\n清晨 外\n阿强是@[阿强CH]。\n山道是@[山道晨间SC]。\n"
            "0-4秒：\n镜头1：山道@[山道晨间SC]上夕阳余晖洒在阿强@[阿强CH]肩头。\n"
        )
        self.assertTrue(any("相反的自然光" in c["evidence"] for c in inspect_shot_evidence(morning_dusk)["review_candidates"]))

    def test_physical_delivery_cue_ghost_speech_and_runtime_stats(self):
        frag = (
            "第1集\n1-1\n片段1\n时长：4秒\n日 内\n片段正文：\n沈砚是@[沈砚CH]。\n茶室是@[茶室日间SC]。\n"
            "前缀：全程无BGM，无字幕。瓷杯轻响。\n站位锁定：第1集｜沈砚坐桌左。\n"
            "0-2.5秒：\n镜头1：近景，沈砚@[沈砚CH]抬眼直视对方问道：“签收人是谁？”\n"
            "2.5-4.0秒：\n镜头2：特写，沈砚@[沈砚CH]冷声答道，手指叩击桌面。\n"
        )
        craft = quality.collect_v232_craft([frag])
        self.assertEqual(100.0, craft["delivery_coverage_pct"])
        self.assertEqual(1, len(craft["ghost_speech_without_line"]))
        rt = quality.collect_runtime_and_season_stats(frag)
        self.assertEqual(4, rt["total_duration_seconds"])
        self.assertEqual(1, rt["under_5s_fragments_count"])


if __name__ == "__main__":
    unittest.main()
