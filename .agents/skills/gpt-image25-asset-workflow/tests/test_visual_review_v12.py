"""Synthetic fixtures exercise identity and evidence rules, not actual image quality."""
from copy import deepcopy
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from image_pixel_review import garment_sample
import validate_records as records
from visual_review import PROTOCOL, validate_visual_review


class VisualReviewV12(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.manifest = records.load(SKILL / 'examples/example_asset_manifest.json')
        self.manifest.update(review_protocol=PROTOCOL)
        self.manifest['style'].update(confirmed=True, confirmation_basis="测试")
        self.manifest["cast_review"]["status"] = "pass"
        self.manifest["costumes"][0].update(status="approved", approval_basis="测试")
        self.person = self.manifest['characters'][0]
        self.asset = self.manifest['assets'][0]
        self.asset.update(status="approved", approval_basis="测试")
        image = self.root / self.asset["export_name"]
        Image.new("RGB", (320, 180), (192, 163, 137)).save(image)
        self.final = dict(path=image.name, sha256=records.file_digest(image))
        self.asset["final_image"] = self.final
        self.master = dict(self.final, board_layout="five_view", hair_version="HAIR01",
                           face_regions=[[244, 19, 45, 42], [243, 106, 44, 39]],
                           hair_regions=[[236, 2, 64, 16], [237, 93, 64, 12]],
                           collar_regions=[[227, 68, 82, 19], [228, 154, 78, 21]])
        self.person.update(identity_master=self.master, role_tier="lead",
                           identity_status='approved', approval_basis='测试')
        self.quality = records.load(SKILL / 'examples/example_character_review.json')
        self.quality.update(passed=True, text_status='pass', inspection_level='image',
                            images=[dict(self.final, image_id='current')])
        for name in records.applicable_checks(self.quality):
            self.quality['checks'][name] = dict(status='pass', note=f"测试数据代表图像证据 {name}",
                                                 image_ids=['current'])
        self.ref = self.asset['canonical_name'] + 'CH'
        self.row = dict(reference=self.ref, asset_id=self.asset['asset_id'], role_tier='lead',
                        story_character_id=self.person['story_character_id'], identity_id=self.person['identity_id'],
                        hair_version='HAIR01', age_stage='adult',
                        casting_design=dict(keep='保留宽眉与方下颌', change='更换驼色长外套', hair='微卷短发'))
        self.visual = dict(sha256=self.final['sha256'], keep='保留宽眉与方下颌', change='更换驼色长外套',
                           panels=dict(front_body='正格锁骨以下完整', side_body='侧格外衣盖住膝盖',
                                       back='背格后发旋与鞋跟完整', front_face='正脸闭口没有遮挡',
                                       angled_face='斜侧露出耳下发丝'))
        for name, location, note in (
                ('thumbnail', '全身', '深色内搭露出领口'),
                ('native', '右上额角', '弯曲发丝末端有亮点'),
                ('cast', '正面眉尾', '宽眉压住上眼睑一线'),
                ('continuity', '侧身腰背', '驼色衣摆从背部垂落'),
                ('layout', '左一左二', '肩部起幅两边都没有下巴')):
            self.visual[name] = dict(location=location, observation=note, status='pass')
        self.quality['visual_review'] = self.visual
        self.save()

    def save(self):
        (self.root / self.asset['quality_record']).write_text(
            json.dumps(self.quality, ensure_ascii=False), encoding="utf-8")

    def test_formal_review_and_parent_approval(self):
        records.validate_manifest(self.manifest, self.root)
        records.check_standalone_batch(self.manifest, [self.row], self.root)
        records.validate_reviewed_parent(self.manifest, self.root, self.row)
        self.quality.update(passed=False)
        self.save()
        with self.assertRaisesRegex(records.RecordError, '母版验收未通过'):
            records.validate_reviewed_parent(self.manifest, self.root, self.row)
        self.asset['status'] = 'revision_needed'
        with self.assertRaisesRegex(records.RecordError, '停止相关衍生'):
            records.validate_reviewed_parent(self.manifest, self.root, self.row)

    def test_pending_or_unclear_evidence_cannot_be_released(self):
        self.visual['native']['status'] = 'unclear'
        self.quality.update(passed=False)
        self.assertFalse(records.validate_quality(self.quality, self.root)['image_passed'])
        self.quality.update(passed=True)
        with self.assertRaisesRegex(records.RecordError, "未通过"):
            records.validate_quality(self.quality, self.root)

    def test_evidence_needs_distinct_observations_and_current_image(self):
        for name in ("script_fidelity", "grooming", "asset_layout"):
            self.quality['checks'][name]['note'] = "模板化通过意见 123"
        with self.assertRaisesRegex(records.RecordError, '同图验收评语重复'):
            records.validate_quality(self.quality, self.root)

    def test_panel_crop_and_story_conflicts(self):
        for note in ('本图左两格均露出整头', '当前头像物件挡住嘴角', '本板发型与设计不符',
                     '成图未呈现棉层厚度', '实际立领与指定颜色不符'):
            with self.subTest(note=note):
                review = deepcopy(self.visual)
                review['panels']['side_body'] = note
                with self.assertRaisesRegex(ValueError, 'side_body'):
                    validate_visual_review(review, self.final["sha256"])
        self.row['casting_design']['change'] = '深蓝外套'
        with self.assertRaisesRegex(records.RecordError, '定稿 change'):
            records.check_standalone_batch(self.manifest, [self.row], self.root)

    def test_pilot_does_not_replace_formal_board(self):
        del self.visual['panels']
        validate_visual_review(self.visual, self.final['sha256'], row=self.row, pilot=True)
        with self.assertRaisesRegex(ValueError, '五视图'):
            validate_visual_review(self.visual, self.final['sha256'], row=self.row)
        with self.assertRaisesRegex(ValueError, '哈希'):
            validate_visual_review(self.visual, '0' * 64, row=self.row, pilot=True)

    def test_new_review_cannot_opt_out_of_signed_design(self):
        self.manifest.pop("review_protocol")
        with self.assertRaisesRegex(records.RecordError, '必须启用'):
            records.check_standalone_batch(self.manifest, [self.row], self.root)
        with self.assertRaisesRegex(records.RecordError, '必须启用'):
            records.validate_cast_images(self.manifest, {'cards': [], 'identities': []}, [],
                                         manifest_base=self.root, strict_review=True)

    def test_costume_repetition_and_oversized_lock(self):
        self.master["face_regions"][0][3] = 61
        with self.assertRaisesRegex(records.RecordError, '领区'):
            records.validate_manifest(self.manifest, self.root)
        self.master["face_regions"][0][3] = 42
        design = self.manifest['costumes'][0]['design']
        design.update(dict.fromkeys(design, '这是一件普通长外套'))
        with self.assertRaisesRegex(records.RecordError, '不同维度'):
            records.validate_manifest(self.manifest, self.root)

    def test_duplicate_master_refused(self):
        other = deepcopy(self.person)
        other["character_id"] = "same_person_alt"
        other['identity_version'] = 'v2'
        self.manifest['characters'].append(other)
        with self.assertRaisesRegex(records.RecordError, '发生漂移'):
            records.validate_manifest(self.manifest, self.root)

    def test_sampling_is_inspection_only(self):
        path = self.root / self.final['path']
        result = garment_sample(path, [12, 24, 48, 18], expected='23416d')
        self.assertEqual((result['status'], result['reason']), ('REVIEW', 'CHECK_GARMENT_COLOR'))
        self.assertTrue(result['visualReviewRequired'])
        self.assertEqual(result['median_rgb'], [192, 163, 137])
        self.assertEqual('PASS', garment_sample(path, [0, 0, 2, 2], expected='c0a389')['status'])
        self.assertEqual(records.file_digest(path), self.final['sha256'])
        with self.assertRaisesRegex(ValueError, '超出'):
            garment_sample(path, [310, 180, 48, 18])

    def test_one_anonymous_comparison_covers_pair_across_repeated_scenes(self):
        batch = {ref: dict(story_character_id=person, role_tier=tier)
                 for ref, person, tier in [('甲CH', 'one', 'lead'), ('乙CH', 'two', 'support'),
                                           ('甲换装CH', 'one', 'lead'), ('丙CH', 'three', 'minor')]}
        assets = {ref: {'final_image': {'sha256': str(i) * 64}} for i, ref in enumerate(batch)}
        comparisons = {ref: {asset['final_image']['sha256']} for ref, asset in assets.items()}
        cards = [dict(scene='1-1', segment=i, cast=[
            dict(id=batch[ref]['story_character_id'], ref=ref)
            for ref in (outfit, '乙CH', '丙CH')]) for i, outfit in enumerate(('甲CH', '甲换装CH'), 1)]
        with self.assertRaisesRegex(records.RecordError, '并看证据'):
            records._cast_comparisons(cards, batch, assets, comparisons)
        comparisons['乙CH'].add(assets['甲CH']['final_image']['sha256'])
        self.assertEqual(1, records._cast_comparisons(cards, batch, assets, comparisons))

    def test_lost_change_or_duplicate_hair_version_is_not_enough(self):
        second = deepcopy(self.asset)
        second.update(asset_id='new', canonical_name='出门装', quality_record='changed.json')
        second['bindings'][0]['hair_version'] = 'HAIR02'
        self.manifest['assets'].append(second)
        changed = dict(self.row, asset_id='new', reference='出门装CH', hair_version='HAIR02',
                       depends_on=[self.ref], hair_change_reason='调整服装')
        new_image = dict(path='new.png', sha256='1' * 64)
        second['final_image'] = new_image
        new_quality = deepcopy(self.quality)
        new_quality['images'] = [dict(new_image, image_id='current')]
        new_quality['visual_review']['sha256'] = new_image['sha256']
        def check():
            (self.root / 'changed.json').write_text(json.dumps(new_quality), encoding='utf-8')
            records.check_standalone_batch(self.manifest, [self.row, changed], self.root)
        with self.assertRaisesRegex(records.RecordError, '并排核对'):
            check()
        new_quality['images'].append(dict(self.final, image_id='source'))
        new_quality['checks']['identity_consistency']['image_ids'].append('source')
        with self.assertRaisesRegex(records.RecordError, '发型版次变化'):
            check()

    def test_animal_has_no_human_bindings(self):
        row = dict(reference=self.ref, asset_id=self.asset['asset_id'], board_layout='animal',
                   asset_kind='animal')
        self.asset.update(asset_kind='animal', stage='animal', bindings=[])
        self.quality.update(asset_kind='animal', stage='animal', has_people=False, bindings=[])
        del self.quality['visual_review']
        for key, item in self.quality['checks'].items():
            if key not in records.applicable_checks(self.quality):
                item.update(status='na', image_ids=[], note="非人物")
        self.save()
        records.validate_manifest(self.manifest, self.root)
        records.check_standalone_batch(self.manifest, [row], self.root)
        self.asset.update(asset_kind='character')
        with self.assertRaisesRegex(records.RecordError, '动物'):
            records.check_standalone_batch(self.manifest, [row], self.root)


if __name__ == '__main__':
    unittest.main()
