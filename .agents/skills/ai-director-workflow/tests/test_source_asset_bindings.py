"""Source-to-shot regression cases for independent action subjects and carried props."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from source_asset_bindings import candidates, source_context, source_exemption, validate_action_bindings


SOURCE = """第1集
1-1 日 外 门口
△老板摸出手机，给来客看名片。
△走在后头的人回头看看门口，前头的同伴叫走他。
△店员指向来客手里那张地契示意。
来客：要带地契和手机吗？
△只听镜外传来取钥匙的声音。
△画外的老板递出信封，镜内只见空门。
"""
RENDER = """第1集
1-1
场景：场景-门口日
人物：角色-老板常服、角色-来客群像
道具：道具-老板手机、道具-名片、道具-许家地契
片段1
时长：12秒
门口是@[门口日SC]。
0-4秒：
镜头1：老板@[老板常服CH]摸出手机@[老板手机PR]，朝来客递出名片@[名片PR]。
4-8秒：
镜头2：后排来客@[来客群像CH]回头看屋瓦；前头同伴@[来客群像CH]叫走他。
8-12秒：
镜头3：手部近景，店员的手指向来客手里的地契@[许家地契PR]。
"""
QUEUE = [dict(reference=ref,episodes=[1]) for ref in ("老板手机PR","名片PR","来客群像CH","许家地契PR")]


def fact(line, term, kind, ref, shot, surface, beat):
    return dict(episode=1,line=line,source_scene="1-1",term=term,quote=SOURCE.splitlines()[line-1],
                source_kind=kind,kind="visible",ref=ref,
                shots=[dict(scene="1-1",segment=1,shot=shot,surface=surface,beat=beat)])


class TestActionBindings(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source=Path(temp.name)/"source.txt"
        self.source.write_text(SOURCE,encoding="utf8")
        self.actions=[
            fact(3,"手机","PR","老板手机PR",1,"手机","摸出"),
            fact(3,"名片","PR","名片PR",1,"名片","递出"),
            fact(4,"走在后头的人","CH","来客群像CH",2,"后排来客","回头看"),
            fact(4,"前头的同伴","CH","来客群像CH",2,"前头同伴","叫走"),
            fact(5,"地契","PR","许家地契PR",3,"地契","指向"),
            dict(episode=1,line=8,source_scene="1-1",term="信封",quote=SOURCE.splitlines()[7],
                 source_kind="PR",kind="offscreen",reason="交接在镜外，镜内只有门口。")]

    def check(self, rendered=RENDER, actions=None, queue=QUEUE, *, offline=False):
        return validate_action_bindings(dict(action_bindings=self.actions if actions is None else actions,
            identities=[dict(id="来客", refs=["来客群像CH"])],
            sources=[dict(id="来客", line=4, kind="visible")]),
            rendered,queue,source_path=None if offline else self.source)

    def test_original_and_offline_packet(self):
        self.assertEqual(self.check(),self.check(offline=True))
        lines,where,_=source_context(self.source,{1})
        result=candidates(lines,where)
        self.assertEqual(result[4],{"走在后头的人":"CH","前头的同伴":"CH"})
        self.assertNotIn(6,result)

    def test_removed_action_and_wrong_owner_even_when_other_checks_self_consistent(self):
        self.assertRaisesRegex(ValueError,"尚未判定",self.check,actions=[])
        self.assertRaisesRegex(ValueError,"手机",self.check,actions=self.actions[1:])
        self.assertRaisesRegex(ValueError,"地契",self.check,actions=self.actions[:4]+self.actions[5:])
        self.assertRaisesRegex(ValueError,"来客群像",self.check,RENDER.replace("后排来客@[来客群像CH]","画内有老板@[老板常服CH]，后排的人"))

    def test_header_other_shot_dialogue_and_wrong_placement_cannot_replace_shot_binding(self):
        bad=RENDER.replace("摸出手机@[老板手机PR]","摸出手机")
        bad=bad.replace("门口是@[门口日SC]。","门口是@[门口日SC]。\n手机是@[老板手机PR]。")
        bad=bad.replace("手部近景，","手部近景，手机@[老板手机PR]在一旁，")
        for replacement in ["摸出手机","摸出手机，说：“手机@[老板手机PR]”","摸出手机。底图中是手机@[老板手机PR]"]:
            self.assertRaisesRegex(ValueError,"镜内动作旁缺",self.check,bad.replace("摸出手机",replacement))
        self.assertRaisesRegex(ValueError,"场头",self.check,RENDER.replace("、道具-许家地契",""))
        self.assertRaisesRegex(ValueError,"漏登",self.check,queue=[{**r,"episodes":[]} if r["reference"]=="老板手机PR" else r for r in QUEUE])

    def test_source_exemption_and_focus(self):
        bad=copy.deepcopy(self.actions)
        bad[0].update(kind="mention",reason="这里只是听说")
        bad[0].pop("ref");bad[0].pop("shots")
        self.assertRaisesRegex(ValueError,"不能豁免",self.check,actions=bad)
        bad=copy.deepcopy(self.actions);bad[0]["quote"]="假装摸出新手机"
        self.assertRaisesRegex(ValueError,"正本不符",self.check,actions=bad)
        self.assertRaisesRegex(ValueError,"另一个人",self.check,RENDER.replace("镜头2：","镜头2：眼平面部近景，画内有老板@[老板常服CH]，"))

    def test_visible_phone_and_different_offscreen_witness(self):
        self.assertFalse(source_exemption("小王掏出手机，门外只听到司机说话", "手机", "offscreen"))
        self.assertFalse(source_exemption("小王掏出手机。司机说没有带手机", "手机", "mention"))
        self.assertTrue(source_exemption("只听镜外有人递出信封", "信封", "offscreen"))
        self.assertTrue(source_exemption("小王没有拿出手机", "手机", "mention"))

    def test_spoken_words_and_physical_stage_directions(self):
        lines=["小王（摸出手机）：你说的地契在哪？","小王：你说你摸出手机，钥匙也给他了。",
               "动作：小王拿起扫帚。", "小王：来了。（摸出手机）"]
        hits=candidates(lines,{n:(1,1) for n in range(1,5)})
        self.assertEqual(hits,{1:{"手机":"PR"},3:{},4:{"手机":"PR"}})
        # An embedded action in the setting can be covered by its existing SC.
        old=self.source.read_text('utf8')
        self.source.write_text(old+"△来客翻开墙上固定的检修盖。",encoding="utf8")
        item=fact(3,"名片","detail","门口日SC",1,"检修盖","翻开")
        item.update(line=9,term="检修盖",quote="来客翻开墙上固定的检修盖。")
        pictured = RENDER.replace("老板@[老板常服CH]摸出","来客翻开墙上固定的检修盖。老板@[老板常服CH]摸出")
        queue=QUEUE+[dict(reference="门口日SC",episodes=[1]),dict(reference="车间夜SC",episodes=[1])]
        self.check(pictured,self.actions+[item],queue)
        two_locations=pictured.replace("场景：场景-门口日","场景：场景-门口日、场景-车间夜")
        actual_shop=two_locations.replace("镜头1：","镜头1：车间@[车间夜SC]，")
        self.assertRaisesRegex(ValueError,"实际场景",self.check,actual_shop,self.actions+[item],queue)
        ambiguous=two_locations.replace("门口是@[门口日SC]。","门口是@[门口日SC]。\n车间是@[车间夜SC]。")
        self.assertRaisesRegex(ValueError,"实际场景",self.check,ambiguous,self.actions+[item],queue)
        self.check(ambiguous.replace("镜头1：","镜头1：门口@[门口日SC]，"),self.actions+[item],queue)

    def test_specific_object_class_and_additional_handling_verbs(self):
        lines=["他抽走身边的合同。","掌柜（取出钥匙）：出来。"]
        self.assertEqual(candidates(lines,{1:(1,1),2:(1,1)}),{1:{"合同":"PR"},2:{"钥匙":"PR"}})
        wrong=copy.deepcopy(self.actions);wrong[0]["ref"]="名片PR"
        bad=RENDER.replace("手机@[老板手机PR]","手机@[名片PR]")
        self.assertRaisesRegex(ValueError,"不同类别",self.check,bad,wrong)
