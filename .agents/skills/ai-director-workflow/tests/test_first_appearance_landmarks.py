from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from continuity_edit_gate import evaluate_project


class FirstAppearanceLandmarkTests(unittest.TestCase):
    def evaluate(self, prompt_plan, enabled):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            state.mkdir()
            config = {"first_appearance_landmarks_required": True} if enabled else {}
            (state / "project_config.json").write_text(
                json.dumps(config, ensure_ascii=False), encoding="utf-8",
            )
            (state / "prompt_plan.json").write_text(
                json.dumps(prompt_plan, ensure_ascii=False), encoding="utf-8",
            )
            (state / "segment_map.json").write_text(
                json.dumps({"segments": []}, ensure_ascii=False), encoding="utf-8",
            )
            return evaluate_project(folder)

    def test_station_and_shot_local_landmarks_pass(self):
        plan = {
            "segments": [{
                "segment_id": "S1",
                "first_appearance_landmarks": [
                    {"character": "甲", "shot": 1, "landmark": "桌边", "mode": "STATION"},
                    {"character": "乙", "shot": 2, "landmark": "门框内侧", "mode": "SHOT_LOCAL"},
                    {"character": "丙", "shot": 3, "landmark": "右侧走廊", "mode": "ENTRY_PATH"},
                ],
                "first_appearance_expected": [
                    "甲|1|桌边|STATION",
                    "乙|2|门框内侧|SHOT_LOCAL",
                    "丙|3|右侧走廊|ENTRY_PATH",
                ],
                "direct_prompt": (
                    "站位锁定：甲站在桌边。\n"
                    "镜头1：近景拍甲。\n"
                    "镜头2：乙停在门框内侧。\n"
                    "镜头3：丙从右侧走廊入场。"
                ),
            }],
        }
        result = self.evaluate(plan, True)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["first_appearance_landmark_issues"])

    def test_missing_station_landmark_fails(self):
        plan = {
            "segments": [{
                "segment_id": "S1",
                "first_appearance_landmarks": [
                    {"character": "甲", "shot": 1, "landmark": "桌边", "mode": "STATION"},
                ],
                "first_appearance_expected": [
                    {"character": "甲", "shot": 1, "landmark": "桌边", "mode": "STATION"},
                ],
                "direct_prompt": "站位锁定：甲站在门边。\n镜头1：近景拍甲。",
            }],
        }
        result = self.evaluate(plan, True)
        issues = result["first_appearance_landmark_issues"]
        self.assertEqual("FAIL", result["status"])
        self.assertEqual("FIRST_APPEARANCE_LANDMARK_MISSING", issues[0]["code"])

    def test_missing_shot_local_landmark_fails(self):
        plan = {
            "segments": [{
                "segment_id": "S1",
                "first_appearance_landmarks": [
                    {"character": "乙", "shot": 2, "landmark": "门框内侧", "mode": "SHOT_LOCAL"},
                ],
                "first_appearance_expected": ["乙|2|门框内侧|SHOT_LOCAL"],
                "direct_prompt": "站位锁定：甲站在桌边。\n镜头2：乙入画。",
            }],
        }
        result = self.evaluate(plan, True)
        issues = result["first_appearance_landmark_issues"]
        self.assertEqual("FAIL", result["status"])
        self.assertEqual("FIRST_APPEARANCE_LANDMARK_MISSING", issues[0]["code"])

    def test_underreported_landmark_fails_expected_set(self):
        plan = {
            "segments": [{
                "segment_id": "S1",
                "first_appearance_landmarks": [
                    {"character": "甲", "shot": 1, "landmark": "桌边", "mode": "STATION"},
                ],
                "first_appearance_expected": [
                    "甲|1|桌边|STATION",
                    "乙|2|门框内侧|SHOT_LOCAL",
                ],
                "direct_prompt": "站位锁定：甲站在桌边。\n镜头2：乙停在门框内侧。",
            }],
        }
        result = self.evaluate(plan, True)
        reasons = {item.get("reason") for item in result["first_appearance_landmark_issues"]}
        self.assertEqual("FAIL", result["status"])
        self.assertIn("FIRST_APPEARANCE_EXPECTED_SET_MISMATCH", reasons)

    def test_disabled_contract_is_backward_compatible(self):
        plan = {"segments": [{"segment_id": "LEGACY", "direct_prompt": "镜头1：甲入画。"}]}
        result = self.evaluate(plan, False)
        self.assertEqual("SKIP", result["status"])
        self.assertEqual([], result["issues"])


if __name__ == "__main__":
    unittest.main()
