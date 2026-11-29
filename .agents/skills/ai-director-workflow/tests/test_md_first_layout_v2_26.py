"""Behavioral tests for pending/final layout views and immutable segment content."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import test_soulink_storyboard_format_v2_22_6 as fmt
from enforce_long_dialogue_reaction_cut import speech_seconds
from release_contract_gate import validate_domain_status

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/apply_layout_bindings_v2_26.py'
spec = importlib.util.spec_from_file_location('layout_v226', SCRIPT)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class LayoutV226Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        fixture = fmt.SoulinkStoryboardFormatV233Tests().fixture()
        self.source = fmt.BUILDER.render_storyboard_document(fixture, '测试剧')[0].encode('utf-8')
        self.plan = {'version': '2.26.0', 'dialogue_cps': 6,
                     'source_md_sha256': M.sha256(self.source),
                     'segments': [{'segment_id': f'S{i}', 'episode': 1, 'scene': '1-1',
                                   'fragment': i, 'need': 'REQUIRED', 'layout_id': 'L1',
                                   'reason': '测试用已审起态兼容映射'} for i in (1, 2)],
                     'layouts': [{'layout_id': 'L1', 'asset_name': '场景-测试站位CH',
                                  'status': 'PENDING'}]}

    def approve(self):
        from PIL import Image
        image_path = self.base / '场景-测试站位.png'
        # Synthetic fixture, not a production image or an actual visual review.
        Image.new('RGB', (12, 8), 'white').save(image_path)
        evidence = self.base / 'review.json'
        evidence.write_text('{"test_fixture_only": true}', encoding='utf-8')
        self.plan['layouts'][0].update({
            'status': 'APPROVED', 'path': image_path.name,
            'sha256': M.sha256(image_path.read_bytes()),
            'visual_review': {'status': 'PASS', 'evidence_path': evidence.name,
                              'evidence_sha256': M.sha256(evidence.read_bytes())}})

    def check_immutable(self, output):
        source = self.source.decode('utf-8')
        protected = ('时长：', '镜头', '片段', '第')
        get = lambda text: [line for line in text.splitlines()
                            if line.startswith(protected) or ('秒：' in line and line[0].isdigit())]
        self.assertEqual(get(source), get(output))

    def test_pending_shared_reference_has_one_suffix_free_name_and_no_visible_status_or_station(self):
        before = copy.deepcopy(self.plan)
        output, report = M.render(self.source, self.plan, self.base, 'pending')
        self.assertEqual(before, self.plan)
        self.assertEqual(2, output.count('片段正文：\n站位参考图是@[测试站位CH]。'))
        self.assertEqual(0, output.count('站位锁定：'))
        self.assertNotIn(M.PENDING_NOTE, output)
        self.assertNotIn('TEXT_READY_LAYOUT_PENDING', output)
        self.assertEqual(1, output.count('角色-测试站位'))
        self.assertIn('人物：角色-小柔默认状态、角色-杀手首领默认状态、角色-萧凌霜素裙状态、角色-测试站位\n', output)
        self.assertIn('场景：场景-断崖瀑布山林日间状态', output)
        self.assertIn('道具：道具-杀手钢刀出鞘状态、道具-白马驻立状态', output)
        self.assertEqual('TEXT_READY_LAYOUT_PENDING', report['status'])
        self.assertEqual(1, report['unique_layout_count'])
        self.assertEqual(1, report['reused_bindings'])
        self.assertEqual('测试站位CH', report['layout_name_map'][0]['reference_name'])
        self.assertEqual('场景-测试站位', report['layout_name_map'][0]['asset_name'])
        self.assertEqual('场景-测试站位CH', report['layout_name_map'][0]['input_asset_name'])
        self.check_immutable(output)

    def test_final_requires_real_file_and_review_then_hides_only_bound_station(self):
        with self.assertRaisesRegex(ValueError, 'FINAL_LAYOUT_STILL_PENDING'):
            M.render(self.source, self.plan, self.base, 'final')
        self.approve()
        self.plan['segments'][1].update(need='NONE', layout_id=None, reason='简单单段无需图')
        output, report = M.render(self.source, self.plan, self.base, 'final')
        self.assertNotIn(M.PENDING_NOTE, output)
        self.assertEqual(1, output.count('站位锁定：'))
        self.assertEqual(1, output.count('站位参考图是@['))
        self.assertEqual('LAYOUT_BINDING_PASS', report['status'])
        self.assertEqual(1, report['no_layout_segment_count'])
        self.assertEqual([12, 8], report['verified_files'][0]['dimensions'])
        self.check_immutable(output)

    def test_no_layout_is_complete_without_missing_image_failure(self):
        for row in self.plan['segments']:
            row.update(need='NONE', layout_id=None)
        self.plan['layouts'] = []
        output, report = M.render(self.source, self.plan, self.base, 'final')
        self.assertEqual(2, output.count('站位锁定：'))
        self.assertNotIn('站位参考图是@[', output)
        self.assertNotIn('角色-测试站位', output)
        self.check_immutable(output)
        self.assertEqual(0, report['unique_layout_count'])

    def test_base_source_rejects_old_layout_control_but_preserves_quoted_text(self):
        text = self.source.decode('utf-8')
        old_view = text.replace('片段正文：\n', '片段正文：\n站位参考图是@[测试站位CH]。\n', 1)
        with self.assertRaisesRegex(ValueError, 'USE_UNADAPTED_SOURCE'):
            M.validate_source(old_view)
        authored = text.replace('镜头1：', '镜头1：“站位参考图是@[原文CH]。”', 1)
        self.assertNotEqual(text, authored)
        M.validate_source(authored)

    def test_new_plan_and_layout_role_prefix_do_not_leak_into_reference(self):
        self.plan['version'] = '2.26.5'
        self.plan['layouts'][0]['asset_name'] = '角色-测试站位'
        output, report = M.render(self.source, self.plan, self.base, 'pending')
        self.assertIn('站位参考图是@[测试站位CH]。', output)
        self.assertNotIn('@[角色-测试站位CH]', output)
        self.assertNotIn('角色-角色-', output)
        self.assertEqual(['角色-测试站位'],
                         report['layout_name_map'][0]['catalog_names'])
        self.assertEqual('人物：角色-甲、角色-乙\n',
                         M.render_catalog('人物：角色-甲、角色-乙\n', []))
        self.assertEqual('道具：无\n', M.render_catalog('道具：无\n', []))

    def test_layout_catalogs_are_scoped_per_scene_and_deduplicate_reuse(self):
        fixture = fmt.SoulinkStoryboardFormatV233Tests().fixture()
        second = copy.deepcopy(fixture[0])
        second['scene']['id'] = '1-2'
        fixture.append(second)
        self.source = fmt.BUILDER.render_storyboard_document(fixture, '测试剧')[0].encode('utf-8')
        self.plan['source_md_sha256'] = M.sha256(self.source)
        for i in (1, 2):
            self.plan['segments'].append({'segment_id': f'T{i}', 'episode': 1, 'scene': '1-2',
                                         'fragment': i, 'need': 'REQUIRED', 'layout_id': 'L2',
                                         'reason': '另一场使用另一张起态图'})
        self.plan['layouts'].append({'layout_id': 'L2', 'asset_name': '另一场起态CH', 'status': 'PENDING'})
        output, _report = M.render(self.source, self.plan, self.base, 'pending')
        first, second = output.split('\n1-2\n')
        self.assertEqual(1, first.count('角色-测试站位'))
        self.assertNotIn('另一场起态', first)
        self.assertEqual(1, second.count('角色-另一场起态'))
        self.assertNotIn('测试站位', second)
        self.check_immutable(output)

    def test_collisions_after_removing_category_prefix_are_rejected(self):
        self.plan['layouts'].append({'layout_id': 'L2', 'asset_name': '角色-测试站位CH', 'status': 'PENDING'})
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_LAYOUT_ASSET_NAME'):
            M.render(self.source, self.plan, self.base, 'pending')

    def test_prefixed_authoritative_assets_keep_natural_names_and_exact_handles(self):
        fixture = fmt.SoulinkStoryboardFormatV233Tests().fixture()
        scene = fixture[0]['scene']
        names = [(scene['location'], '场景-')]
        names += [(name, '角色-') for name in fixture[0]['people']]
        names += [(name, '道具-') for name in scene['props']]
        encoded = json.dumps(fixture, ensure_ascii=False)
        for name, prefix in names:
            encoded = encoded.replace(name, prefix + name)
        text = fmt.BUILDER.render_storyboard_document(json.loads(encoded), '测试剧')[0]
        self.assertEqual([], fmt.VALIDATOR.validate_text(text))
        self.assertIn('小柔是@[角色-小柔默认状态CH]。', text)
        self.assertIn('断崖瀑布山林日间是@[场景-断崖瀑布山林日间状态SC]。', text)
        self.assertNotIn('场景-断崖瀑布山林日间是', text)
        self.source = text.encode('utf-8')
        self.plan['source_md_sha256'] = M.sha256(self.source)
        output, _report = M.render(self.source, self.plan, self.base, 'pending')
        self.assertNotIn('角色-角色-', output)
        self.assertNotIn('场景-场景-', output)
        self.assertNotIn('道具-道具-', output)
        self.check_immutable(output)

    def test_rejects_missing_or_extra_fragments_wrong_suffix_and_unused_image(self):
        cases = []
        p = copy.deepcopy(self.plan); p['segments'].pop(); cases.append((p, 'SEGMENT_COVERAGE'))
        p = copy.deepcopy(self.plan); p['segments'][1]['fragment'] = 9; cases.append((p, 'SEGMENT_ADDRESS'))
        p = copy.deepcopy(self.plan); p['layouts'][0]['asset_name'] = '站位SC'; cases.append((p, 'SUFFIX'))
        p = copy.deepcopy(self.plan); p['layouts'].append({'layout_id': 'L2', 'asset_name': '多余CH', 'status': 'PENDING'}); cases.append((p, 'QUEUE'))
        p = copy.deepcopy(self.plan); p['dialogue_cps'] = 6.1; cases.append((p, 'CPS'))
        for plan, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                M.render(self.source, plan, self.base, 'pending')

    def test_stale_source_and_stale_file_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'SOURCE_HASH'):
            M.render(self.source + b'\n', self.plan, self.base, 'pending')
        self.approve()
        (self.base / self.plan['layouts'][0]['path']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'LAYOUT_HASH'):
            M.render(self.source, self.plan, self.base, 'final')

    def test_cannot_call_approval_without_recorded_visual_evidence(self):
        self.approve()
        self.plan['layouts'][0]['visual_review']['status'] = 'PENDING'
        with self.assertRaisesRegex(ValueError, 'VISUAL_REVIEW_PENDING'):
            M.render(self.source, self.plan, self.base, 'final')
        self.plan['layouts'][0]['visual_review']['status'] = 'PASS'
        (self.base / 'review.json').write_text('changed', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'EVIDENCE_HASH'):
            M.render(self.source, self.plan, self.base, 'final')

    def test_range_estimates_and_invalid_rates(self):
        self.assertAlmostEqual(12 / 6.0, speech_seconds('甲乙，丙丁。戊己！庚辛？壬癸；子丑'))
        for cps in (5.2, 5.5, 5.8, 6.0):
            self.assertAlmostEqual(6 / cps, speech_seconds('甲乙丙丁戊己', cps=cps))
        for cps in (0, -1, float('nan'), float('inf'), True, '5.5'):
            with self.assertRaisesRegex(ValueError, 'POSITIVE_FINITE'):
                speech_seconds('甲乙丙丁戊己', cps=cps)

    def test_v227_rate_range_preserves_locked_timeline(self):
        self.plan['version'] = '2.27.0'
        self.plan['layouts'][0]['asset_name'] = '场景-测试站位'
        for cps in (5.2, 5.5, 6.0, 6.4):
            self.plan['dialogue_cps'] = cps
            output, report = M.render(self.source, self.plan, self.base, 'pending')
            self.assertEqual(cps, report['dialogue_cps'])
            self.assertEqual('2.27.0', report['workflow_version'])
            self.check_immutable(output)
        for cps in (5, 6.5, 7, float('nan'), True, '5.5'):
            self.plan['dialogue_cps'] = cps
            with self.assertRaisesRegex(ValueError, 'OUTSIDE_5_2_TO_6_4'):
                M.render(self.source, self.plan, self.base, 'pending')

    def test_pending_release_status_preserves_unverified_media_scope(self):
        state = self.base / 'state'
        state.mkdir()
        record = {'text_contract_status': 'TEXT_STRUCTURAL_PASS',
                  'media_validation_status': 'MEDIA_CONTINUITY_UNVERIFIED',
                  'release_status': 'TEXT_READY_LAYOUT_PENDING',
                  'continuity_claim': 'TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED'}
        target = state / 'release_contract.json'
        target.write_text(json.dumps(record), encoding='utf-8')
        self.assertEqual([], validate_domain_status(state, strict=True))
        record['media_validation_status'] = 'MEDIA_CONTINUITY_PASS'
        target.write_text(json.dumps(record), encoding='utf-8')
        self.assertIn('PENDING_LAYOUT_CANNOT_CLAIM_MEDIA_PASS',
                      {x['code'] for x in validate_domain_status(state, strict=True)})

    def test_cli_writes_then_checks_and_detects_tampering(self):
        source = self.base / 'source.md'; source.write_bytes(self.source)
        plan = self.base / 'plan.json'; plan.write_text(json.dumps(self.plan, ensure_ascii=False), encoding='utf-8')
        output = self.base / 'pending.md'
        args = [sys.executable, str(SCRIPT), '--source', str(source), '--plan', str(plan),
                '--mode', 'pending', '--output', str(output), '--report', str(self.base / 'report.json')]
        self.assertEqual(0, subprocess.run(args, capture_output=True).returncode)
        self.assertEqual(0, subprocess.run(args + ['--check-only'], capture_output=True).returncode)
        self.assertNotEqual(0, subprocess.run(args, capture_output=True).returncode)
        original = output.read_bytes()
        output.write_bytes(original.replace('角色-测试站位\n'.encode(), '角色-测试站位CH\n'.encode()))
        self.assertNotEqual(0, subprocess.run(args + ['--check-only'], capture_output=True).returncode)
        output.write_bytes(original)
        output.write_bytes(output.read_bytes().replace('时长：4秒'.encode(), '时长：5秒'.encode()))
        self.assertNotEqual(0, subprocess.run(args + ['--check-only'], capture_output=True).returncode)

    def test_suffixes_are_rejected_in_people_catalog_but_body_references_remain_valid(self):
        text = self.source.decode('utf-8')
        self.assertEqual([], fmt.VALIDATOR.validate_text(text))
        for suffix in ('CH', 'SC', 'PR', 'SE'):
            with self.subTest(suffix=suffix):
                invalid = text.replace('人物：小柔默认状态、', f'人物：小柔默认状态{suffix}、')
                self.assertTrue(any('清单名称禁止' in error.message
                                    for error in fmt.VALIDATOR.validate_text(invalid)))
                with self.assertRaisesRegex(ValueError, 'PEOPLE_CATALOG_SUFFIX_FORBIDDEN'):
                    M.render_catalog(f'人物：角色-小柔默认状态{suffix}\n', [])
        for version in ('2.26.0', '2.26.1', '2.26.2'):
            with self.subTest(version=version):
                self.plan['version'] = version
                output, report = M.render(self.source, self.plan, self.base, 'pending')
                self.assertIn('站位参考图是@[测试站位CH]。', output)
                self.assertIn('小柔是@[小柔默认状态CH]。', output)
                self.assertEqual(['角色-测试站位'], report['layout_name_map'][0]['catalog_names'])
                self.assertEqual('2.26.5', report['workflow_version'])
                self.check_immutable(output)

    def test_current_plan_forbids_english_asset_suffixes_and_keeps_ch_only_in_reference(self):
        self.plan['version'] = '2.26.3'
        for suffix in ('CH', 'SC', 'PR', 'SE', '-v2', '-final', '-机位A'):
            with self.subTest(suffix=suffix):
                self.plan['layouts'][0]['asset_name'] = '场景-测试站位' + suffix
                with self.assertRaisesRegex(ValueError, 'ENGLISH_SUFFIX_FORBIDDEN'):
                    M.render(self.source, self.plan, self.base, 'pending')
        self.plan['layouts'][0]['asset_name'] = '场景-测试站位'
        self.approve()
        output, report = M.render(self.source, self.plan, self.base, 'final')
        self.assertIn('站位参考图是@[测试站位CH]。', output)
        self.assertTrue(report['verified_files'][0]['path'].endswith('场景-测试站位.png'))
        self.check_immutable(output)

    def test_final_layout_rejects_english_filename_suffix_and_portrait_or_square(self):
        from PIL import Image
        self.approve()
        asset = self.plan['layouts'][0]
        source_path = self.base / asset['path']
        invalid_path = self.base / '场景-测试站位CH.png'
        invalid_path.write_bytes(source_path.read_bytes())
        asset['path'] = invalid_path.name
        with self.assertRaisesRegex(ValueError, 'ENGLISH_SUFFIX_FORBIDDEN'):
            M.render(self.source, self.plan, self.base, 'final')
        asset['path'] = source_path.name
        for size in ((8, 12), (8, 8)):
            with self.subTest(size=size):
                Image.new('RGB', size, 'white').save(source_path)
                asset['sha256'] = M.sha256(source_path.read_bytes())
                with self.assertRaisesRegex(ValueError, 'LAYOUT_MUST_BE_LANDSCAPE'):
                    M.render(self.source, self.plan, self.base, 'final')


if __name__ == '__main__':
    unittest.main()
