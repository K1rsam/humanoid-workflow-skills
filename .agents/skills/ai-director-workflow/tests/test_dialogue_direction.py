import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from humanoid_prompt_quality import audit_markdown_file, inspect_dialogue_direction


def scene(*bodies, header="第1集\n1-1\n片段1"):
    shots = [f"{2*i}-{2*i+2}秒：\n镜头{i+1}：{body}" for i, body in enumerate(bodies)]
    return header + f"\n时长：{2*len(shots)}秒\n" + "\n".join(shots)


def single(who, direction, line):
    return f"纯净单人近景中{who}@[{who}常服CH]{direction}：“{line}”"


class DialogueDirectionTests(unittest.TestCase):
    def test_word_mismatch_blocks_normal_quality_entry(self):
        body = single("店员", "放慢去服务柜台的末字", "请去服务前台。")
        text = scene(body, '老张@[老张常服CH]上前半步，摊开空手等票。')
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "分镜.md"
            path.write_text(text, encoding="utf8")
            output = audit_markdown_file(path)
        self.assertEqual("FAIL", output["status"])
        error = next(i for i in output["doc_issues"] if i["code"] == "HUMANOID_CUE_WORD_MISMATCH")
        self.assertEqual((1, "1-1", 1, 1, "请去服务前台。"), tuple(error[k] for k in
                         ("episode", "scene", "fragment", "shot", "dialogue")))
        self.assertIn("去服务柜台", text.splitlines()[error["line"]-1])

    def test_own_turn_nested_quotations_and_screen_text(self):
        result = inspect_dialogue_direction(scene(
            '屏幕文字：“我说前台”。甲@[甲常服CH]放慢前台的末字：“请去问乙。”'
            '乙@[乙常服CH]说：“她说‘前台会开门’。”'))
        self.assertEqual(["请去问乙。"], [i["dialogue"] for i in result["hard_errors"]])
        ok = inspect_dialogue_direction(scene(
            '甲@[甲常服CH]重读“前台”：“她说‘前台，会开门’。”屏幕显示：“重读柜台”。'))
        self.assertFalse(ok["hard_errors"])

    def test_bad_literal_topics_and_general_direction_have_separate_outcomes(self):
        result = inspect_dialogue_direction(scene(
            single("甲", "说到夜路时放慢尾音", "桌上那张票你收好了么？"),
            single("甲", "说到称呼时放轻声音", "小林，先等等。"),
            single("甲", "放慢这句的末字", "我等你。"),
            single("甲", "不要重读“前台”，重读“票”", "把票给我。"),
            single("乙", "重读“前厅”", "前台还没开。")))
        self.assertEqual(["前厅"], [i["anchor"] for i in result["hard_errors"]])
        self.assertEqual(["夜路"], [i["anchor"] for i in result["review_candidates"]])

    def test_trailing_explicit_direction(self):
        issue = inspect_dialogue_direction(scene('甲@[甲常服CH]说：“请找前台。”其中重读“柜台”。'))
        self.assertEqual(["柜台"], [i["anchor"] for i in issue["hard_errors"]])

    def test_quoted_syllable_instruction_is_tied_to_its_speaker(self):
        for cue, anchor in [('把“他”字咬重', '他'), ('说到“前台”二字时放慢，问道', '前台')]:
            with self.subTest(cue=cue):
                result = inspect_dialogue_direction(scene(
                    f'甲@[甲CH]{cue}：“门口有人等。”乙@[乙CH]说：“他在前台。”',
                    f'甲@[甲CH]{cue}：“他在前台。”',
                    f'甲@[甲CH]不要{cue}：“有人等着。”'))
                self.assertEqual([(anchor, '门口有人等。')], [(i['anchor'], i['dialogue'])
                                 for i in result['hard_errors']])

    def test_word_markers_and_separate_stresses_are_not_mistaken_for_whole_sentences(self):
        result = inspect_dialogue_direction(scene(
            single("甲", "把重音落在末句我教你三字上", "下次你来找我，我教你。"),
            single("乙", "重音落在退了与听了二字上", "他退了？他们也听了？"),
            single("乙", "重读“我和她”", "我见过她。")))
        self.assertEqual(["我和她"], [i["anchor"] for i in result["hard_errors"]])

    def test_cluster_ids_survive_header_line_changes_and_do_not_consume_other_fragments(self):
        block = scene(single("林禾", "把要紧的话说慢", "票补齐了。"),
                      single("林禾", "望向阿茂，提到后门时声音放轻", "昨晚后门的灯还亮着。"),
                      single("阿茂", "放慢票都齐了的末字", "啊？票都齐了？"),
                      single("林禾", "重音落在账房", "这份留给账房。"),
                      single("林禾", "在门边止住话头，放慢声音", "等钟响就锁门。"),
                      header="### 第150集\n150-5\n片段1")
        result = inspect_dialogue_direction(block)
        by_code = {f["code"]: f for f in result["review_candidates"]}
        run = by_code["HUMANOID_RAPID_SINGLE_RUN_REVIEW"]
        self.assertEqual((5, 150, "150-5"), (run["count"], run["episode"], run["scene"]))
        self.assertEqual(3, by_code["HUMANOID_DIALOGUE_SCAFFOLD_REVIEW"]["count"])
        scene_group = by_code["HUMANOID_DIALOGUE_SCAFFOLD_REVIEW"]
        self.assertEqual(["镜头1", "镜头3", "镜头4"],
                         [block.splitlines()[n-1].split("：")[0] for n in scene_group["shot_lines"]])
        self.assertIn("止住话头", block.splitlines()[run["end_line"]-1])
        shifted = inspect_dialogue_direction("# 分镜稿\n\n" + block)["review_candidates"]
        self.assertEqual([i["id"] for i in result["review_candidates"]], [i["id"] for i in shifted])
        self.assertEqual(run["line"]+2, next(i["line"] for i in shifted if i["id"] == run["id"]))

    def test_short_replies_action_and_cross_fragment_are_not_automatically_failed(self):
        answer = single("甲", "轻声回答", "回来。")
        reaction = '单人近景里乙@[乙常服CH]把递出的票慢慢攥回掌中，一言未发。'
        self.assertFalse(inspect_dialogue_direction(scene(answer, reaction, answer))["review_candidates"])
        other = single("乙", "轻声回答", "好。")
        self.assertFalse(inspect_dialogue_direction(scene(answer, other))["review_candidates"])
        split = scene(answer) + "\n" + scene(answer, header="片段2")
        self.assertFalse(inspect_dialogue_direction(split)["review_candidates"])
        pair = inspect_dialogue_direction(scene(answer, answer))
        self.assertFalse(pair["hard_errors"])
        self.assertEqual(["HUMANOID_RAPID_SINGLE_RUN_REVIEW"], [i["code"] for i in pair["review_candidates"]])

    def test_original_formal_card_reads_only_execution_and_uses_card_coordinates(self):
        doc = ("# 第107集｜场107-1｜片段107-1B\n【剧本核对区｜不参与抽卡】\n"
               "镜头1：放慢漏字的末字：“请去前台。”\n【Seedance直接执行区｜整段复制】\n107-1B\n"
               "时长：1秒\n镜头1：林禾@[林禾CH]单人近景，放慢叫柜台的末字：“替你叫前台。”\n"
               "时长：2秒\n镜头2：林禾@[林禾CH]单人近景，轻声短答：“去吧。”")
        result = inspect_dialogue_direction(doc)
        self.assertEqual(2, result["metrics"]["shots"])
        self.assertEqual(["叫柜台"], [i["anchor"] for i in result["hard_errors"]])
        self.assertEqual("第107集/107-1/片段2/镜头1", result["hard_errors"][0]["location"])
        self.assertEqual([7, 9], result["review_candidates"][0]["shot_lines"])


if __name__ == "__main__":
    unittest.main()
