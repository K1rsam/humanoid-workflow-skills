import copy
import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILDER = (
    ROOT
    / ".agents"
    / "skills"
    / "18-soulink-v28-export"
    / "scripts"
    / "build_natural_timeline.py"
)
SPEC = importlib.util.spec_from_file_location("soulink_station_builder", BUILDER)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class ScriptDerivedStationTests(unittest.TestCase):
    def test_entry_endpoint_comes_from_screenplay_action(self):
        scene = {
            "location": "断崖瀑布山林日间状态",
            "interior": "外",
            "cast": ["萧凌霜", "小柔"],
            "cast_assets": ["萧凌霜素裙状态", "小柔默认状态"],
            "initial_states": {
                "萧凌霜": {"zone": "交流区左侧", "source_evidence": []},
                "小柔": {"zone": "交流区右侧", "source_evidence": []},
            },
        }
        prompt = (
            "萧凌霜素裙状态@[萧凌霜素裙状态CH]骑白马冲出山林，勒马停在断崖前，"
            "小柔默认状态@[小柔默认状态CH]骑马紧紧跟随。"
        )
        beat = {"source_prompt": prompt, "visual_actors": ["萧凌霜素裙状态", "小柔默认状态"]}
        state = MODULE.make_scene_state(scene)
        MODULE.seed_opening_state(state, scene, beat)
        station, audit = MODULE.serialize_station(scene, state, [beat], continuation=False)
        self.assertIn("在后方山林来路（尚未入场）", station)
        self.assertNotIn("进入并落位", station)
        self.assertNotIn("镜头1", station)
        self.assertIn("断崖前", state["萧凌霜素裙状态"]["entry_endpoint"])
        self.assertNotRegex(station, r"中央行动带|左前侧|右前侧|交流区")
        self.assertNotRegex(station, r"参考图|按图|图中站位")
        self.assertEqual(audit["entry_without_endpoint"], 0)

    def test_unstated_left_right_stays_explicitly_unstated(self):
        scene = {
            "location": "顾府客厅日间状态",
            "interior": "内",
            "cast": ["顾飞"],
            "cast_assets": ["顾飞默认状态"],
            "initial_states": {"顾飞": {"zone": "交流区左侧", "source_evidence": []}},
        }
        prompt = "顾飞默认状态@[顾飞默认状态CH]走进客厅。"
        beat = {"source_prompt": prompt, "visual_actors": ["顾飞默认状态"]}
        state = MODULE.make_scene_state(scene)
        MODULE.seed_opening_state(state, scene, beat)
        station, _audit = MODULE.serialize_station(scene, state, [beat], continuation=False)
        self.assertIn("尚未入场", station)
        self.assertNotRegex(station, r"左前侧|右前侧|左后侧|右后侧")

    def test_character_state_text_cannot_be_captured_as_hand_prop(self):
        scene = {
            "location": "营地帐篷内清晨状态",
            "interior": "内",
            "cast": ["顾飞", "萧凌霜"],
            "cast_assets": ["顾飞默认状态", "萧凌霜龙袍状态"],
        }
        state = MODULE.make_scene_state(scene)
        prompt = (
            "顾飞默认状态@[顾飞默认状态CH]抱着胳膊站在"
            "萧凌霜龙袍状态@[萧凌霜龙袍状态CH]身旁。"
        )
        MODULE.infer_actor_state(state, "顾飞默认状态", prompt, scene)
        self.assertEqual("", state["顾飞默认状态"]["hand_prop"])
        station, _audit = MODULE.serialize_station(
            scene,
            state,
            [{"source_prompt": prompt, "visual_actors": ["顾飞默认状态", "萧凌霜龙袍状态"]}],
            continuation=False,
        )
        self.assertNotRegex(station, r"持有[^；]*(?:状态@|@\[[^\]]*$)")

    def test_visible_station_is_positional_without_losing_backend_prop_or_pose(self):
        state = {
            '甲默认状态': {'present': True, 'landmark': '门内', 'pose': '坐姿',
                         'facing': '朝门外', 'hand_prop': '茶杯', 'contact': '左手扶桌'},
            '乙默认状态': {'present': True, 'landmark': '甲默认状态@[甲默认状态CH]右侧',
                         'pose': '站立', 'facing': '朝甲', 'hand_prop': '', 'contact': '双脚着地'},
        }
        before = copy.deepcopy(state)
        beats = [{'visual_actors': list(state), 'source_prompt': '甲坐在门内，乙在甲右侧。'}]
        station, _audit = MODULE.serialize_station({'location': '堂屋'}, state, beats, continuation=True)
        self.assertEqual(before, state)
        self.assertIn('在门内', station)
        self.assertIn('右侧', station)
        self.assertNotRegex(station, r'坐姿|站立|朝门外|茶杯|扶桌|双脚|承接上一|后续只按')


if __name__ == "__main__":
    unittest.main()
