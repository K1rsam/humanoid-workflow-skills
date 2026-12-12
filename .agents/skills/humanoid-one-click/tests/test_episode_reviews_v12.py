"""V12 per-episode independent review across issue, read-only replay and delivery."""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / skill / "scripts") for skill in ("humanoid-one-click", "ai-director-workflow")]
from batch_review_evidence import attach_cut_evidence, check_rendered_episodes, AwaitingIndependentReview
from text_batch_evidence import digest, episode_review_hashes
from apply_layout_bindings_v2_26 import render


def scene(ep, where):
    return (f"{ep}-1\n场景：庭院日间\n人物：男孩春装\n道具：无\n片段1\n时长：4秒\n日 外\n片段正文：\n"
            "男孩是@[男孩春装CH]。\n庭院是@[庭院日间SC]。\n前缀：全程无BGM，无字幕。16:9横屏，庭院传来鸟鸣。\n"
            "站位锁定：男孩@[男孩春装CH]在画左门边，右手扶门。\n0-4秒：\n"
            f"镜头1：中景拍男孩@[男孩春装CH]望向{where}，指尖轻轻叩门。\n")


class EpisodeReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name) / "script.txt"
        self.story = ""
        self.queue = [
            dict(reference="男孩母版CH", prompt="男孩梳短发。", depends_on=[]),
            dict(reference="男孩春装CH", prompt="白衬衣。", depends_on=["男孩母版CH"]),
            dict(reference="庭院日间SC", prompt="晴天庭院西侧有井。", depends_on=[]),
        ]
        self.rows = []
        source = ""
        for ep, where in enumerate(("左边水井", "右边窗台"), 1):
            self.story += f"第{ep}集\n" + scene(ep, where)
            source += f"第{ep}集\n{ep}-1 日 外\n男孩望向{where}，叩门。\n"
            self.rows.append(dict(episode=ep, first_read=f"男孩看了{where}后敲了一下。", issues=[],
                                  cut_evidence=dict(scene=f"{ep}-1", segment=1, shot=1, source_line=3*ep,
                                                    source_quote=f"望向{where}", shot_quote=f"望向{where}",
                                                    judgment=f"先看{where}才等门内回应。")))
        self.source.write_text(source, encoding="utf-8")
        self.batch = dict(episodes=[1, 2], participants=dict(author="writer-a", finisher="writer-a", reviewer="reader-r"),
                          episode_reviews=self.rows)
        self.hashes()

    def hashes(self):
        current = episode_review_hashes(self.story, self.queue)
        for row in self.rows:
            row["body_sha256"] = current[row["episode"]]

    def attach(self, replay=None):
        target = [{"episodes": [1, 2]}]
        attach_cut_evidence([self.batch] if replay is None else replay, target, self.story,
                            digest(self.source.read_bytes()), original=self.source if replay is None else None,
                            issuing=replay is None, v12=True, queue=self.queue)
        return target

    def test_signed_replay_keeps_episode_identity_and_review_round(self):
        self.rows[0]["issues"] = [dict(id="a", finding="手先离开了门。", fix="保留扶门动作。", resolution="门边的手没离开。")]
        signed = self.attach()
        self.assertEqual(signed, self.attach(json.loads(json.dumps(signed, sort_keys=True))))
        signed[0]["episode_reviews"][1]["first_read"] = "只看到了屋顶。"
        with self.assertRaisesRegex(ValueError, "签发"):
            self.attach(signed)

    def test_incomplete_stale_generic_or_unresolved(self):
        before = copy.deepcopy(self.batch)
        for edit, error in [
            (lambda b: b["episode_reviews"].pop(), "覆盖"),
            (lambda b: b["episode_reviews"][1].update(first_read="通过"), "first_read"),
            (lambda b: b["episode_reviews"][1].update(first_read=b["episode_reviews"][0]["first_read"]), "重复"),
            (lambda b: b["episode_reviews"][0].update(issues=[dict(id="a", finding="方向有误")]), "fix"),
            (lambda b: b["episode_reviews"][1]["cut_evidence"].update(scene="1-1"), "超出"),
            (lambda b: b["participants"].update(finisher="writer-b"), "原作者"),
        ]:
            self.batch = copy.deepcopy(before)
            edit(self.batch)
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.attach()
        self.batch = copy.deepcopy(before)
        self.batch["participants"]["reviewer"] = "WRITER-A"
        with self.assertRaises(AwaitingIndependentReview):
            self.attach()
        self.batch = before
        self.queue[0]["prompt"] += "深色围巾。"
        with self.assertRaisesRegex(ValueError, "引用设计变化"):
            self.attach()

    def test_repeated_scene_evidence_is_occurrence_scoped(self):
        self.story += scene(2, "屋檐")
        self.source.write_text(self.source.read_text(encoding="utf-8") + "2-1 日 外\n男孩望向屋檐。\n", encoding="utf-8")
        self.hashes()
        note = self.rows[1]["cut_evidence"]
        note.update(occurrence=2, source_line=8, source_quote="望向屋檐", shot_quote="望向屋檐")
        self.assertEqual(self.attach()[0]["episode_reviews"][1]["cut_evidence"]["occurrence"], 2)
        note.update(source_line=6, source_quote="右边窗台")
        with self.assertRaisesRegex(ValueError, "出现"):
            self.attach()

    def test_final_render_guards_full_execution_body_and_allows_catalog(self):
        md = self.story.replace("人物：男孩春装", "人物：角色-男孩春装")
        check_rendered_episodes(self.story, md, self.story)
        for key in ("鸟鸣", "画左门边", "右边窗台", "男孩是", "时长：4", "0-4秒"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_rendered_episodes(self.story, md.replace(key, key + "甲"), self.story)

    def test_only_frozen_layout_can_replace_station(self):
        base = "**【标准化剧本】**\n\n第1集\n" + scene(1, "水井")
        plan = dict(version="2.27.0", dialogue_cps=6, source_md_sha256=digest(base.encode()),
                    segments=[dict(segment_id="S1", episode=1, scene="1-1", fragment=1,
                                   need="REQUIRED", layout_id="L1", reason="锁定门与水井的位置")],
                    layouts=[dict(layout_id="L1", asset_name="场景-门外站位", status="PENDING")])
        path = Path(self.tmp.name) / "plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        actual, _ = render(base.encode(), plan, path.parent, "pending")
        check_rendered_episodes(base, actual, actual, frozen_plan=path)
        different = actual.replace("门外站位", "另一个站位")
        with self.assertRaisesRegex(ValueError, "站位计划"):
            check_rendered_episodes(base, different, different, frozen_plan=path)
