from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_validate import (
    _has_recognizable_movement,
    _needs_performance_warning,
    _reference_status_is_known,
)


class QaValidateHeuristicTests(unittest.TestCase):
    def test_compact_camera_vocabulary_is_recognized(self):
        for token in ("起幅", "落幅", "守", "到位", "定位", "首现"):
            with self.subTest(token=token):
                self.assertTrue(_has_recognizable_movement(f"镜头1：中近景同侧{token}人物。"))

    def test_ordinary_closeup_without_dialogue_has_no_performance_warning(self):
        line = "镜头1：单人近景，同侧起幅，守人物到位后落幅。"
        self.assertFalse(_needs_performance_warning(line))

    def test_dialogue_with_delivery_has_no_performance_warning(self):
        lines = (
            "镜头1：单人近景，甲直接说：现在出发。",
            "镜头1：中近景，乙平稳说：我已经准备好。",
            "镜头1：近景，丙稍快说，尾音收紧：“别回头。”",
        )
        for line in lines:
            with self.subTest(line=line):
                self.assertFalse(_needs_performance_warning(line))

    def test_explicit_reaction_without_performance_still_warns(self):
        self.assertTrue(_needs_performance_warning("镜头1：甲的反应近景，固定机位。"))
        self.assertFalse(_needs_performance_warning("镜头2：三人反应近景，表情分层可读。"))
        self.assertFalse(_needs_performance_warning("镜头3：乙反应近景，一噎后不情不愿地点头。"))

    def test_structure_only_reference_statuses_are_current(self):
        self.assertTrue(_reference_status_is_known("CONFIRMED_FOR_STRUCTURE_ONLY"))
        self.assertTrue(_reference_status_is_known("STRUCTURE_MATERIAL_ONLY"))


if __name__ == "__main__":
    unittest.main()
