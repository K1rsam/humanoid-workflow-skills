import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from humanoid_prompt_quality import audit_markdown_file, collect_structure_reviews, count_spoken_chars, spoken_units
from runtime_critical_path_gate import evaluate
from tests import test_runtime_critical_path_gate as runtime
from tests import test_soulink_storyboard_format_v2_22_6 as storyboard


class DirectorTextTests(unittest.TestCase):
    def test_count_only_audible_words_in_nested_and_silent_quotes(self):
        words = "其中代收两个字不能删"
        self.assertEqual(spoken_units(words), count_spoken_chars(
            '办事员@[办事员“冬装”CH]说：“其中“代收”两个字不能删。”'))
        self.assertEqual(3, count_spoken_chars(
            '小林做出“走”的口型。门后有人说：“别回头。”屏幕文字：“明早八点”。'))
        self.assertEqual(4, count_spoken_chars('手指划过【屏幕文字：“确认”】，画外母亲说：“我听见了。”'))

    def test_speech_window_after_silent_action(self):
        words = '先别开门我听见走廊尽头又有人回来了'
        def result(action_s, line_s):
            listen = runtime.beat('listen', action_s)
            speech = runtime.beat('reply', line_s, verbatim=words, speaker='母亲', after=['listen'])
            speech['kind'] = 'speech'
            shot = dict(id=1, allocated_seconds=5, beats=[listen, speech])
            return evaluate(runtime.plan([shot], selected=5), pacing_v21=True)
        self.assertIn('SPEECH_WINDOW_OVER_7_CPS', {i['code'] for i in result(3, 2)['issues']})
        self.assertEqual('PASS', result(1, 4)['status'])

    def test_small_batches_enforce_shot_segment_and_subject_rules(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / '分镜.md'
            def codes(duration, body, cap):
                path.write_text(f'第1集\n1-1\n片段1\n时长：{duration}秒\n0-{duration}秒：\n镜头1：{body}\n', encoding='utf-8')
                return {issue['code'] for issue in audit_markdown_file(path, cap=cap)['doc_issues']}
            action = '办事员@[办事员冬装CH]压住纸角，脚步停在门外。'
            long = codes(16, action, 15)
            self.assertIn('HUMANOID_SINGLE_SHOT_LONG_SEGMENT', long)
            self.assertIn('HUMANOID_OVER_10S_SHOT_FORBIDDEN', long)
            self.assertIn('HUMANOID_SEGMENT_DURATION_INVALID', long)
            self.assertIn('HUMANOID_SEGMENT_DURATION_INVALID', codes(3, action, 30))
            self.assertNotIn('HUMANOID_SEGMENT_DURATION_INVALID', codes(4, action, 30))
            self.assertIn('HUMANOID_SHOT_SUBJECT_ERRORS', codes(4, '他按住纸角。', 30))
            self.assertIn('HUMANOID_SHOT_SUBJECT_ERRORS', codes(4, '@[办事员冬装CH]按住纸角。', 30))

    def test_catalog_can_have_display_prefix_while_feeding_keys_stay_clean(self):
        fixture = storyboard.SoulinkStoryboardFormatV233Tests().fixture()
        fixture[0]["fragments"][0]["timeline"][0]["prompt"] += '小柔问：“原文@[角色-旧标记CH]呢？”'
        native, _, _ = storyboard.BUILDER.render_storyboard_document(fixture, '测试剧')
        projected, _, _ = storyboard.BUILDER.render_storyboard_document(fixture, '测试剧', humanoid=True)
        self.assertNotEqual(native, projected)
        self.assertEqual([], storyboard.VALIDATOR.validate_text(projected))
        self.assertIn('小柔@[小柔默认状态CH]', projected)
        self.assertIn('原文@[角色-旧标记CH]呢？', projected)
        shifted = projected.replace('场景：场景-断崖瀑布山林日间状态', '场景：场景-卧室日间状态')
        self.assertTrue(storyboard.VALIDATOR.validate_text(shifted))

    def test_export_carries_the_authored_opening_hand_prop_and_screen_direction(self):
        station = '轴线：摄影机守车门一侧。兄弟在画左，左手捏湿帽，帽檐仍滴水。'
        direct = f'前缀：全程无BGM，无字幕。\n站位锁定：{station}\n时长：4秒\n镜头1：兄弟将湿帽搁到膝上。'
        self.assertEqual(station, storyboard.BUILDER.locked_station(direct))
        self.assertIsNone(storyboard.BUILDER.STATION_FRAMING.search(station))
        self.assertIsNotNone(storyboard.BUILDER.STATION_FRAMING.search('摄影机推进并切近景'))
        for bad in (direct.replace('站位锁定：', '备注：'), direct.replace(station, '待确认')):
            with self.assertRaises(ValueError):
                storyboard.BUILDER.locked_station(bad)

    def test_merge_candidates_follow_selected_model_cap(self):
        text = '第1集\n1-1\n片段1\n时长：10秒\n片段2\n时长：10秒\n'
        self.assertEqual([], collect_structure_reviews(text, cap=15)['merge_candidates'])
        self.assertEqual(1, len(collect_structure_reviews(text, cap=30)['merge_candidates']))


if __name__ == '__main__':
    unittest.main()
