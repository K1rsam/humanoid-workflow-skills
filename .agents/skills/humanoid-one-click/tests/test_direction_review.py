import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import text_handoff as handoff
from direction_review import direction_findings, reviewed_choices


class TestDirectionReview(unittest.TestCase):
    def test_freeze_review_requires_current_evidence_even_after_pass_signature(self):
        text = '第1集\n1-1\n片段1\n0-3秒：\n镜头1：阿青说到旧账时放慢尾音：“昨天的借条还在吗？”\n'
        parts = handoff.episode_parts(text)
        row = dict(episodes=[1], status="PASS", findings=[],
                   storyboard_sha256=handoff.scope_hash(parts, [1]), source_sha256="source")
        finding, = handoff.quality.inspect_dialogue_direction(text)["review_candidates"]
        def check(row):
            return handoff.checked_reviews([row], parts, row["storyboard_sha256"], "source", direction_text=text)
        with self.assertRaisesRegex(ValueError, "未决镜头"):
            check(row)
        choice = dict(ids=[finding["id"]], witness=finding["id"], excerpt="昨天的借条还在吗",
                      reason="旧账指这张借条，放慢是为了等对方想起昨天借钱的人。")
        row["direction_review"] = [choice]
        self.assertEqual(check(row)[0]["direction_review"], [choice])
        choice["excerpt"] = "没在稿中的原话"
        with self.assertRaisesRegex(ValueError, "代表镜头"):
            check(row)

    def test_cannot_quote_an_unflagged_shot_between_two_group_members(self):
        text = "镜头1：甲抬眼看灯。\n镜头2：只有这镜有钥匙串。\n镜头3：乙看完别过脸。"
        finding = dict(episode=1, scene="1-1", code="group", id="A", line=1,
                       end_line=3, shot_lines=[1, 3])
        index = direction_findings(text, lambda _: {"review_candidates": [finding], "hard_errors": []})
        row = dict(direction_review=[dict(ids=["A"], witness="A", excerpt="只有这镜有钥匙串", reason="两人反应有别")])
        with self.assertRaisesRegex(ValueError, "代表镜头"):
            reviewed_choices(row, [1], index)
        row["direction_review"][0]["excerpt"] = "看完别过脸"
        self.assertEqual(reviewed_choices(row, [1], index), row["direction_review"])

    def test_hard_mismatched_word_cannot_be_signed_away(self):
        text = '第1集\n1-1\n片段1\n0-3秒：\n镜头1：甲放慢请去柜台的末字：“请去前台。”\n'
        with self.assertRaisesRegex(ValueError, "实词冲突"):
            direction_findings(text, handoff.quality.inspect_dialogue_direction)
