#!/usr/bin/env python3
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_direct_execution_semantics_v2_21_1 import evaluate_project, validate_text


def card(shot: str) -> str:
    return (
        "第1集｜场1-1｜片段1-1A\n\n"
        "【剧本核对区｜不参与抽卡】\n原文。\n\n"
        "【Seedance直接执行区｜整段复制】\n"
        "1-1A\n"
        "固定场景锚点：餐桌与门框保持固定。\n"
        f"镜头1：{shot}\n"
    )


class DirectExecutionSemanticsTests(unittest.TestCase):
    def test_natural_compact_prompt_and_asset_handles_pass(self):
        text = card(
            "林屿@[林屿CH]净单人近景，人物坐在餐桌左侧，右手已经自然落回桌沿；"
            "摄影机从近景缓慢推进到面部特写。"
        )
        self.assertEqual([], validate_text(text))

    def test_internal_position_slots_fail_but_character_handle_does_not(self):
        for leak in ("首现H3", "定位C2", "H4→C1", "首现H/C码", "定位H/C码"):
            with self.subTest(leak=leak):
                issues = validate_text(card(f"林屿@[林屿CH]近景，{leak}。"))
                self.assertTrue(any(i["code"] == "INTERNAL_POSITION_SLOT_LEAK" for i in issues), issues)

    def test_backend_enum_hash_phase_and_relative_terminal_leaks_fail(self):
        cases = {
            "MATCH_CONTINUE": "EDIT_INTERFACE_ENUM_LEAK",
            "EDITORIAL_CUT": "EDIT_INTERFACE_ENUM_LEAK",
            "SCENE_BREAK": "EDIT_INTERFACE_ENUM_LEAK",
            "canonical hash=abc": "CANONICAL_HASH_LEAK",
            "canonical_state_hash=abc": "CANONICAL_HASH_LEAK",
            "阶段=CONTACT": "INTERNAL_ACTION_PHASE_LEAK",
            "phase=RECOVERY": "INTERNAL_ACTION_PHASE_LEAK",
            "上卡已毕": "RELATIVE_TERMINAL_SHORTHAND_LEAK",
        }
        for leak, code in cases.items():
            with self.subTest(leak=leak):
                issues = validate_text(card(f"林屿近景，{leak}。"))
                self.assertTrue(any(i["code"] == code for i in issues), issues)

    def test_clean_single_cannot_execute_prop_handoff(self):
        issues = validate_text(card("林屿净单人近景，把钥匙递给肖文山。"))
        self.assertTrue(any(i["code"] == "CLEAN_SINGLE_PROP_TRANSFER_CONFLICT" for i in issues), issues)

    def test_relationship_single_may_show_handoff(self):
        issues = validate_text(
            card("林屿关系单人近景，肖文山虚焦肩外在画面右侧，林屿把钥匙递给肖文山。")
        )
        self.assertFalse(any(i["code"] == "CLEAN_SINGLE_PROP_TRANSFER_CONFLICT" for i in issues), issues)

    def test_clean_label_cannot_evade_handoff_gate_by_also_saying_ots(self):
        issues = validate_text(card("林屿净单人近景，不用过肩构图，把钥匙递给肖文山。"))
        self.assertTrue(any(i["code"] == "CLEAN_SINGLE_PROP_TRANSFER_CONFLICT" for i in issues), issues)

    def test_clean_single_cannot_also_have_foreground_shoulder(self):
        issues = validate_text(
            card("林屿单人近景，clean single无前景肩，肖文山虚焦前景肩第一次入镜位于门边。")
        )
        self.assertTrue(
            any(i["code"] == "CLEAN_SINGLE_FOREGROUND_SHOULDER_CONFLICT" for i in issues),
            issues,
        )
        clean = validate_text(card("林屿单人近景，clean single无前景肩，肖文山第一次入镜位于门边。"))
        self.assertFalse(
            any(i["code"] == "CLEAN_SINGLE_FOREGROUND_SHOULDER_CONFLICT" for i in clean),
            clean,
        )

    def test_clean_single_cannot_introduce_a_different_visible_character(self):
        issues = validate_text(
            card(
                "林屿@[林屿CH]单人近景，clean single无前景肩，"
                "肖文山@[肖文山CH]第一次入镜位于门边。"
            )
        )
        self.assertTrue(
            any(i["code"] == "CLEAN_SINGLE_OTHER_CHARACTER_APPEARANCE_CONFLICT" for i in issues),
            issues,
        )
        self_appearance = validate_text(
            card("林屿@[林屿CH]单人近景，clean single无前景肩，林屿@[林屿CH]第一次入镜位于门边。")
        )
        self.assertFalse(
            any(i["code"] == "CLEAN_SINGLE_OTHER_CHARACTER_APPEARANCE_CONFLICT" for i in self_appearance),
            self_appearance,
        )

    def test_single_closeup_wide_start_requires_explicit_transition(self):
        broken = validate_text(card("林屿净单人近景，中景起幅，林屿抬眼。"))
        self.assertTrue(any(i["code"] == "SINGLE_CLOSEUP_WIDE_START_CONFLICT" for i in broken), broken)
        fixed = validate_text(card("林屿净单人近景，中景起幅后摄影机缓慢推进到近景，林屿抬眼。"))
        self.assertFalse(any(i["code"] == "SINGLE_CLOSEUP_WIDE_START_CONFLICT" for i in fixed), fixed)
        fake = validate_text(card("林屿净单人近景，中景起幅，林屿推门后落入单人近景构图。"))
        self.assertTrue(any(i["code"] == "SINGLE_CLOSEUP_WIDE_START_CONFLICT" for i in fake), fake)

    def test_project_report_is_bound_to_formal_card(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "episodes/EP001/cards/1-1A.md"
            path.parent.mkdir(parents=True)
            path.write_text(card("林屿净单人近景，右手已经自然落回桌沿。"), encoding="utf-8")
            result = evaluate_project(root)
            self.assertEqual("PASS", result["status"], result)
            self.assertEqual("episodes/EP001/cards/1-1A.md", result["formal_artifacts"][0]["path"])
            self.assertEqual(64, len(result["formal_artifacts"][0]["sha256"]))


if __name__ == "__main__":
    unittest.main()
