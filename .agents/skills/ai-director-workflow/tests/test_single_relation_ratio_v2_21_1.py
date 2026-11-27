#!/usr/bin/env python3
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_single_relation_ratio_v2_20_11 import audit


def prompt(relation_line: str) -> str:
    shots = [
        "镜头1：甲@[甲CH]净单人近景，甲看向乙。",
        "镜头2：乙@[乙CH]净单人近景，乙收紧下颌。",
        "镜头3：甲@[甲CH]净单人近景，甲停顿。",
        "镜头4：乙@[乙CH]净单人近景，乙抬眼。",
        f"镜头5：{relation_line}",
    ]
    return (
        "第1集｜场1-1｜片段1-1A\n\n"
        "【Seedance直接执行区｜整段复制】\n"
        "站位锁定：甲@[甲CH]在桌左；乙@[乙CH]在桌右。\n"
        + "\n".join(shots)
        + "\n"
    )


class SingleRelationCompactGrammarTests(unittest.TestCase):
    def run_audit(self, relation_line: str) -> dict:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        formal = root / "episodes/EP001/cards/1-1A.md"
        formal.parent.mkdir(parents=True)
        formal.write_text(prompt(relation_line), encoding="utf-8")
        inventory = root / "state/asset_inventory.txt"
        inventory.parent.mkdir(parents=True)
        inventory.write_text("人物：@[甲CH] @[乙CH]\n", encoding="utf-8")
        return audit(root, inventory, None)

    def test_compact_dirty_ots_same_side_axis_is_authoritative_pass(self):
        result = self.run_audit(
            "甲@[甲CH]关系单人近景，dirty OTS，乙@[乙CH]虚焦肩外占画面右缘，交流轴同侧不越轴，甲压低声音。"
        )
        self.assertEqual("PASS", result["status"], result)
        self.assertEqual("2.21.1", result["workflow_version"])
        self.assertEqual(4, result["clean_single_shots"])
        self.assertEqual(1, result["relation_single_shots"])

    def test_compact_relation_missing_axis_fails(self):
        result = self.run_audit(
            "甲@[甲CH]关系单人近景，dirty OTS，乙@[乙CH]虚焦肩外占画面右缘，甲压低声音。"
        )
        codes = {item["code"] for item in result["hard_failures"]}
        self.assertIn("RELATION_SINGLE_CAMERA_GRAMMAR_MISSING", codes)

    def test_compact_relation_missing_foreground_partner_fails(self):
        result = self.run_audit(
            "甲@[甲CH]关系单人近景，dirty OTS，交流轴同侧不越轴，甲压低声音。"
        )
        codes = {item["code"] for item in result["hard_failures"]}
        self.assertIn("RELATION_SINGLE_FOREGROUND_OWNER_COUNT", codes)


if __name__ == "__main__":
    unittest.main()
