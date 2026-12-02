"""Realistic casts: first-episode casting, multiple looks, and a younger timeline."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import text_handoff as h


class TestFeaturedCasting(unittest.TestCase):
    def setUp(self):
        self.ref = "田宁厂服CH"
        self.face = "田宁探亲装CH"
        self.person = {"id": "tian", "aliases": ["田宁"], "refs": [self.ref, self.face]}
        self.cast = {"identities": [self.person],
                     "sources": [{"id": "tian", "line": 4, "kind": "visible", "quote": "田宁已成年，拿出工作证。"}]}
        row = dict(story_character_id="tian", identity_id="tian-adult", figure_profile="adult_glamour_female",
                   role_tier="女主", age="24–29", age_stage="adult", prompt="主体为年轻女性。", episodes=[1])
        self.queue = [dict(row, reference=self.ref, depends_on=[]),
                      dict(row, reference=self.face, depends_on=[self.ref])]
        self.choice = dict(references=[self.ref,self.face], figure_profile="adult_glamour_female",
                           reason="厂服的收省与探亲大衣的驳领分别服务生产和团圆两场。", age_origin="casting", source_line=4)
        self.cfg = dict(episodes=[1],asset_medium="live_action",image_aesthetic_profile="project",
                        featured_casting={"decisions": [self.choice]})

    def validate(self):
        h.validate_featured_casting(self.cfg, self.queue, self.cast)

    def test_life_realism_explicit_selection_survives_costume_change(self):
        self.validate()
        self.queue[1]["figure_profile"] = "general"
        with self.assertRaisesRegex(ValueError, "预审选型"):
            self.validate()
        self.choice["references"].pop()
        with self.assertRaisesRegex(ValueError, "漏列|同人同龄"):
            self.validate()

    def test_each_same_age_outfit_reaches_one_selected_body_master(self):
        self.queue[1]["depends_on"] = []
        with self.assertRaisesRegex(ValueError, "共同的已选身形母版"):
            self.validate()
        intermediate = dict(self.queue[0],reference="田宁春日母版CH",depends_on=[self.ref])
        self.queue.append(intermediate)
        self.queue[1]["depends_on"] = [intermediate["reference"]]
        self.choice["references"].append(intermediate["reference"])
        self.validate()

    def test_no_selected_profile_must_still_match_directors_earlier_choices(self):
        for row in self.queue:
            row["figure_profile"] = "general"
        with self.assertRaisesRegex(ValueError, "预审选型"):
            self.validate()
        self.cfg["featured_casting"] = {"decisions": [], "empty_reason": "全部为生活写实角色。"}
        with self.assertRaisesRegex(ValueError, "漏列"):
            self.validate()
        self.cfg["asset_medium"] = "3d"
        self.validate()

    def test_casting_age_cannot_supply_unconfirmed_role_adulthood(self):
        src = self.cast["sources"][0]
        for quote in ["田宁是工厂会计，拿出工作证。", "田宁：我妹妹今年26岁。", "田宁：我26岁时从厂里辞职。"]:
            src["quote"] = quote
            with self.subTest(quote=quote), self.assertRaisesRegex(ValueError, "故事角色成年"):
                self.validate()
        src["quote"] = "田宁是工厂会计，拿出工作证。"
        self.choice["adult_role_confirmation"] = "饰演田宁这个角色的演员已成年。"
        with self.assertRaisesRegex(ValueError, "故事角色成年"):
            self.validate()
        self.choice["adult_role_confirmation"] = "本剧预审已确认田宁这个角色已成年，演出设定为24–29岁。"
        self.validate()
        src["quote"] = "田宁十六岁，向工厂会计打听消息。"
        with self.assertRaisesRegex(ValueError, "未成年"):
            self.validate()

    def test_age_origin_script_and_specific_general_look(self):
        self.cast["sources"][0]["quote"] = "田宁，二十六岁，回厂登记。"
        self.choice["age_origin"] = "script"
        with self.assertRaisesRegex(ValueError, "年龄/选角范围"):
            self.validate()
        for row in self.queue:
            row["age"] = 26
        self.validate()
        child = dict(self.queue[0],reference="田宁童年CH",age=10,age_stage="child",figure_profile="minor",
                     identity_id="tian-child", depends_on=[self.ref])
        self.queue.append(child)
        self.cfg["featured_casting"]["decisions"].append(dict(references=[child["reference"]],figure_profile="general",
                                                              reason="童年回忆里田宁穿学校校服。"))
        self.validate()

    def test_old_house_style_cannot_stand_in_for_individual_choices(self):
        self.choice.update(figure_profile="general",reason="本剧选择生活写实造型，年龄取原文可证阶段，采用自然身形。")
        for row in self.queue:
            row.update(figure_profile="general",role_tier=None,prompt="棉麻套装。")
        with self.assertRaisesRegex(ValueError, "逐人"):
            self.validate()
        self.cfg["featured_casting"] = {"decisions":[],"empty_reason":"只见办公室人员。"}
        self.cast["sources"][0]["quote"] = "田宁，26岁，女主，拿起工牌。"
        with self.assertRaisesRegex(ValueError, "漏列"):
            self.validate()
        self.cast["sources"][0]["quote"] = "田宁，16岁，女主，带着书包进校门。"
        for row in self.queue:
            row.update(age=16,age_stage="teen")
        self.cfg["featured_casting"]["empty_reason"] = "首场仅有未成年的田宁上学。"
        self.validate()

    def test_age_in_cast_bio_and_preposed_description(self):
        self.choice.update(age_origin="script")
        for row in self.queue:
            row["age"] = 26
        for quote in ["26岁的田宁走到柜台。","田宁，女，26岁，回厂登记。"]:
            self.cast["sources"][0]["quote"] = quote
            with self.subTest(quote=quote):
                self.validate()

    def test_correct_scope_with_no_relevant_cast(self):
        self.cfg["featured_casting"] = {"decisions": [], "empty_reason":"这段以两位男同事的交接班为主。"}
        h.validate_featured_casting(self.cfg, [], {"identities": [], "sources": []})
        self.cfg.pop("featured_casting")
        with self.assertRaisesRegex(ValueError, "featured_casting"):
            self.validate()
