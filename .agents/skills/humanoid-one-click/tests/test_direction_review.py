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
            return handoff.checked_reviews([row], parts, row["storyboard_sha256"], "source", direction_text=text,
                                           schema=handoff.SCENE_SCHEMA)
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
        finding = dict(episode=1, scene="1-1", code="HUMANOID_DIALOGUE_SCAFFOLD_REVIEW", id="A", line=1,
                       end_line=3, shot_lines=[1, 3])
        index = direction_findings(text, lambda _: {"review_candidates": [finding], "hard_errors": []})
        row = dict(direction_review=[dict(ids=["A"], witness="A", excerpt="只有这镜有钥匙串", reason="两人反应有别")])
        with self.assertRaisesRegex(ValueError, "代表镜头"):
            reviewed_choices(row, [1], index)
        row["direction_review"][0]["excerpt"] = "看完别过脸"
        with self.assertRaisesRegex(ValueError, "另一镜"):
            reviewed_choices(row, [1], index)
        self.assertEqual(reviewed_choices(row, [1], index, strict=False), row["direction_review"])
        row["direction_review"][0].update(excerpt="抬眼", reason="对方手中握着的证件足以表明两家的分歧。")
        with self.assertRaisesRegex(ValueError, "声音或切镜"):
            reviewed_choices(row, [1], index)
        row["direction_review"][0]["reason"] = "切回甲，先让观众看见他盯灯。"
        self.assertEqual(reviewed_choices(row, [1], index), row["direction_review"])

    def test_specific_turn_cannot_borrow_a_second_dialogue_from_the_same_shot(self):
        text = '镜头1：甲说到旧账时放慢尾音：“欠条呢？”乙回答：“门外有人。”'
        item = dict(episode=1, scene="1-1", code="HUMANOID_CUE_TOPIC_REVIEW", id="voice",
                    line=1, end_line=1, cue="说到旧账时放慢尾音", dialogue="欠条呢？")
        found = direction_findings(text, lambda _: {"hard_errors": [], "review_candidates": [item]})
        choice = dict(ids=["voice"], witness="voice", excerpt="门外有人", reason="压低尾音是怕门外的人听见。")
        row = {"direction_review": [choice]}
        with self.assertRaisesRegex(ValueError, "本轮"):
            reviewed_choices(row, [1], found)
        choice["excerpt"] = "欠条"
        self.assertEqual(reviewed_choices(row, [1], found), [choice])

    def test_staging_candidates_accept_a_short_located_detail_for_the_right_question(self):
        text = "镜头1：甲贴门听，听见咔的一下才回头。"
        for code, excerpt, reason in [("visual_space", "门", "门框的影子已移到另一面。"),
                                      ("blocking_continuity", "贴门", "甲始终在门内侧。"),
                                      ("sync_sound", "咔", "锁先响，甲才转头。")]:
            item = dict(episode=1, scene="1-1", id=code, code=code, line=1, end_line=1)
            scan = lambda _: {"hard_errors": [], "review_candidates": [item]}
            found = direction_findings(text, lambda _: {"hard_errors": [], "review_candidates": []}, scan)
            choice = dict(ids=[code], witness=code, excerpt=excerpt, reason="两家势力之间的矛盾还在。")
            row = {"direction_review": [choice]}
            with self.assertRaisesRegex(ValueError, "理由须回答"):
                reviewed_choices(row, [1], found)
            choice["reason"] = reason
            self.assertEqual(reviewed_choices(row, [1], found), [choice])


    def test_single_shot_risks_require_own_id_and_a_quote_at_its_cue(self):
        for code, cue, valid, reason in [
                ("visual_space", "宋欢", "宋欢站在柜台里", "柜台将她留在室内。"),
                ("blocking_continuity", "递过去", "递", "他从左侧伸手交给她。"),
                ("sync_sound", "闻声", "声侧脸", "关门声引出她的回头。")]:
            line = "有人在窗前看账。宋欢站在柜台里，闻声侧脸，抬手把钥匙递过去。"
            text = f"镜头1：{line}\n镜头2：{line}"
            items = [dict(episode=1, scene="1-1", code=code, id=f"S{i}", line=i, end_line=i, cue=cue)
                     for i in [1, 2]]
            found = direction_findings(text, lambda _: {"hard_errors": [], "review_candidates": items})
            shared = dict(ids=["S1", "S2"], witness="S1", excerpt=valid, reason=reason)
            with self.assertRaisesRegex(ValueError, "逐个标记镜"):
                reviewed_choices({"direction_review": [shared]}, [1], found)
            choices = [dict(ids=[item["id"]], witness=item["id"], excerpt=valid, reason=reason) for item in items]
            row = {"direction_review": choices}
            self.assertEqual(reviewed_choices(row, [1], found), choices)
            choices[0]["excerpt"] = "窗前看账"
            with self.assertRaisesRegex(ValueError, "本镜标记处"):
                reviewed_choices(row, [1], found)

    def test_foreign_set_cue_can_be_located_inside_the_scene_binding(self):
        text = "镜头1：过街看@[西站夜景SC]出口的站牌。"
        item = dict(episode=1, scene="1-1", code="visual_space", id="set", line=1, end_line=1, cue="西站夜景")
        found = direction_findings(text, lambda _: {"hard_errors": [], "review_candidates": [item]})
        for excerpt in ("西站夜景", "@[西站夜景SC]出口"):
            choice = dict(ids=["set"], witness="set", excerpt=excerpt, reason="站牌的位置交代人物刚下车。")
            self.assertEqual(reviewed_choices({"direction_review": [choice]}, [1], found), [choice])

    def test_hard_mismatched_word_cannot_be_signed_away(self):
        text = '第1集\n1-1\n片段1\n0-3秒：\n镜头1：甲放慢请去柜台的末字：“请去前台。”\n'
        with self.assertRaisesRegex(ValueError, "实词冲突"):
            direction_findings(text, handoff.quality.inspect_dialogue_direction)
