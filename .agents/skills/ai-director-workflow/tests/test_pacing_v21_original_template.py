"""v21 timing honors author decisions while keeping the existing card format."""
import copy
import unittest
from decimal import Decimal

from tests import test_soulink_storyboard_format_v2_22_6 as fmt
from tests.test_runtime_critical_path_gate import beat, plan, evaluate, shot_runtime
from tests.test_v221_forward_regressions import compact_card, compile_card
from enforce_long_dialogue_reaction_cut import speech_seconds

B = fmt.BUILDER


class PacingV21Tests(unittest.TestCase):
    def test_speech_estimate_midpoint_and_no_punctuation_wait(self):
        self.assertAlmostEqual(12 / 5.5, speech_seconds('甲乙丙丁戊己庚辛壬癸子丑'))
        self.assertAlmostEqual(12 / 5.5, speech_seconds('甲乙，丙丁。戊己！庚辛？壬癸；子丑'))

    def test_missing_author_time_is_not_reconstructed_from_words(self):
        text = compact_card(2, 3).replace('时长：2秒\n', '').replace('时长：3秒\n', '')
        with self.assertRaisesRegex(ValueError, 'AUTHOR_TIMING_REQUIRED'):
            compile_card(text)

    def test_approved_duration_ignores_word_count(self):
        seconds, evidence = B.approved_shot_duration({'spoken': '原话' * 100}, 2)
        self.assertEqual(2, seconds)
        self.assertIn('不是导出层试读或媒体实测', evidence['basis'])
        with self.assertRaisesRegex(ValueError, 'AUTHOR_FORMAL_TIMING_MISMATCH'):
            B.approved_shot_duration({'duration_seconds': 3}, 2)

    def test_fractional_shots_keep_the_original_budget_and_cut_points(self):
        text = compact_card(2, 3).replace('时长：2秒', '时长：1.35秒').replace('时长：3秒', '时长：3.65秒')
        compiled, ledger = compile_card(text)
        self.assertEqual([1.35, 3.65], ledger['shot_durations_seconds'])
        self.assertEqual(5, ledger['duration_sum_seconds'])
        direct = compiled.split(B.DIRECT_MARKER, 1)[1]
        durations = []
        for match, author_duration in zip(B.SHOT_BLOCK.finditer(direct), [1.35, 3.65]):
            duration, _ = B.approved_shot_duration({'duration': author_duration}, Decimal(match[1]))
            durations.append(duration)
        self.assertEqual([Decimal('1.35'), Decimal('3.65')], durations)
        with self.assertRaisesRegex(ValueError, 'EXPLICIT_SHOT_DURATION_SUM_MISMATCH'):
            compile_card(text.replace('时长：3.65秒', '时长：3.64秒'))

    def test_export_preserves_approved_boundaries_and_rejects_a_short_tail(self):
        beats = [{'source_card': c, 'duration': d} for c in ('A', 'B') for d in (2, 3)]
        cards = [{'id': c, 'shots': [{}, {}]} for c in ('A', 'B')]
        blocks = {c: {'audit': '抽卡时长：5秒'} for c in ('A', 'B')}
        before = copy.deepcopy((beats, cards, blocks))
        self.assertEqual([(0, 2), (2, 4)], B.locked_export_groups(beats, cards, blocks, 30))
        self.assertEqual(before, (beats, cards, blocks))
        blocks['A']['audit'] = '抽卡时长：6秒'
        with self.assertRaisesRegex(ValueError, 'FORMAL_CARD_DURATION_MISMATCH'):
            B.locked_export_groups(beats, cards, blocks, 30)
        blocks['A']['audit'] = '抽卡时长：5秒'
        blocks['B']['audit'] = '抽卡时长：4秒'
        beats[-1]['duration'] = 2
        self.assertEqual([(0, 2), (2, 4)], B.locked_export_groups(beats, cards, blocks, 30))
        blocks['B']['audit'] = '抽卡时长：3秒'
        beats[-1]['duration'] = 1
        with self.assertRaisesRegex(ValueError, 'SEGMENT_DURATION_BELOW_MINIMUM: B'):
            B.locked_export_groups(beats, cards, blocks, 30)

    def test_export_rejects_dropped_shot(self):
        with self.assertRaisesRegex(ValueError, 'LOCKED_SHOT_COVERAGE_CHANGED'):
            B.locked_export_groups([{'source_card': 'A', 'duration': 5}],
                                   [{'id': 'A', 'shots': [{}, {}]}],
                                   {'A': {'audit': '抽卡时长：5秒'}}, 30)

    def test_natural_shot_lengths_and_optional_establishing(self):
        def check(values, establishing=False):
            shots = []
            for index, seconds in enumerate(values):
                phase = beat(str(index), seconds)
                if establishing:
                    phase['description'] = '独立建立远景：交代首次出现的院落空间'
                shots.append(dict(id=index + 1, allocated_seconds=seconds, beats=[phase]))
            return evaluate(plan(shots, sum(values)), pacing_v21=True)
        self.assertEqual('PASS', check([3, 3])['status'])
        self.assertEqual('PASS', check([4, 2])['status'])
        report = check([3])
        self.assertEqual('FAIL', report['status'])
        self.assertIn('SEGMENT_DURATION_BELOW_MINIMUM', [i['code'] for i in report['issues']])
        self.assertEqual('PASS', check([2, 2])['status'])
        self.assertEqual('PASS', check([4])['status'])
        self.assertEqual('PASS', check([5])['status'])
        self.assertEqual('PASS', check([12])['status'])
        self.assertEqual('PASS', check([4], True)['status'])
        self.assertEqual('FAIL', check([5], True)['status'])
        self.assertEqual('FAIL', check([2, 2], True)['status'])

    def test_tail_and_existing_end_action_share_time(self):
        speech = beat('voice', 2)
        tail = beat('tail', .75, after=['voice'])
        end_action = beat('settle', 1, start_with='tail', concurrency_reason='既有落定同时承担收声余量')
        value = shot_runtime(dict(id=1, beats=[speech, tail, end_action]))
        self.assertEqual(3, value['runtime']['preferred'])


if __name__ == '__main__':
    unittest.main()
