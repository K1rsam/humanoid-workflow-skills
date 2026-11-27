"""Behavioral regressions: v21 content replaces lighting, not the storyboard template."""
import copy
import unittest

from tests import test_soulink_storyboard_format_v2_22_6 as format_fixture

BUILDER = format_fixture.BUILDER
VALIDATOR = format_fixture.VALIDATOR


class LightingV21Tests(unittest.TestCase):
    def test_new_warm_look_uses_original_template_without_numeric_light_table(self):
        fixture = format_fixture.SoulinkStoryboardFormatV233Tests().fixture()
        fixture[0]['fragments'] = fixture[0]['fragments'][:1]
        fragment = fixture[0]['fragments'][0]
        fragment['prefix'] = 'Seedance 2.5，9:16竖屏。真人实拍电影质感，自然皮肤与真实织物响应，暖白明亮的林间氛围。'
        light = '侧后方暖白日光照亮萧凌霜的肩线，面部暗侧保留体积，林间背景亮暗稳定。'
        fragment['timeline'][0]['prompt'] += light
        before = copy.deepcopy(fixture)
        text, count, shots = BUILDER.render_storyboard_document(fixture, '测试')
        self.assertEqual([], VALIDATOR.validate_text(text))
        self.assertEqual(before, fixture)
        self.assertEqual((1, 1), (count, shots))
        self.assertIn('时长：4秒\n日 外\n片段正文：', text)
        self.assertIn('0-4秒：\n镜头1：', text)
        self.assertIn(light, text)
        self.assertIn('前缀：全程无BGM，无字幕。' + fragment['prefix'], text)
        self.assertNotIn('\n光影：', text)
        self.assertNotIn('主辅光比', text)
        self.assertNotIn('5600K', text)

    def test_export_does_not_replace_approved_lighting_or_dialogue(self):
        prefix = '3D风格，CG渲染，已定墨绿配色，门边局部暖光。'
        self.assertEqual(prefix, BUILDER.apply_scene_lighting(prefix, {'prompt': '错误的冷月光'}))
        fixture = format_fixture.SoulinkStoryboardFormatV233Tests().fixture()
        fragment = fixture[0]['fragments'][0]
        fragment['prefix'] = prefix
        fragment['timeline'][0]['prompt'] = '萧凌霜@[萧凌霜素裙状态CH]低声说：“我眼睛一亮。”现有窗光在可见角膜形成倒影，虹膜保留既定底色。'
        text, _, _ = BUILDER.render_storyboard_document(fixture, '测试')
        self.assertIn('“我眼睛一亮。”', text)
        self.assertIn('现有窗光在可见角膜形成倒影', text)
        self.assertIn(prefix, text)

    def test_unknown_scene_does_not_invent_moon_window_or_numeric_lights(self):
        for scene in ({'location': '军营', 'period': '夜', 'interior': '外'},
                      {'location': '密室', 'period': '待确认', 'interior': '内'}):
            self.assertEqual('', BUILDER.scene_lighting_profile(scene)['prompt'])
            self.assertEqual('', BUILDER.light_for(scene))

    def test_same_location_keeps_distinct_lighting_states(self):
        lit = {'location': '客厅', 'period': '夜', '_lighting_profile': {'prompt': '壁灯照亮桌面。'}}
        dark = {'location': '客厅', 'period': '夜', '_lighting_profile': {'prompt': '停电后仅门缝透入弱光。'}}
        before = copy.deepcopy([lit, dark])
        self.assertNotEqual(BUILDER.scene_lighting_profile(lit)['prompt'], BUILDER.scene_lighting_profile(dark)['prompt'])
        self.assertEqual(before, [lit, dark])

    def test_fragment_cannot_silently_overwrite_later_card_lighting(self):
        with self.assertRaisesRegex(ValueError, '不得覆盖'):
            BUILDER.fragment_source_prefix([{'source_prefix': '暖亮客厅。'}, {'source_prefix': '停电后暗室。'}])
        prefix = '暖亮客厅。'
        self.assertEqual(prefix, BUILDER.fragment_source_prefix([{'source_prefix': prefix}, {'source_prefix': prefix}]))

    def test_missing_and_retired_lighting_are_returned_upstream(self):
        for prefix in ('', BUILDER.GENERIC_LIGHTING):
            with self.assertRaises(ValueError):
                BUILDER.apply_scene_lighting(prefix, {})

    def test_asset_media_stays_separate_and_does_not_add_era_or_ethnicity(self):
        live = BUILDER.asset_style_prefix({'mode': 'live_action'}, {}, '人物')
        self.assertNotIn('古装', live)
        self.assertNotIn('东亚', live)
        self.assertNotIn('BJD', live)
        bjd = {'mode': '3D厚涂 BJD'}
        self.assertIn('BJD', BUILDER.asset_style_prefix(bjd, {}, '人物'))
        self.assertNotIn('BJD', BUILDER.asset_style_prefix(bjd, {}, '场景'))
        self.assertNotIn('皮肤', BUILDER.asset_style_prefix(bjd, {}, '道具'))
        self.assertNotIn('BJD', BUILDER.asset_style_prefix({'mode': '3D'}, {}, '人物'))

    def test_approved_asset_texture_is_preserved(self):
        approved = '3D墨绿厚涂场景，石面保留哑光纹理。'
        self.assertEqual(approved, BUILDER.asset_style_prefix({'asset_style_prefixes': {'场景': approved}}, {}, '场景'))


if __name__ == '__main__':
    unittest.main()
