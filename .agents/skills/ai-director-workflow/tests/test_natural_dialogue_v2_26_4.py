"""Whole dialogue survives author timing and export; numeric QA still guards capacity."""
import copy
import unittest

from tests import test_soulink_storyboard_format_v2_22_6 as fmt
from tests.test_runtime_critical_path_gate import beat, plan, evaluate
from enforce_long_dialogue_reaction_cut import split_text


class NaturalDialogueTests(unittest.TestCase):
    def dialogue_plan(self, seconds=12):
        spoken = beat('whole_utterance', seconds)
        spoken.update(kind='speech', speaker='萧凌霜',
                      verbatim='我会把这件事情的来龙去脉完整地告诉你，请你先听我说完。')
        return plan([dict(id=1, allocated_seconds=seconds, beats=[spoken])], seconds)

    def test_complete_dialogue_over_three_and_ten_seconds_passes_without_resplit(self):
        data = self.dialogue_plan()
        before = copy.deepcopy(data)
        result = evaluate(data, pacing_v21=True)
        self.assertEqual('PASS', result['status'], result)
        self.assertEqual(before, data)
        self.assertFalse(result['automatic_resplit'])
        self.assertEqual(1, len(result['cards'][0]['shots']))

    def test_long_shot_does_not_waive_video_capacity(self):
        result = evaluate(self.dialogue_plan(31), pacing_v21=True)
        self.assertIn('DRAW_DURATION_EXCEEDS_CAP', [i['code'] for i in result['issues']])

    def test_shortening_complete_dialogue_still_fails_runtime_floor(self):
        data = self.dialogue_plan()
        data['cards'][0]['selected_seconds'] = 3
        data['cards'][0]['shots'][0]['allocated_seconds'] = 3
        result = evaluate(data, pacing_v21=True)
        self.assertIn('SHOT_BELOW_RUNTIME_FLOOR', [i['code'] for i in result['issues']])

    def test_invalid_shot_time_still_fails(self):
        for value in (0, -1, True, 2.5):
            with self.subTest(value=value):
                data = self.dialogue_plan()
                data['cards'][0]['shots'][0]['allocated_seconds'] = value
                self.assertEqual('FAIL', evaluate(data, pacing_v21=True)['status'])

    def test_legacy_splitter_cannot_cut_overlong_words_or_clauses(self):
        for text in ('完整原句不可按固定字数拆开' * 8,
                     '请你听完这件事情的经过，' * 8 + '然后再做决定。',
                     '这是一句完整的原话。' * 8):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, 'AUTHOR_DIALOGUE_BOUNDARY_REQUIRED'):
                    split_text(text, target=3)

    def test_original_short_lines_and_interruptions_remain_verbatim(self):
        for text in ('不！', '走！', '你、你怎么来了？', '可是我——'):
            self.assertEqual([text], split_text(text, target=3))

    def test_export_preserves_one_complete_dialogue_shot(self):
        fixture = fmt.SoulinkStoryboardFormatV233Tests().fixture()
        fragment = fixture[0]['fragments'][1]
        fixture[0]['fragments'] = [fragment]
        source = '等你把事情的来龙去脉说明白，我自然会给你一个明确的答复。'
        fragment['duration'] = 8
        fragment['timeline'][0].update(end=8, prompt=(
            '萧凌霜素裙状态@[萧凌霜素裙状态CH]纯净单人近景；同轴侧固定机位。'
            '萧凌霜素裙状态@[萧凌霜素裙状态CH]（说）：“' + source + '”'))
        before = copy.deepcopy(fixture)
        text, fragments, shots = fmt.BUILDER.render_storyboard_document(fixture, '测试剧')
        self.assertEqual(before, fixture)
        self.assertEqual((1, 1), (fragments, shots))
        self.assertEqual(1, text.count(source))
        self.assertIn('0-8秒：\n镜头1：', text)
        self.assertNotIn('续说', text)
        self.assertEqual([], fmt.VALIDATOR.validate_text(text))


if __name__ == '__main__':
    unittest.main()
