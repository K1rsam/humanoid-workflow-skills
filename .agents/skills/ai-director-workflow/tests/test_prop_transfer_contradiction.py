from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from prompt_control_budget_gate import evaluate_text


class PropTransferContradictionTests(unittest.TestCase):
    def test_transfer_and_unchanged_holder_fail(self):
        cases = (
            "甲把资料塞回乙怀里，但本人资料不换手。",
            "甲把资料递给乙，持有人不变。",
            "甲把文件塞过去，仍由原人持有。",
            "乙接过文件，但持有人不变。",
        )
        for body in cases:
            with self.subTest(body=body):
                result = evaluate_text(f"时长：3秒\n镜头1：{body}", 3, character_names=["甲", "乙"])
                codes = {item["code"] for item in result["issues"]}
                self.assertIn("PROP_TRANSFER_NO_CHANGE_CONTRADICTION", codes)

    def test_non_transfer_observation_and_guard_pass(self):
        text = "时长：3秒\n镜头1：甲低头看资料并护住文件，资料仍由原人持有。"
        result = evaluate_text(text, 3, character_names=["甲"])
        codes = {item["code"] for item in result["issues"]}
        self.assertNotIn("PROP_TRANSFER_NO_CHANGE_CONTRADICTION", codes)

    def test_distinct_prop_transfer_with_own_material_hold_passes(self):
        cases = (
            "甲把方案丙塞回乙怀里，本人资料不换手。",
            "甲把打印资料还给乙，本人资料仍由原人持有。",
            "甲把对方给的材料退回，本人资料持有人不变。",
        )
        for body in cases:
            with self.subTest(body=body):
                result = evaluate_text(f"时长：3秒\n镜头1：{body}", 3, character_names=["甲", "乙"])
                codes = {item["code"] for item in result["issues"]}
                self.assertNotIn("PROP_TRANSFER_NO_CHANGE_CONTRADICTION", codes)

    def test_same_own_material_transfer_fails(self):
        text = "时长：3秒\n镜头1：甲把本人资料递给乙，本人资料不换手。"
        result = evaluate_text(text, 3, character_names=["甲", "乙"])
        codes = {item["code"] for item in result["issues"]}
        self.assertIn("PROP_TRANSFER_NO_CHANGE_CONTRADICTION", codes)


if __name__ == "__main__":
    unittest.main()
