"""Humanoid V2.4.0 handoff identity-master & scope-plan regression tests."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import text_handoff as handoff
from featured_casting import check_all_identity_masters
import update_from_github as updater


class HandoffV240Tests(unittest.TestCase):
    def test_installed_project_bundle_version(self):
        skills_root = SKILL.parent
        self.assertEqual("2.5.0", updater.bundle_version(skills_root))

    def test_check_all_identity_masters_blocks_disconnected_general_states(self):
        disconnected = [
            {"reference": "楚香默认状态CH", "story_character_id": "楚香", "identity_id": "楚香",
             "age_stage": "adult", "figure_profile": "general", "depends_on": []},
            {"reference": "楚香职业装状态CH", "story_character_id": "楚香", "identity_id": "楚香",
             "age_stage": "adult", "figure_profile": "general", "depends_on": []},
        ]
        with self.assertRaisesRegex(ValueError, "缺少共同锁脸母版"):
            check_all_identity_masters(disconnected)

        connected = [
            disconnected[0],
            {**disconnected[1], "depends_on": ["楚香默认状态CH"]},
        ]
        check_all_identity_masters(connected)

    def test_scope_plan_computes_duration_under5s_and_transitive_asset_slice(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "state").mkdir()
            md = (
                "**【标准化剧本】**\n\n"
                "第1集\n1-1\n场景：场景-堂屋\n人物：角色-陈东常装\n道具：道具-旧怀表\n"
                "片段1\n时长：16秒\n日 内\n片段正文：\n陈东是@[陈东常装CH]。\n堂屋是@[堂屋SC]。\n"
                "前缀：全程无BGM，无字幕。钟摆声。\n站位锁定：第1集｜陈东站桌前。\n"
                "0-16秒：\n镜头1：陈东@[陈东常装CH]在堂屋@[堂屋SC]看怀表@[旧怀表PR]。\n\n"
                "第2集\n2-1\n场景：场景-堂屋\n人物：角色-陈东常装\n道具：无\n"
                "片段1\n时长：4秒\n日 内\n片段正文：\n陈东是@[陈东常装CH]。\n堂屋是@[堂屋SC]。\n"
                "前缀：全程无BGM，无字幕。脚步声。\n站位锁定：第2集｜陈东站门边。\n"
                "0-4秒：\n镜头1：陈东@[陈东常装CH]走出堂屋@[堂屋SC]。\n\n"
                "第3集\n3-1\n场景：场景-码头夜景\n人物：角色-阿强工装\n道具：无\n"
                "片段1\n时长：20秒\n夜 外\n片段正文：\n阿强是@[阿强工装CH]。\n码头是@[码头夜景SC]。\n"
                "前缀：全程无BGM，无字幕。海浪声。\n站位锁定：第3集｜阿强站码头边。\n"
                "0-20秒：\n镜头1：阿强@[阿强工装CH]在码头@[码头夜景SC]巡视。\n"
            )
            (pkg / "分镜.md").write_text(md, encoding="utf-8")
            queue = [
                {"reference": "陈东母版CH", "depends_on": []},
                {"reference": "陈东常装CH", "depends_on": ["陈东母版CH"]},
                {"reference": "堂屋SC", "depends_on": []},
                {"reference": "旧怀表PR", "depends_on": []},
                {"reference": "码头日景SC", "depends_on": []},
                {"reference": "码头夜景SC", "depends_on": ["码头日景SC"]},
                {"reference": "阿强工装CH", "depends_on": []},
            ]
            (pkg / "state" / "base_image_prompt_batch.json").write_text(
                json.dumps(queue, ensure_ascii=False), encoding="utf-8"
            )
            parser_args = type("Args", (), {"target": pkg, "episodes": "1-2", "batch": None})()
            report = handoff.scope_plan(parser_args)
            self.assertEqual(3, report["full_episodes_count"])
            self.assertEqual(40, report["full_duration_seconds"])
            self.assertEqual(20, report["selected_duration_seconds"])
            self.assertEqual(1, report["under_5s_fragments_count"])
            self.assertEqual(4, report["asset_slice"]["needed_for_selected_scope"])
            self.assertEqual(1, report["asset_slice"]["parent_only_masters_in_scope"])
            self.assertEqual(3, report["asset_slice"]["deferred_to_future_season"])


if __name__ == "__main__":
    unittest.main()
